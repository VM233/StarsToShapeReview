"""在主项目运行 python -B -X utf8 ArtSource/待接入/倒悬琥珀林/生成.py。终端只读数据。"""
from base64 import b64encode
from hashlib import sha256
import gzip
import json
import struct

import numpy as np
from 树形 import HERE, STOCK, models, palette

TITLE = HERE.name
URL = '/terrain/relief.html?site=amber-grove&region=0&seed=42'
FIELD = '岩厅.terrain.json'
GUIDE = '接入方案.md'
N, WINDOW = 600, 360
LANDING = (0,-9)


def landing(turn):
    # 地形预览沿 -Z 看裂口，四分之一转取 (x,z) -> (z,-x)。
    dx, dz = LANDING
    for _ in range(turn):
        dx, dz = dz, -dx
    return dx, dz


# 根盘中心 XZ、树形、四分之一转、根顶。两侧给步行道与天光留空。
ROOTS = [
    (0,0,0,0,82), (-62,-44,2,1,94), (65,-49,1,3,75),
    (-113,2,1,1,78), (120,9,2,3,93), (-55,39,1,0,85),
    (46,48,0,0,92), (6,99,2,2,87), (-74,97,0,2,90),
    (88,95,1,3,84), (99,-88,0,3,89), (-106,-83,1,1,80)]
# 新增的两种地表覆盖，岩厅裸露处仍取项目板岩和石灰岩。
MOSS, SHALE = palette('草绿'), palette('矿石石头')
SURFACES = [('潮湿苔床', 'cave_moss', [MOSS[2],MOSS[3],MOSS[1]]),
            ('褐叶腐殖土','leaf_mould',[SHALE[1],SHALE[4],SHALE[0]])]
ZONES = [('地表林缘','8aaa53'),('岩脊','807c76'),('入林坡道','c2ad83'),
         ('倒悬林厅','2dc99f'),('透光苔地','bed779')]
SHOTS = [
    ('hall','林厅全貌',[1.5,3.1,-10.7],[-1,5,1.4],65),
    ('roots','仰看抱岩根',[-3.7,3.2,-3.6],[.2,7.1,.1],58),
    ('heart','树心近看',[.49,6.48,-1.85],[.05,6.55,-.2],51),
    ('trail','穿过林下',[-9,2.6,6.3],[6.1,3.8,1.4],63),
    ('mouth','入口回望',[-.6,2.7,-4.6],[0,3.8,-16],63),
    ('ridge','地表对照',[19,22,-32],[0,5,-5],60)]


def dump(path, data):
    (HERE/path).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')


def pack(name, raw):
    binary = b64encode(gzip.compress(raw,mtime=0))
    (HERE/name).write_bytes(binary)
    return dict(file=name,bytes=len(raw),digest=sha256(binary).hexdigest())


def texture(colors, phase):
    # WUV1 每个格面只取一项。三轴均按 32 格闭合的斑块。
    z,y,x = np.indices((32,32,32),dtype='f') * (np.pi/16)
    t = np.sin(x+2*z+phase)+np.cos(3*z-x-y)+.4*np.sin(x*5+z*4+y)
    cells = np.where(t>1.12,1,np.where(t< -1.32,2,0)).astype('u1').ravel()
    rgb = np.array([list(value.to_bytes(3,'big')) for value in colors],dtype='f')
    table = np.zeros((18,4),dtype='<f4')
    table[2:5,:3] = rgb/rgb[0]
    table[0,:3] = table[2+cells,:3].mean(axis=0)
    table[1,:3] = 1
    return struct.pack('<4sIII',b'WUV1',0x50505,0,0)+table.tobytes()+(cells[::2]|cells[1::2]<<4).tobytes()


def roll(a, b, values):
    t = np.clip((values-a)/(b-a),0,1)
    return t*t*(3-2*t)


