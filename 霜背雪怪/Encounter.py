"""霜背雪怪的离线玩法推演。只读本目录，默认演示，--play 选择应对，--check 校验规则。"""
import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent

def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))

CUES = read("Audio/Cues.json")["audio"]
SURFACES = ("Grass","Dirt","Sand","Snow","Wood","Stone","Metal","Wet")

def sound_for(cue, ground):
    info = CUES[cue]
    if "contact" not in info or info["material"] == ground:
        return cue
    if ground not in SURFACES:
        raise ValueError("未识别的地表")
    choice = f"#sounds?action={info['contact']}&material={ground}"
    return choice if ground=="Wet" and info['contact']=="Land" else choice+f"&size={info['size']}"

RULES = read("Gameplay.json")
HABITAT = RULES["habitat"]
SITES = HABITAT["nativeSites"]
SENSE = RULES["perception"]
COMBAT = RULES["combat"]
MOVES = COMBAT["moves"]
REF = RULES["comparison"]
PLAYER = REF["player"]
REWARD, = RULES["remains"]["rewards"]

def habitat(*, snow=True, cold=True, stable=True, path=True, width=6, height=4,
            nearest_home=30, natural=True, site=SITES["primary"]["id"]):
    def fits(key):
        w, h = HABITAT[key]
        return width >= w and height >= h
    return (stable and fits("clearRestM") and
            (not natural or (any(site == s["id"] for s in SITES.values())
                             and snow and cold and path and fits("clearAlertM")
                             and nearest_home >= HABITAT["otherHomeSeparationM"])))

def notice(distance, *, angle=0, asleep=False, footstep=False, sneaking=False,
           clear=True, survival=True, turned=False):
    """听见的那一次只负责转头。转完后以新位置和新夹角重新调用。"""
    if survival:
        if (not asleep and clear and distance <= SENSE["sightM"]
                and abs(angle) <= SENSE["halfAngleDeg"]):
            return "Alert"
        if not turned and footstep and distance <= SENSE["sneakM" if sneaking else "footstepM"]:
            return "Turn"
    return "Nap" if asleep else "Idle"

def after_warning(distance, elapsed, *, clear=True, provoked=False, survival=True):
    if not survival or not clear:
        return "Return"
    if provoked:
        return "Chase"
    if elapsed < SENSE["warningS"]:
        return "Alert"
    if distance <= SENSE["engageM"]:
        return "Chase"
    return "Return" if distance >= SENSE["relaxM"] else "Watch"

def fits_move(m,space):
    # 净空各方向按整个动作包围范围初筛，实际形状和斜坡仍由真实地形决定。
    left,right,back,front,ceiling=space
    width=m.get("clearWidthM",0)
    return (left>=m.get("clearLeftM",width/2) and right>=m.get("clearRightM",width/2)
            and back>=m["clearDepthM"][0] and front>=m["clearDepthM"][1]
            and ceiling>=m["clearHeightM"])

def select(distance, *, home=0, sight_lost=0, cd=0, space=(4,4,4,4,5), clear_arc=True):
    if distance > SENSE["pursueM"] or home >= SENSE["leashM"] or sight_lost >= SENSE["outOfSightS"]:
        return "Return"
    if sight_lost > 0:
        return "Reposition"
    for name, m in MOVES.items():
        if distance <= m["maxStartM"]:
            if name=="Pounce" and (cd>0 or not clear_arc):
                return "Run"
            return name if fits_move(m,space) else "Reposition"
    return "Run"

def intersects(move, aim, x, z, y, height):
    """米。起手时中心为原点，正前为 z，右侧为 x。按玩家身体圆盘与打击区求交。"""
    m = MOVES[move]
    radius = PLAYER["bodyRadius"]
    low, high = m["heightM"]
    if y > high or y + height < low:
        return False
    if move == "Pounce":
        return math.hypot(x, z-aim) <= radius + m["radiusM"]
    if move == "Attack":
        return any(math.hypot(x-cx,z-cz) <= radius + m["radiusM"] for cx,cz in m["centersXZ"])
    # 在扇形的两条边、内外圆弧上找最近点，防止背后和扇角外误判。
    lo,hi = map(math.radians,m["arcDeg"])
    theta = min(hi,max(lo,math.atan2(x,z)))
    dx,dz = math.sin(theta), math.cos(theta)
    along = min(m["farM"],max(m["nearM"],x*dx + z*dz))
    return math.hypot(x-along*dx,z-along*dz) <= radius + 1e-9

