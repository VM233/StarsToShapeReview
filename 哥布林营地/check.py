"""检查真实输出以及静态走道。这里只验证规定宽高的空间，不能替代运行时导航。"""
from collections import Counter, deque
from itertools import product
from math import sin,cos,pi
import numpy as np
from sources import read_scene
from craft import STAGE,elbow,turn


def selection(groups):
    # 为路障、绳头和八个角色/投射物保留位置，描边掩码共 128 位。
    assert len(groups)+2+8<=128
    owners={}
    for group in groups:
        key,unit=group['key'],group.get('unit')
        if key in ('base','bank','fence'):
            assert unit is None, key
        if key in ('chest','lid','log','tree','leaves'):
            assert unit, key
        if unit:
            kind,keys=owners.setdefault(unit['id'],(unit['kind'],[]))
            assert kind==unit['kind']
            keys.append(key)
    required={'chest':['chest','lid'],'tree':['leaves','tree'],'hollow_windfall':['log']}
    for kind,keys in owners.values():
        if kind in required:
            assert sorted(keys)==required[kind], (kind,keys)
        else:
            assert len(keys)==1 and keys[0] in ('plant','tuft'), (kind,keys)
    assert any(kind=='chest' for kind,_ in owners.values())


def support(c):
    rest={p for p,(layer,_) in c.units.items() if layer in c.layers}
    assert {c.units[p][0] for p in rest}==c.layers.keys()
    assert all(p[2]>=0 and c.units[p[0],p[1],-1][0]=='base' for p in rest)
    grounded(c,rest)
    grounded(c,{p for p,(layer,_) in c.units.items() if layer=='frame'})


def grounded(c,rest):
    small=[]
    while rest:
        q=[rest.pop()]
        for p in q:
            for v in elbow(*p):
                if v in rest:
                    rest.remove(v)
                    q.append(v)
        if all(p[2]>0 for p in q):
            small.append((len(q),q[0],c.units[q[0]][0]))
    if small:
        raise ValueError((c.title,'悬空构件',sorted(small,reverse=True)[:8]))


def scout_clearance(c,scout):
    """仅查斥候站姿和随身木刃的几何空间。沿入棚方向每半格查一次。"""
    x_offset,rot={1:(-4,1),4:(-3,2)}[c.num]
    body,kit=scout
    shape={(x_offset+u//2-13,v,w//2) for i,j,w in body.keys()|kit.keys() for u,v in [turn(i,j,rot)]}
    for step in range(-47,-13):
        for x,j,z in shape:
            p=(x,12+(j+step)//2,z)
            if p in c.units:
                raise ValueError((c.title,'门口碰到斥候',step,p,c.units[p][0]))


def routes(c,half=3,height=19):
    # 宽 70 cm，高 1.9 m，保守地把小草也当作静态占格。角色仅参照，不是导航实体。
    blocked={(x,y) for (x,y,z) in c.units if 0<=z<height}
    ok=set(c.land)-blocked
    for step in range(half):
        ok={(x,y) for x,y in ok if (x-1,y) in ok and (x+1,y) in ok and (x,y-1) in ok and (x,y+1) in ok
            and (x+1,y+1) in ok and (x-1,y-1) in ok and (x+1,y-1) in ok and (x-1,y+1) in ok}
    def path(a,b,allow):
        if a not in ok or b not in ok:
            raise ValueError((c.title,'节点被堵',a,b))
        todo=deque([a])
        parents={a:None}
        while todo:
            now=todo.popleft()
            if now==b:
                out=[]
                while now is not None:
                    out.append(now)
                    now=parents[now]
                return out[::-1]
            x,y=now
            for pt in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                if pt in ok and pt not in parents and allow(*pt):
                    todo.append(pt)
                    parents[pt]=now
        raise ValueError((c.title,'找不到通路',a,b))
    x,y=c.treasure
    lock=(x,y-10)
    entrance=(c.gate,c.gate_y)
    route=path((-c.main_half,c.road),(c.main_half,c.road),lambda a,b: b<c.road+7)
    gate=path((c.gate,c.road),entrance,lambda a,b: abs(a-c.gate)<7)
    yard=path(entrance,(c.gate,c.gate_y+10),lambda a,b: abs(a-c.gate)<7)
    bypass=path((c.detour_x,c.road),lock,lambda a,b:a>c.gate+22)
    return [route,gate+yard[1:],bypass]


def sweep(c):
    # 以真实的 0.6 m 高后沿为轴。逐度扫过盖板各处，四角检测再对间隙取严。
    x,y=c.treasure
    axis=np.array([x,y+5,6.])
    lid=np.asarray([p for p,(group,_) in c.units.items() if group=='lid'])
    points=(lid[:,None,:]+np.asarray(list(product((.001,.999),repeat=3)))).reshape(-1,3)-axis
    fixed={p for p,(group,_) in c.units.items() if group not in ('lid','chest')}
    local={p for p in fixed if abs(p[0]-x)<=6 and y-6<=p[1]<=y+11 and 5<=p[2]<=18}
    for deg in range(95):
        a=-deg*pi/180
        rot=np.array([[1,0,0],[0,cos(a),-sin(a)],[0,sin(a),cos(a)]])
        q=np.floor(points@rot.T+axis).astype(int)
        if local and any(tuple(p) in local for p in q):
            raise ValueError((c.title,'开盖空间',deg))


def ready(c):
    assert len(c.units)<250_000
    assert all(len(p)==3 and all(type(v)==int for v in p) for p in c.units)
    assert all((l in c.layers or l in STAGE) and len(col)==4 and col[3] in (0,2,8) for l,col in c.units.values())
    assert len(set(col for _,col in c.units.values()))<=255
    assert sum(n for _,n,*_ in c.imports)==len(c.immutable)
    for i,x,y,h,r,grid in c.retinue:
        hits=Counter(c.units[p][0] for u,v,w in grid if (p:=(u//2,v//2,w//2)) in c.units)
        if hits:
            raise ValueError((c.title,'人物占格',i,hits))
    support(c)
    sweep(c)
    return routes(c)


def readback(c,path):
    layers,used,mm,media=read_scene(path,1_000_000)
    core={p:v for p,v in c.units.items() if v[0] in c.layers}
    assert used==len(core) and not media and mm==100
    original={}
    low=np.min(list(core),axis=0)
    for layer in layers:
        pts,ink=layer['_source']
        for p,color in zip(pts[:,[0,2,1]]+low,ink):
            original[tuple(p)]=(layer['name'],tuple(color))
    assert len(original)==len(core)
    for p,(layer,color) in core.items():
        if original[p]!=(c.layers[layer],color):
            raise ValueError((path,p,original[p],c.layers[layer],color))
