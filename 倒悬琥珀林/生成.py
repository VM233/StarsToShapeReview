"""在主项目运行 python -B -X utf8 ArtSource/待接入/倒悬琥珀林/生成.py。终端只读数据。"""
from base64 import b64encode
from hashlib import sha256
import gzip
import json

import numpy as np
from 树形 import HERE, STOCK, EMISSION, models, palette

TITLE = HERE.name
URL = '/terrain/?site=amber-grove&region=0&seed=42'
FIELD = '岩厅.terrain.json'
GUIDE = '接入方案.md'
EDGE, N = 1728, 1664
COVER = 160
LANDING = (0,-9)


def landing(turn):
    # 地形预览沿 -Z 看裂口，四分之一转取 (x,z) -> (z,-x)。
    dx, dz = LANDING
    for _ in range(turn):
        dx, dz = dz, -dx
    return dx, dz


# 根盘中心 XZ、树形、四分之一转。沿岩肩留出错开的树丛，空出南廊。
ROOTS = [
    (0,0,0,0), (-256,-113,2,1), (-487,-224,1,1),
    (286,-276,1,3), (508,-18,2,3), (-437,137,1,0),
    (-202,331,0,2), (132,374,2,2), (318,148,0,3)]
# 洞内岩屑与腐殖土的材质提案。
SHALE, SILT = palette('矿石石头'), palette('粗铁')
SURFACES = [('风化岩屑', 'rock_debris', [SHALE[5],SHALE[7],SHALE[2]]),
            ('枯木腐殖土','leaf_mould',[SHALE[1],SILT[0],SHALE[0]])]
ZONES = [('地表林缘','8aaa53'),('岩脊','807c76'),('入林坡道','c2ad83'),
         ('倒悬林厅','99775a'),('崩塌岩台','b8a088')]

def viewpoints(roof, floor):
    # 以实测岩面定位近景与步行视角，洞顶或地面变动后不把相机留在岩内。
    mid = N//2
    h = float(roof[mid,mid])/10
    def walk(x,z):
        return [x,round(float(floor[mid+10*z,mid+10*x])/10+1.65,2),z]
    return [
        ('hall','林厅全貌',walk(1,-43),[-1,-11.5,6],73),
        ('trail','穿过林下',walk(-32,-16),[2,-14,6],78),
        ('roots','仰看嵌岩根',[-2.45,h-2.95,-2.6],[.12,h-.24,.15],54),
        ('heart','树心近看',[.36,h-1.88,-2.23],[.05,h-1.65,-.23],53),
        ('ledge','树冠之间',[-39,-12.3,23.6],[5,-5,0],69),
        ('mouth','岩廊回望',walk(0,-18),[3,-19,-57],68),
        ('ridge','正上方地表',[12,19,-18],[0,0,0],60),
        ('valley','周围山谷',[-35,50,-77],[0,0,0],57)]


def dump(path, data):
    (HERE/path).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')


def pack(name, raw):
    binary = b64encode(gzip.compress(raw,mtime=0))
    (HERE/name).write_bytes(binary)
    return dict(file=name,bytes=len(raw),digest=sha256(binary).hexdigest())


def roll(a, b, values):
    t = np.clip((values-a)/(b-a),0,1)
    return t*t*(3-2*t)