@dataclass
class Actor:
    key: str
    x: float
    z: float
    y: float = 0
    height: float = PLAYER["bodyHeight"]
    survival: bool = True
    clear: bool = True
    hp: float = PLAYER["maxHealth"]

@dataclass
class Strike:
    move: str
    aim: float
    spent: bool = False

    def cross(self, previous, now, actors, *, interrupted=False, alive=True,
              target_allowed=True, support=True, path=True, ground="Snow"):
        """跨过一次逻辑接触时刻后即关闭。传入的是该时刻的目标快照。"""
        if self.spent:
            return [], {}
        if interrupted or not alive or not target_allowed or not path:
            self.spent = True
            return [], {}
        rule = MOVES[self.move]
        if not previous < rule["contactS"] <= now:
            return [], {}
        self.spent = True
        if not support and self.move != "Scratch":
            return [], {}
        cue = {"Attack":"Slam", "Pounce":"Land", "Scratch":None}[self.move]
        layers = [sound_for(cue,ground)] if cue else []
        hits = {}
        for a in actors:
            if (a.hp <= 0 or a.key in hits or not a.survival or not a.clear
                    or not intersects(self.move,self.aim,a.x,a.z,a.y,a.height)):
                continue
            loss = min(a.hp,rule["damage"])
            a.hp -= loss
            hits[a.key] = loss
            layers.append("Hit")
        return layers,hits

@dataclass
class Beast:
    hp: float = COMBAT["hp"]
    processed: bool = False
    ground: int = 0
    carried: int = 0
    phase: str = "Idle"

    def wound(self, damage, stagger=True):
        if self.hp <= 0 or damage<=0:
            return
        self.hp = max(0,self.hp-damage)
        if not self.hp:
            self.phase = "Physics"
        elif stagger:
            self.phase = "Hurt"

    def dress(self, *, settled=True, distance=.8, clear=True, dagger=True, holding=True):
        if (self.hp or self.processed or not settled or not clear or not dagger
                or not holding or distance > REF["dagger"]["reachM"]):
            return 0
        self.processed = True
        self.ground += REWARD["minimum"]
        return self.ground

    def pickup(self, room):
        amount = min(self.ground,max(0,room))
        self.ground -= amount
        self.carried += amount
        return amount