def hall(item):
    z,x = np.indices((N,N),dtype='f')-N//2
    radial = np.maximum(abs(x),abs(z))
    blend = np.rint(255*roll(288,191,radial))
    # 斜交岩层与两股岔谷。外圈接回采样地表，洞室净空按同一段地层求交。
    strata = np.sin(.133*x+.046*z)+.6*np.sin(.158*z-.07*x)+.34*np.sin(.37*x+.23*z)
    u = x+6*np.sin(.058*z)+2*strata
    v = z+7*np.sin(.042*x)-3*strata
    rim = 1-(u/170)**2-((v-4)/158)**2
    wing = 1-((u+8)/158)**4-((v+61)/74)**2
    depth = np.maximum(rim,.68*wing)
    floor = 11+3*np.sin(.027*x+.034*z)+2*np.cos(.08*x-.015*z)+1.2*strata
    # 塌陷形成的侧窗，坎脚至顶缘平滑收窄。门外山脊向两侧延伸。
    entrance = abs(u+7*np.sin(.052*v))-(37+roll(-98,-204,v)*54)
    path = np.maximum(entrance,v+112+.011*u*u+1.3*strata)
    light = np.hypot((u-80)*1.28,v+5)-18
    opening = np.minimum(path,light)
    spine = np.hypot(x+18*np.sin(z*.022),z+6)
    hill = 106+14*np.sin(.016*u+.029*v)+4*strata+12*np.cos(.026*x)
    top = 14+roll(271,133,spine)*hill+strata
    top = floor+roll(-1,23,opening)*(top-floor)
    floor += 25*roll(.30,-.035,depth)
    roof = 39+51*roll(-.03,.48,depth)+5*np.sin(.081*u)+2.6*strata
    # 洞口两侧逐渐降到坡脚，中央保留能与露天地柱相交的拱下净空。
    throat = roll(-76,-117,v)*(1-roll(8,46,abs(u)))
    roof -= roll(-66,-112,v)*roll(7,46,abs(u))*27
    floor += throat*(12-floor)
    # 顶板下的每个根盘都与岩体共面。平缓过渡只作用于根盘外的窄圈。
    for px,pz,_,turn,h in ROOTS:
        d = np.hypot(x-px,z-pz)
        inner = roll(31,20,d)
        roof += inner*(h-roof)
        top += inner*np.maximum(0,h+11-top)
        dx,dz = landing(turn)
        r = np.hypot(x-px-dx,z-pz-dz)
        shelf = round(float(floor[N//2+pz+dz,N//2+px+dx]))
        floor += roll(6,2,r)*(shelf-floor)
    floor = np.rint(floor)
    roof = np.rint(roof)
    top = np.rint(top)
    air = (roof>floor+2)&(depth>0)&(opening>0)
    # 顶板与外表共享根盘和风化之后的最终标高。天窗与洞口只保留底面。
    top = np.where(air,np.maximum(top,roof+9),top)
    top = np.where((opening<=0)&(depth>0),floor,top)
    patch = np.sin(.054*x+.027*z)+np.cos(.087*z-.038*x)+.33*strata
    moss = (patch>-.17)|(light<30)
    slope = np.hypot(*np.gradient(top))
    soil = np.where((slope>.86)|(top>85)&(patch<.65),4,3)
    soil = np.where((opening<12)|(top>35)&(top<74)&(slope>.44),5,soil)
    zone = np.where(soil==3,1,np.where(opening<14,3,2))
    bed = np.where(moss,1,np.where(patch< -1.25,4,2))
    region = np.where(light<34,5,4)
    cut = (N-WINDOW)//2
    focus = np.s_[cut:-cut,cut:-cut]
    assert air.sum()==air[focus].sum() and np.min(blend[air])==255
    assert np.min((top-roof)[air])>=9
    # 从洞外坡道到林厅前排，逐格复核两米宽的净空和台阶。
    path = np.s_[N//2-175:N//2-30, N//2-10:N//2+10]
    route = np.where(air,floor,top)[path]
    assert not np.any(air[path][0]) and np.all(air[path][-1])
    assert np.min((roof-floor)[path][air[path]])>=20
    assert np.abs(np.diff(route,axis=0)).max()<=4
    assert all(air[z+N//2,x+N//2] and roof[z+N//2,x+N//2]==h for x,z,_,_,h in ROOTS)
    # 掉落保留物品格距。校验每一处候选落点，包括本次不含树心的树。
    for px,pz,_,turn,_ in ROOTS:
        dx,dz = landing(turn)
        a,b = N//2+px+dx,N//2+pz+dz
        for i,j,k,_ in item:
            u,v = a+(i+1)//2,b+(k+1)//2
            assert air[v,u] and floor[v,u]==floor[b,a] and 2*(roof[v,u]-floor[v,u])>j
    parts = [top.astype('<i2'),soil.astype('u1'),zone.astype('u1'),blend.astype('u1')]
    for field,dtype in ((floor,'<i2'),(roof,'<i2'),(bed,'u1'),(region,'u1')):
        parts.append(np.where(air,field,0)[focus].astype(dtype))
    textures = b''.join(texture(row[2],i) for i,row in enumerate(SURFACES))
    return b''.join(part.tobytes() for part in parts)+textures+b'[]'


def generate():
    units, plants = models()
    dump('model-units.json',dict(version=1,models=units))
    cells = json.dumps(plants,separators=(',',':')).encode()
    assert len(cells)<=1024**2
    cave = dict(**pack('洞内植被.txt',cells), sites=[list(p[:4]) for p in ROOTS],
                chance=.2, tree='倒悬树', heart='琥珀树心', drop='琥珀', herb='岩蕨',
                materials=[STOCK[i] for i in (0,3,5,6,7)],landing=LANDING)
    cut = (N-WINDOW)//2
    land = dict(**pack('洞室地表.txt',hall(plants['item'])), edge=N,biome='core:temperate',existing=[3,26,25],
        materials=[r[0] for r in SURFACES],zones=ZONES,
        openings=dict(x=cut,z=cut,width=WINDOW,height=WINDOW,lining=4),cavePlants=cave,
        looks=[dict(id='A',name='苔床与腐殖土',bases=[f'{r[2][0]:06x}' for r in SURFACES])],
        planting=[dict(name='林缘乔木',model='tree',forms=[0,2,4,6,9],zone=1,step=61,rate=.73,min=0,max=140),
                  dict(name='坡地草丛',model='ground',forms=[0,2,4,6,9],zone=1,step=9,rate=.68,min=0,max=140)])
    register(units, land)


def register(units, land):
    shots = [dict(id=i,name=n,eye=eye,target=target,fov=fov) for i,n,eye,target,fov in SHOTS]
    desc = '沿林坡进入岩厅，仰看扣住石顶的根与下垂的叶帘。种子 42 选「树心近看」，右键蜜黄色裂口试挖，再到树下拾取琥珀。'
    site = dict(title=TITLE,world='雾杉盆地',terrain=URL+'&shot=hall',description=desc,
                relief=dict(version=1,land=land,shots=shots))
    covers = ['林厅全貌.jpg','树心近看.jpg','地表试验.jpg','地表原貌.jpg']
    images = [p for p in covers if (HERE/p).is_file()]
    if images:
        site['image'] = images[0]
    dump(FIELD,site)
    entry = dict(title=TITLE,category='世界',profile='terrain',kind='群系与地形',summary=desc,mode='series',
        cover=images[0] if images else units[1]['file'],files=[FIELD,GUIDE,*images,*(m['file'] for m in units)],
        sources=[land['cavePlants']['file'],land['file']],labels={FIELD:'进入林厅 · 可试挖'},
        variants=[dict(id='hall',title='进入林厅 · 可试挖',file=FIELD,detail=desc),
                  *(dict(id=m['file'],title=m['name'],file=m['file'],detail=m['response']) for m in units)],
        blockMaterials=[dict(id=key,kind='surface',name=name) for name,key,_ in SURFACES],
        checks=[dict(id='ceiling',title='倒悬树与顶根',detail='检查三种轮廓、抱岩根、干内树心与拆下后的木质。'),
                dict(id='extraction',title='采掘与掉落',detail='普通树不掉琥珀。含心树只掉一次，落地可拾取。')],
        evidence=dict(location=[FIELD],impact=[GUIDE],acceptance=[GUIDE],contrast=images[2:],
                      ceiling=[m['file'] for m in units[:6]],extraction=[FIELD,'琥珀.vox']))
    dump('staged.json',dict(version=1,items=[entry]))


if __name__ == '__main__':
    generate()