def hall(plants):
    z,x = np.indices((N,N),dtype='f')-N//2
    # 斜交岩层与两股岔谷。只写入岩层内部的净空，不生成地表。
    strata = np.sin(.133*x+.046*z)+.6*np.sin(.158*z-.07*x)+.34*np.sin(.37*x+.23*z)
    # 两组斜层错过主拱，南廊在两翼之间折入。尺度变化只作用于岩体。
    u = x+22*np.sin(.011*z)+9*np.sin(.032*z+.009*x)+3*strata
    v = z+27*np.sin(.009*x)+8*np.sin(.027*x-.015*z)-4*strata
    rim = 1-(u/749)**2-((v-42)/562)**2
    west = 1-((u+351+.34*v)/368)**2-((v+346)/331)**2
    east = 1-((u-279+.28*v)/381)**2-((v-363)/353)**2
    avenue = 1-((u-63)/304)**2-((v+376-.19*u)/321)**2
    depth = np.maximum(np.maximum(rim,.74*west),np.maximum(.83*east,.55*avenue))
    shoulder = np.sin(.016*x-.023*z)+.65*np.cos(.026*x+.008*z)
    floor = -391+7*np.sin(.014*x+.016*z)+3*np.cos(.047*x-.008*z)+1.2*strata
    floor += (68+16*shoulder)*roll(.42,.01,depth)
    floor += 28*roll(.41,.14,depth)*roll(-.15,1.5,shoulder)
    # 主拱、侧厅和岩肩各有高低，拱脚收进岩下，与崩落的斜坡相接。
    roof = -336+216*roll(-.025,.55,depth)+194*roll(.17,1,depth)
    roof += 18*np.sin(.014*u+.009*v)-12*shoulder+3*strata
    shelf = np.hypot((u-426+.24*v)*.82,v-376)
    arch = np.hypot(u+516,(v-45)*.73)
    scree = np.maximum(roll(317,43,shelf),.78*roll(265,59,arch))
    floor += scree*(123+13*strata+36*roll(.13,.74,shoulder))
    # 南廊向厅内缓降，尽头保留岩壁与顶板。
    throat = abs(x+15*np.sin(.016*z))
    ramp = roll(-40,-612,z)*roll(263,73,throat)
    floor += 173*ramp
    roof += roll(-204,-580,z)*roll(288,96,throat)*(7+5*strata-roof)
    # 根颈定标高，保留斜层与裂缝。根叉进入岩层的部分由洞室按柱裁切。
    # 仅在每株的局部窗口处理，避免按整片地貌反复计算距离场。
    bedding = 1.7*strata+1.55*np.sin(.33*x-.16*z+.7*strata)+.8*np.cos(.34*z+.2*x)
    anchors = [round(float(roof[N//2+z,N//2+x])) for x,z,_,_ in ROOTS]
    for (px,pz,_,turn),h in zip(ROOTS,anchors):
        a,b = N//2+px,N//2+pz
        patch = np.s_[b-33:b+34,a-33:a+34]
        u0,v0 = x[patch]-px,z[patch]-pz
        d = np.hypot(u0,v0)
        weight = roll(33,19,d)
        relief = bedding[patch]-bedding[b,a]*roll(9,0,d)
        ledge = h+4.4*np.tanh(relief*.32)
        roof[patch] += weight*(ledge-roof[patch])
        # 在树心投影的落点保留一小块平稳岩面。
        dx,dz = landing(turn)
        r = np.hypot(u0-dx,v0-dz)
        shelf = round(float(floor[b+dz,a+dx]))
        floor[patch] += roll(6,2,r)*(shelf-floor[patch])
    floor = np.rint(floor)
    roof = np.rint(roof)
    air = (roof>floor+2)&(depth>0)
    patch = np.sin(.054*x+.027*z)+np.cos(.087*z-.038*x)+.33*strata
    talus = patch+.63*strata+.5*np.cos(.17*v+.05*u)
    bed = np.where(talus>1.43,1,np.where(talus< -1.08,2,np.where(strata<-.32,4,5)))
    bed = np.where(depth<.27+.062*shoulder,4,bed)
    region = np.where(scree>.46,5,4)
    assert not air[[0,-1],:].any() and not air[:,[0,-1]].any()
    for i,(x0,z0,*_) in enumerate(ROOTS):
        assert all((x0-x1)**2+(z0-z1)**2>=200**2 for x1,z1,*_ in ROOTS[:i])
    path = np.s_[N//2-550:N//2-50, N//2-10:N//2+10]
    route = floor[path]
    assert np.all(air[path]) and np.min((roof-floor)[path])>=20
    assert np.abs(np.diff(route,axis=0)).max()<=4
    assert roof[N//2,N//2]-floor[N//2,N//2]>=420 and floor[N//2,N//2]<-100
    assert np.count_nonzero(air[N//2])>=1350
    # 掉落保留物品格距。校验每一处候选落点，包括本次不含树心的树。
    for (px,pz,form,turn),h in zip(ROOTS,anchors):
        assert roof[N//2+pz,N//2+px]==h
        buried = contacts = 0
        for layer,cells in enumerate(plants['trees'][form]):
            for i,j,k,_ in cells:
                for _ in range(turn):
                    i,k = k,-i
                a,b = N//2+px+i,N//2+pz+k
                y = h-1+j
                assert air[b,a] and floor[b,a]+40<=y<roof[b,a]+COVER-1, (px,pz,i,j,k)
                if y>=roof[b,a]:
                    assert layer==1, '只有根可以进入岩层'
                    buried += 1
                if layer==1 and y==roof[b,a]-1:
                    contacts += 1
        assert buried and contacts
        dx,dz = landing(turn)
        a,b = N//2+px+dx,N//2+pz+dz
        for i,j,k,_ in plants['item']:
            u,v = a+(i+1)//2,b+(k+1)//2
            assert air[v,u] and floor[v,u]==floor[b,a] and 2*(roof[v,u]-floor[v,u])>j
    parts = []
    for field,dtype in ((floor,'<i2'),(roof,'<i2'),(bed,'u1'),(region,'u1')):
        parts.append(np.where(air,field,0).astype(dtype))
    views = viewpoints(roof,floor)
    for key,_,(x,y,z),_,_ in views:
        if key not in ('ridge','valley'):
            a,b = int(x*10)+N//2,int(z*10)+N//2
            assert air[b,a] and floor[b,a]+5<10*y<roof[b,a]-5, key
    return b''.join(part.tobytes() for part in parts), views


def generate():
    units, plants = models()
    dump('model-units.json',dict(version=1,models=units))
    cells = json.dumps(plants,separators=(',',':')).encode()
    assert len(cells)<=1024**2
    cave = dict(**pack('洞内植被.txt',cells), sites=ROOTS,
                chance=.2, tree='倒悬枯木', heart='琥珀树心', drop='琥珀', herb='枯蕨',
                emission=EMISSION,materials=[STOCK[i] for i in (1,0,5,6,7)],landing=LANDING)
    cut = (EDGE-N)//2
    data,views = hall(plants)
    land = dict(**pack('洞室地表.txt',data), edge=EDGE,biome='core:temperate',existing=[3,26,25],
        materials=[r[0] for r in SURFACES],zones=ZONES,
        openings=dict(x=cut,z=cut,width=N,height=N,lining=4),cavePlants=cave,
        looks=[dict(id='A',name='岩屑与枯木',bases=[f'{r[2][0]:06x}' for r in SURFACES])],
        generation=dict(divisions=6,underground=True,minimumCover=COVER),planting=[])
    register(units, land, views)


def register(units, land, views):
    shots = [dict(id=i,name=n,eye=eye,target=target,fov=fov) for i,n,eye,target,fov in views]
    for shot in shots:
        if shot['id'] in ('ridge','valley'):
            shot['anchor']='surface'
        if shot['id']=='heart':
            shot['focus']='deposit'
    desc = '在雾杉盆地的地下岩廊穿行。进入高拱林厅，仰看扎入岩层的枯树。用「地点」里的「找树心」定位含心树，右键发光裂口试挖，再到树下拾取琥珀。'
    site = dict(title=TITLE,world='雾杉盆地',terrain=URL+'&shot=hall',description=desc,
                relief=dict(version=1,land=land,shots=shots))
    def shots_on_disk(*names):
        return [name+'.jpg' for name in names if (HERE/(name+'.jpg')).is_file()]
    ceiling = shots_on_disk('林厅全貌','穿过林下','嵌岩根')
    harvest = shots_on_disk('树心近看','采后暗腔')
    contrast = shots_on_disk('地表试验','地表原貌')
    images = ceiling+harvest+contrast
    if images:
        site['image'] = images[0]
    dump(FIELD,site)
    entry = dict(title=TITLE,category='世界',profile='terrain',kind='群系与地形',summary=desc,mode='series',
        cover=images[0] if images else units[1]['file'],files=[FIELD,GUIDE,*images,*(m['file'] for m in units)],
        sources=[land['cavePlants']['file'],land['file']],labels={FIELD:'进入林厅 · 可试挖','地表试验.jpg':'正上方地表','地表原貌.jpg':'周围山谷'},
        variants=[dict(id='hall',title='进入林厅 · 可试挖',file=FIELD,detail=desc),
                  *(dict(id=m['file'],title=m['name'],file=m['file'],detail=m['response']) for m in units)],
        blockMaterials=[dict(id=key,kind='surface',name=name) for name,key,_ in SURFACES],
        checks=[dict(id='ceiling',title='倒悬树与顶根',detail='检查三种枯枝轮廓、嵌岩根、干内树心的发光与挖空后的木质。'),
                dict(id='extraction',title='采掘与掉落',detail='普通树不掉琥珀。含心树只掉一次，落地可拾取。')],
        evidence=dict(location=[FIELD],impact=[GUIDE],acceptance=[GUIDE],contrast=contrast,
                      ceiling=[m['file'] for m in units[:6]]+ceiling,
                      extraction=[FIELD,'琥珀.vox']+harvest))
    dump('staged.json',dict(version=1,items=[entry]))


if __name__ == '__main__':
    generate()
