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
N, WINDOW = 600, 480
COVER = 160
LANDING = (0,-9)


def landing(turn):
    # 地形预览沿 -Z 看裂口，四分之一转取 (x,z) -> (z,-x)。
    dx, dz = LANDING
    for _ in range(turn):
        dx, dz = dz, -dx
    return dx, dz


# 根盘中心 XZ、树形、四分之一转。根顶随拱面取样，两侧给步行道与天光留空。
ROOTS = [
    (0,0,0,0), (-62,-44,2,1), (65,-49,1,3),
    (-113,2,1,1), (120,9,2,3), (-55,39,1,0),
    (46,48,0,0), (6,99,2,2), (-74,97,0,2),
    (88,95,1,3), (99,-88,0,3), (-106,-83,1,1)]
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
        ('hall','林厅全貌',walk(1,-13),[-1,-3.6,2.8],75),
        ('trail','穿过林下',walk(-10,-6),[1,-5.2,2],78),
        ('roots','仰看嵌岩根',[-2.45,h-2.95,-2.6],[.12,h-.24,.15],54),
        ('heart','树心近看',[.36,h-1.88,-2.23],[.05,h-1.65,-.23],53),
        ('ledge','树冠之间',[-13.5,-5.3,8.2],[2,-3.1,0],69),
        ('mouth','岩廊回望',walk(0,-5),[0,-6,-16],68),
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
    u = x+6*np.sin(.058*z)+2*strata
    v = z+7*np.sin(.042*x)-3*strata
    # 中央主拱向西北岔开，南面有较低的进洞岩廊。边缘斜坡分布在不同标高。
    rim = 1-(u/222)**2-((v-7)/203)**2
    wing = 1-((u+6)/196)**4-((v+114-.09*u)/106)**2
    depth = np.maximum(rim,.58*wing)
    shoulder = np.sin(.033*x-.046*z)+.65*np.cos(.051*x+.017*z)
    floor = -168+4*np.sin(.027*x+.034*z)+2*np.cos(.08*x-.015*z)+1.2*strata
    floor += (36+9*shoulder)*roll(.38,.01,depth)
    floor += 16*roll(.41,.14,depth)*roll(-.15,1.5,shoulder)
    # 拱脚附近形成向厅心倾斜的碎岩台。拱高随支谷、岩肩与主拱交错。
    roof = -118+74*roll(-.025,.57,depth)+80*roll(.17,1,depth)
    roof += 7*np.sin(.034*u+.013*v)-6*shoulder+2.6*strata
    # 断层旁坍下的石台伸入厅中，打破连续的碗形边缘，中央留出穿越通路。
    shelf = np.hypot((u-124+.24*v)*.82,v-119)
    arch = np.hypot(u+157,(v-24)*.73)
    scree = np.maximum(roll(95,12,shelf),.78*roll(87,18,arch))
    floor += scree*(58+10*strata+22*roll(.13,.74,shoulder))
    # 南廊向厅内缓降，尽头保留岩壁与顶板。
    throat = abs(x+4*np.sin(.046*z))
    ramp = roll(-12,-185,z)*roll(85,25,throat)
    floor += 66*ramp
    roof += roll(-56,-176,z)*roll(100,37,throat)*(12+3*strata-roof)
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
        # 破口附近为埋入的根尖保留完整的上覆岩层，外缘顺着原山势回落。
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
    cut = (N-WINDOW)//2
    focus = np.s_[cut:-cut,cut:-cut]
    assert air.sum()==air[focus].sum()
    path = np.s_[N//2-174:N//2-30, N//2-10:N//2+10]
    route = floor[path]
    assert np.all(air[path]) and np.min((roof-floor)[path])>=20
    assert np.abs(np.diff(route,axis=0)).max()<=4
    assert roof[N//2,N//2]-floor[N//2,N//2]>=180 and floor[N//2,N//2]<-100
    assert np.count_nonzero(air[N//2])>=400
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
        parts.append(np.where(air,field,0)[focus].astype(dtype))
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
    cut = (N-WINDOW)//2
    data,views = hall(plants)
    land = dict(**pack('洞室地表.txt',data), edge=N,biome='core:temperate',existing=[3,26,25],
        materials=[r[0] for r in SURFACES],zones=ZONES,
        openings=dict(x=cut,z=cut,width=WINDOW,height=WINDOW,lining=4),cavePlants=cave,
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