def craft(hides,fiber):
    r = REF["tan_leather"]
    count = min(hides//r["raw_hide"],fiber//r["plant_fiber"])
    leather = count*r["leather"]
    return (hides - count*r["raw_hide"],fiber - count*r["plant_fiber"],
            *divmod(leather,REF["make_leather_feet"]["leather"]))

def dodge(distance, direction, delay=.2, sprint=False, ground="Snow"):
    key = select(distance)
    m = MOVES[key]
    travel = PLAYER["sprintMps" if sprint else "walkMps"]*max(0,m["contactS"]-delay)
    x, z = {"站定":(0,0),"后退":(0,travel),"侧移":(travel,0)}[direction]
    actor = Actor("玩家",x,distance+z)
    layers,hits = Strike(key,distance).cross(0,m["contactS"],[actor],ground=ground)
    return actor, layers, hits

def example(play, ground):
    print("雪口 · 离线推演   平地、无护甲、无格挡。每次演练从满血单独开始。")
    print("前方 9 米，雪怪趴在背风坡上打鼾。")
    if play:
        choice=input("1 潜行经过   2 正常走近   3 直接试招   [2] ").strip()
        if choice in ("1","2",""):
            state=notice(9,asleep=True,footstep=True,sneaking=choice=="1")
            if state=="Nap":
                print("脚步传不到卧点。保持 3 米外，从背后经过。")
            else:
                print("鼾声停了。雪怪循声转头，发现你后张臂吼叫。")
                step=input("1 退到 9 米   2 停在 7 米   3 进入 5 米   [1] ").strip()
                distance={"2":7,"3":5}.get(step,9)
                state=after_warning(distance,SENSE["warningS"])
                print({"Watch":"它盯着你，没有追。","Chase":"它俯身准备扑来。",
                       "Return":"它收臂转身，回到坡上。"}[state])
    else:
        print("同一位置，正常脚步能惊醒它，潜行能绕过。警告结束后 9 米退让、7 米观望、5 米开战。")
    for d in [1.85,2.7,5]:
        m=MOVES[select(d)]
        print(f"\n{m['label']} · 相距 {d:g} 米 · 接触前 {m['contactS']:g} 秒")
        dirs=["站定","后退","侧移"]
        delay=.2
        if play:
            action=input("1 站定   2 后退   3 侧移   4 晚半秒再侧移   [1] ").strip()
            dirs=[{"2":"后退","3":"侧移","4":"侧移"}.get(action,"站定")]
            if action=="4":
                delay=.5
        for direction in dirs:
            a,sounds,hits=dodge(d,direction,delay,ground=ground)
            result=f"损失 {hits['玩家']} 点生命" if hits else "躲开"
            print(f"{direction}  {result}，剩余 {a.hp:g}。收招 {m['recoveryS']:g} 秒。")
            if sounds:
                print("  声音　"+"  ".join(sounds))
    print("\n一只取 2 张兽皮，两只配 2 份植物纤维，可做 1 双皮质靴子，余 1 张皮革。")


def check():
    count=0
    def expect(got,want):
        nonlocal count
        if got!=want:
            raise ValueError(f"检查 {count+1} 失败，实际 {got!r}，应为 {want!r}")
        count+=1

    data=read("Frostback.json")
    clips={c["name"]:c for c in data["motion"]["actions"]}
    cues=read("Audio/Cues.json")
    expect(RULES["species"],data["suggestedId"])
    expect(set(cues["preview"]),set(clips))
    expect("Death" in clips,False)
    for cue in RULES["soundCaptionKeys"]:
        expect(cue.split(".")[-1] in cues["audio"],True)
    for k in MOVES:
        c=clips[k]
        expect(c["loopSuggested"],False)
        expect(abs((c["contactFrame"]-1)/24-MOVES[k]["contactS"])<1/24,True)
        for a in cues["preview"][k]:
            if a["cue"] in ["Land","Slam"]:
                expect(a["frame"],c["contactFrame"])
            expect(a["cue"]=="Hit",False)

    expect(habitat(),True)
    expect(habitat(site=SITES["rare"]["id"]),True)
    expect(habitat(site=None),False)
    expect(habitat(site="snowfield"),False)
    expect(habitat(site=SITES["rare"]["id"],path=False),False)
    expect(habitat(site=None,natural=False),True)
    for args in [dict(snow=False),dict(cold=False),dict(stable=False),dict(path=False),
                 dict(width=5),dict(height=2.75),dict(nearest_home=23)]:
        expect(habitat(**args),False)
    expect(habitat(snow=False,cold=False,natural=False),True)
    expect(habitat(natural=False,stable=False),False)
    expect(notice(9,asleep=True,footstep=True),"Turn")
    expect(notice(9,asleep=True,footstep=True,sneaking=True),"Nap")
    expect(notice(3,asleep=True,footstep=True,sneaking=True),"Turn")
    for args in [dict(angle=180),dict(turned=True,clear=False),dict(survival=False)]:
        expect(notice(5,**args),"Idle")
    expect(notice(5,angle=69),"Alert")
    for d,t,when in [(5,2.1,"Alert"),(6,2.2,"Chase"),(7,2.2,"Watch"),(8,2.2,"Return")]:
        expect(after_warning(d,t),when)
    expect(after_warning(4,.1,provoked=True),"Chase")
    expect(after_warning(5,2.2,clear=False),"Return")
    expect(after_warning(4,2.2,survival=False),"Return")
    for d,expected in [(1.8,"Attack"),(2.15,"Attack"),(2.16,"Scratch"),(3.15,"Scratch"),
                       (3.16,"Pounce"),(6,"Pounce"),(6.01,"Run"),(15,"Return")]:
        expect(select(d),expected)
    for args in [dict(cd=.1),dict(clear_arc=False)]:
        expect(select(5,**args),"Run")
    expect(select(2,space=(4,4,4,4,3.8)),"Reposition")
    expect(select(2.7,space=(2.3,4,4,4,5)),"Reposition")
    expect(select(2.7,space=(4,2.8,4,4,5)),"Reposition")
    expect(select(5,space=(4,4,4,4,3.2)),"Reposition")
    expect(select(5,home=16),"Return")
    expect(select(4,sight_lost=2),"Return")
    for d in (1.85,2.7,5):
        name=select(d)
        m=MOVES[name]
        actor=Actor("A",0,d)
        victims=[actor,actor,Actor("B",0,d,hp=1),Actor("C",0,d,survival=False),
                 Actor("D",0,d,clear=False),Actor("E",0,-d),Actor("F",0,d,y=3)]
        t=m["contactS"]
        swing=Strike(name,d)
        expect(swing.cross(0,t-.001,victims),([],{}))
        layers,hits=swing.cross(t-.001,t+.02,victims)
        expect(hits,{"A":m["damage"],"B":1})
        expect(layers.count("Hit"),2)
        expect(swing.cross(0,t+.3,victims),([],{}))
        for args in [dict(alive=False),dict(interrupted=True),dict(target_allowed=False),dict(path=False)]:
            action=Strike(name,d)
            expect(action.cross(0,.1,victims,**args),([],{}))
            expect(action.cross(.1,t+.1,victims),([],{}))
        if name!="Scratch":
            expect(Strike(name,d).cross(0,t,victims,support=False),([],{}))
        expect("Hit" in dodge(d,"站定")[1],True)
        expect("Hit" in dodge(d,"侧移" if name=="Pounce" else "后退")[1],False)
    for cue in ("Slam","Land","WalkL","WalkR","RunL","RunR","Spring"):
        expect(sound_for(cue,"Snow"),cue)
        expect(sound_for(cue,"Wood"),"#sounds?action="+CUES[cue]["contact"]+"&material=Wood&size=Giant")
    expect(dodge(1.85,"后退",ground="Stone")[1],["#sounds?action=Slam&material=Stone&size=Giant"])
    expect(dodge(5,"侧移",ground="Wet")[1],["#sounds?action=Land&material=Wet"])
    expect(dodge(2.7,"后退")[1],[])
    expect(dodge(5,"侧移")[1],["Land"])
    expect(dodge(1.85,"后退")[1],["Slam"])
    expect(intersects("Scratch",2.7,0,2.7,0,PLAYER["crouchHeight"]),True)
    expect(intersects("Scratch",2.7,0,-2,0,1.8),False)
    expect(intersects("Pounce",5,0,2,0,1.8),False)

    beast=Beast()
    beast.wound(1)
    expect(beast.phase,"Hurt")
    expect(beast.dress(),0)
    beast.wound(beast.hp)
    expect(beast.phase,"Physics")
    for args in [dict(settled=False),dict(dagger=False),dict(distance=1.06),dict(clear=False),dict(holding=False)]:
        expect(beast.dress(**args),0)
    expect(beast.dress(),2)
    expect(beast.pickup(0),0)
    expect(beast.pickup(1),1)
    resumed=Beast(**json.loads(json.dumps(asdict(beast))))
    expect(resumed.dress(),0)
    expect(resumed.pickup(64),1)
    expect(resumed.pickup(64),0)
    expect((resumed.carried,resumed.ground),(2,0))
    expect(craft(1,1),(1,1,0,0))
    expect(craft(2,1),(0,0,0,2))
    expect(craft(4,2),(0,0,1,1))
    expect(craft(6,3),(0,0,2,0))
    expect(craft(4,1),(2,0,0,2))
    expect(REWARD["minimum"],REWARD["maximum"])
    expect(REWARD["methods"] & 2,0)
    for n in [1,2,3]:
        tool=REF["dagger"]
        pickup=REF["pickup"]
        seconds=n*tool["dressingSeconds"]+(n-1)*tool["recoveryS"]+pickup["delayS"]+pickup["flightS"]
        print(f"{n} 具连续切割，按配置串行起刀、并行拾取，最后入包约 {seconds:.2f} 秒，兽皮 {REWARD['minimum']*n} 张。")
    print(f"离线检查通过 {count} 项。几何用平地和简化身体，外部提供遮挡、净空、支撑与承伤状态。")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--play",action="store_true",help="逐项选择应对方式")
    modes.add_argument("--check",action="store_true",help="运行离线规则检查")
    parser.add_argument("--ground",choices=SURFACES,default="Snow",help="实际支撑材质，非雪面输出工作终端的声音组合链接")
    args=parser.parse_args()
    if args.check:
        check()
    else:
        example(args.play,args.ground)
