"""本机源。使用工作终端的真实 VOX 输出和游戏 VXM1 编码，坐标按 X 宽、Y 高、Z 深。"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

here = Path(__file__).resolve().parent
root = here.parents[2]
sys.path[:0] = [str(here),str(root/'Tools/ItemPreview'),str(root/'Tools')]
import 地形
from structures import read_scene
from voxel_source import freeze, write_vox
from CompileVoxelArt import grid_part, write_parts


def palette(name):
    with Image.open(root/'ArtSource/Palettes'/(name+'.png')) as source:
        return [bytes(pixel[:3]).hex() for pixel in source.convert('RGBA').get_flattened_data() if pixel[3]]


woods = {name: palette(name+'木') for name in ('云杉','白桦')}
rock = palette('矿石石头')
sand = palette('粗铁')
clay = palette('蜂蜜')
# 同源冷炉暗面，绝无发光色。取已采用的炉壁、灰缝与炉膛内侧。
soot = ('141314','191518','201d1d','21171a','502919','5d2f1d','76381a')
hearth = {tuple(rgb[:3].tolist()) for layer in read_scene(root/'ArtSource/Items/furnace.vox',262144,include_faces=False)[0]
          for rgb in layer['_source'][1]}
assert all(tuple(bytes.fromhex(c)) in hearth for c in soot)


def put(cells, xyz, group, pigment):
    assert xyz not in cells, (xyz, cells.get(xyz), group)
    cells[xyz] = (group, pigment)


def timber(name, log, h, length, split=0):
    grain = woods[name]
    if h <= 0:
        return (soot[3],soot[5],soot[4])[log%3]
    if split and h > 1:
        return (clay[1+h//3] if name == '云杉' else sand[3+(h//3)%2])
    return grain[(0,3,6,8,4,7,9,2)[log%8]+(h//2)%3]


skin = palette('皮肤')
grey = palette('通用灰')
palette_cut = (skin[1],skin[2],skin[0])


def bundle(name):
    cells = {}
    # 窄腰，叉开的长短端面。绳索在物品格上只占一圈，露出中间的劈面和树皮。
    piles = [(0,10,1,1),(1,11,1,3),(1,10,3,2)]
    for i,(start,end,y,z) in enumerate(piles):
        for x in range(start, end):
            for u,v in ((0,0),(0,1),(1,0),(1,1)):
                if u and v and i!=1 and x in (start,end-1):continue
                if u and v and i!=1:
                    p = clay[1+(x//4)%2] if name=='云杉' else sand[3+(x//4)%2]
                elif name=='白桦' and (i,u,v,x) in ((0,1,0,2),(0,0,0,6),(1,0,1,8),(2,1,0,5),(2,1,1,2)):
                    p = grey[0]
                else:
                    p = woods[name][1+((2*i+2*u+v+x//3)%11)]
                put(cells,(x,y+u,z+v),name+'劈柴',p)
    # 短枝填在扎带的里侧，打结收尾。
    for x in range(2,9):
        put(cells,(x,3,1),'引柴',clay[1] if x not in (2,8) else skin[1])
    for x in (3,7):
        for y,zs in enumerate(((1,2,3,4),(0,5),(0,5),(0,4),(1,4),(2,3))):
            for z in zs:
                put(cells,(x,y,z),'麻绳',[sand[1],sand[2],sand[3],sand[2],sand[3],sand[4]][y])
    for p,c in [((4,2,0),sand[4]),((4,1,0),sand[1]),((5,1,0),sand[2])]:
        put(cells,p,'麻绳',c)
    return cells


def frame(azimuth,tilt):
    # 局部 x 轴横跨柴身，y 轴顺纹，z 轴朝外。每根柴只转一次。
    phi,a = np.radians([azimuth,tilt])
    out = np.array([np.sin(phi),0,np.cos(phi)])
    along = np.array([np.cos(phi),0,-np.sin(phi)])
    up = np.array([0,1,0])
    return np.array([along,up*np.cos(a)-out*np.sin(a),out*np.cos(a)+up*np.sin(a)])


class Part:
    def __init__(self, label, kind, pigments, axes, corner):
        self.label, self.kind = label, kind
        self.local = np.asarray(list(pigments),dtype='i4')
        self.inks = list(pigments.values())
        self.axes, self.corner = axes, np.asarray(corner)
        self.centers = (self.local+.5)@axes + self.corner
        half = .5*np.abs(axes).sum(0)
        self.low = self.centers.min(0)-half
        self.high = self.centers.max(0)+half

    def clearance(self, other):
        # Separating axes for every pair of oriented 10 cm cells.
        coarse = max(np.maximum(self.low-other.high,other.low-self.high))
        if coarse>1e-6:return coarse
        a,b = self.axes,other.axes
        normals = np.vstack((a,b,np.cross(a[:,None],b).reshape(-1,3)))
        lengths = np.linalg.norm(normals,axis=1)
        normals = normals[lengths>1e-7]/lengths[lengths>1e-7,None]
        radii = .5*(np.abs(normals@a.T)+np.abs(normals@b.T)).sum(1)
        return (np.abs((self.centers[:,None]-other.centers)@normals.T)-radii).max(2).min()


def logs(name):
    # 宽柴沿切面互抵，短的一边露出两道错口。整段倾斜，不改变 10 cm 格距。
    for i,(phi,heel,length,tilt) in enumerate(((96,2.38,5,53),(276,2.44,5,57))):
        axes=frame(phi,tilt)
        local={(0,k,0):timber(name,i,k,length) for k in range(length)}
        local.update({(1,k,0):timber(name,i,k,length-1,1) for k in range(length-1)})
        # 劈开的半圆木。厚脊在断面前止住，正反两根在不同侧留出缺口。
        local.update({(i,k,1):timber(name,i+3,k,length) for k in (1,2)})
        yield Part(name+'劈柴'+str(i+1),name+'劈柴',local,axes,heel*frame(phi,0)[2])


def camp(name,rocks):
    parts = []
    def add(part):
        assert abs(part.low[1])<1e-6,(part.label,part.low)
        for previous in parts:
            gap=part.clearance(previous)
            assert gap>=-1e-6,(part.label,previous.label,gap)
        parts.append(part)
    for billet in logs(name):add(billet)
    assert abs(parts[0].clearance(parts[1]))<1e-6
    # 只有木柴有旋转。围石完整地保留在一层世界格，接壤处不出内表面。
    add(Part(地形.LAYER,'围石',rocks,np.eye(3),[0,0,0]))
    # 炭心贴地。逐格扣除斜木和围石已占据的空间，不用发光色。
    ash={}
    for x in range(-4,4):
        for z in range(-4,4):
            r=(x+.5)**2+(z+.5)**2
            if r > 11.8:continue
            point=(x,0,z)
            probe=Part('炭','炭床',{point:soot[0]},np.eye(3),[0,0,0])
            if any(probe.clearance(p)<-1e-6 for p in parts):continue
            ash[point]=(soot[4] if r<2 else (soot[0],soot[3],soot[1],soot[2],grey[0])[(x*2+z//2)%5])
    for p,t in [((-1,1,0),0),((1,1,0),4),((0,1,-2),5),((-1,1,-2),3),((0,1,1),3),((-2,1,-1),1)]:
        if (p[0],0,p[2]) in ash:
            probe=Part('炭','炭床',{p:soot[t]},np.eye(3),[0,0,0])
            if all(probe.clearance(s)>=-1e-6 for s in parts):ash[p]=soot[t]
    add(Part('余炭','炭床',ash,np.eye(3),[0,0,0]))
    print('床',len(ash),'装配边界',np.round(np.min([p.low for p in parts],0),3),np.round(np.max([p.high for p in parts],0),3))
    return parts


def kiln(casting):
    cells = {}
    # 正面朝 -Z。上拱、下风口和通到顶的烟道都挖空，保留炉前台阶。
    for y in range(9):
        r = 2 if y<7 else 1
        for x in range(-r,r+1):
            for z in range(2-r,3+r):
                if y in (1,2,4,5) and abs(x)<=1 and z<4:continue
                if y==6 and x==0 and 0<z<4:continue
                if y>6 and x==0 and z==2:continue
                if y==7 and z==1 and abs(x)==1:continue
                if y in (1,2,4,5,6) and z==4 and abs(x)<=1:
                    c = soot[(y+x)%3]
                elif y in (0,3):
                    c = sand[2+(x//2+z)%2] if z==0 or abs(x)==2 else rock[(x+z)%4]
                elif y==8:
                    c = soot[5] if x else clay[1]
                elif y==7:
                    c = soot[4]
                elif z==0 and y>=4:
                    c = clay[3] if x==0 and y==6 else clay[1+(y==5 or abs(x)==1)]
                elif y==6 and z in (1,2) and abs(x)==1:
                    c = clay[2]
                else:
                    c = (soot[4],clay[0],soot[6],clay[1])[(x//2+y+z//2)%4]
                if y==3 and z in (1,2,3) and x in (-1,1):
                    put(cells,(x,y,z),'铁炉箅',soot[0])
                else:
                    put(cells,(x,y,z),'石座' if y==0 else '烧陶炉身',c)
    if casting:
        # 低矮石台、槽唇与上部流嘴，端头保留两脚之间的阴影。
        for x in range(-6,-2):
            for z in range(4):
                for y in range(3):
                    if y<2 and x in (-5,-4):continue
                    c = sand[2+(x+z)%2] if y==2 else rock[2+(z//2+x)%4]
                    put(cells,(x,y,z),'浇铸台',c)
        for x in range(-6,-2):
            for z in (0,3):
                put(cells,(x,3,z),'浇铸台',sand[4 if x%2 else 3])
        for x,z in ((-3,1),(-3,2),(-4,1)):
            put(cells,(x,4,z),'石流嘴' if x==-4 else '铁箍',sand[2] if x==-4 else '5f5353')
    return cells


def paints(name,kind,inks,index=0,held=False):
    # Material before lighting, in the original local axes of this layer.
    # Only the broken end is pale. The adjacent four faces keep their bark.
    tags = {}
    for c in sorted(set(inks)):
        if kind==name+'劈柴' or kind=='引柴':
            is_birch = name=='白桦'
            cuts = (sand[3],sand[4],skin[4]) if is_birch else palette_cut
            k = (int(c[:2],16)+index)%3
            if held:
                tags[0,c],tags[1,c] = cuts[k],cuts[(k+1)%3]
                continue
            tags[3,c] = cuts[k]
            if c in soot: continue
            if c in woods[name]:
                tone = woods[name].index(c)
                # The split side catches the key light. Occasional birch scars stay on one side.
                split = index%2
                tags[split,c] = (sand[3+(tone>6)] if is_birch else clay[1+(tone>=6)])
                tags[4,c] = grey[0] if is_birch else soot[5]
                if is_birch and tone==(1,4,7,9,5,8,10)[index]:
                    tags[5,c] = grey[1]
                elif not is_birch and tone%4==2:
                    tags[5,c] = clay[0]
    return ' '.join(f'{d}:{a}:{b}' for (d,a),b in sorted(tags.items()) if a!=b)


def bind_paint(layer,mat,rules,kind):
    if rules:
        layer['facePaint']=rules
        mat.update({'#'+rule[-6:].upper():kind for rule in rules.split()})


def write_camp(name,parts):
    label = name+'篝火 · 放置'
    file, binary = label+'.vox', label+'.bytes'
    # 地形格使用原坐标。柴和炭单独写入 VXM1，展示用的 VOX 才同时含有两者。
    center = -np.asarray(地形.FIRST)
    used, layers, sections, materials, sources = set(), [], [], {}, {}
    for part in sorted(parts,key=lambda p:(p.kind!='围石',-len(p.local))):
        assert max(abs(part.low[[0,2]]))<=6 and max(abs(part.high[[0,2]]))<=6
        assert part.high[1]<=5
        lo,hi = part.local.min(0),part.local.max(0)
        wish = part.corner + center
        slots = [(x,0,z) for x in range(-lo[0],12-hi[0]) for z in range(-lo[2],12-hi[2])]
        slots.sort(key=lambda p:float(np.linalg.norm(wish-p)))
        for offset in slots:
            pts = part.local+offset
            if used.isdisjoint(map(tuple,pts)):break
        else:raise ValueError('原件在编辑格上放不下')
        used.update(map(tuple,pts))
        if part.kind=='围石':
            assert np.array_equal(offset,center) and np.array_equal(part.axes,np.eye(3))
        else:
            source = {tuple(p):int.from_bytes(bytes.fromhex(c),'little')|0x80000000
                      for p,c in zip(pts,part.inks)}
            sections.append(grid_part(source,center))
        pigments = np.array([list(bytes.fromhex(c))+[0] for c in part.inks],dtype='u1')
        sources[part.label] = part.centers+center, pigments
        stock='安山岩' if part.kind=='围石' else part.kind
        materials[part.label] = {'#'+c.upper():stock for c in part.inks}
        transform = np.eye(4,dtype='f8')
        transform[:3,:3]=part.axes
        transform[3,:3]=wish-offset@part.axes
        layers.append(dict(name=part.label,visible=True,_source=(pts,pigments),_rest=transform))
        bind_paint(layers[-1],materials[part.label],paints(name,part.kind,part.inks,parts.index(part)),part.kind)
    origin = np.min(list(used),0)
    for layer in layers:
        transform=layer['_rest']
        transform[3,:3]+=origin@transform[:3,:3]-origin
        if np.allclose(transform,np.eye(4)):del layer['_rest']
    raw,_=write_vox(freeze(dict(id=label,mm=100,layers=layers)))
    (here/file).write_bytes(raw)
    loaded,n,mm,_=read_scene(here/file,262144,include_faces=False)
    assert len(loaded)==len(parts) and n==len(used) and mm==100
    spec=[]
    for layer in loaded:
        points,inks=layer['_source']
        matrix=layer.get('_rest',np.eye(4)).astype(float)
        actual=(points+.5)@matrix[:3,:3]+matrix[3,:3]+origin
        expected,ink=sources[layer['name']]
        # 相邻格心最少相隔一整格。按几何距离一一匹配，避免浮点数分处取整边界。
        delta=np.linalg.norm(actual[:,None]-expected,axis=2)
        nearest=delta.argmin(axis=1)
        assert len(set(nearest))==len(actual)==len(expected)
        np.testing.assert_allclose(actual,expected[nearest],rtol=0,atol=1e-5)
        np.testing.assert_array_equal(inks,ink[nearest])
        if layer['name']==地形.LAYER:
            assert '_rest' not in layer and 'facePaint' not in layer
            assert set(map(tuple,points.astype(int)-center))==set(地形.read_cells((here/地形.FILE).read_bytes()))
            continue
        matrix[3,:3]+=(center-origin)@matrix[:3,:3]-(center-origin)
        spec.append(dict(layer=layer['name'],transform=matrix[:,:3].round(8).tolist(),
                         facePaint=layer.get('facePaint','')))
    write_parts(sections,here/binary)
    recipe=label+'.装配.json'
    terrain=dict(layer=地形.LAYER,file=地形.FILE,sha256=hashlib.sha256((here/地形.FILE).read_bytes()).hexdigest(),
                 format='VoxelCell.Packed',order='X,Y,Z',first=地形.FIRST,size=地形.SIZE,material='Stone')
    (here/recipe).write_text(json.dumps(dict(version=2,mm=mm,terrain=terrain,parts=spec),
                                      ensure_ascii=False,indent=2)+'\n','utf-8')
    unit=dict(name=label,file=file,whole=True,sha256=hashlib.sha256(raw).hexdigest(),
              materials=materials,sources={binary:hashlib.sha256((here/binary).read_bytes()).hexdigest()},
              reason='火塘、柴堆与围石作为一个物品取放，食物和火焰由状态控制。',
              function='柴架分出中间火心和前方两处烤位。',response='拆除后实体一并移走，停止发火。')
    unit['children']=[dict(name=kind,layers=[p.label for p in parts if p.kind==kind],
                           detachable=False,selectWithParent=True,connection=detail,function=role,
                           response='随整座火塘取放，不能取走单件。')
                       for kind,detail,role in [
                           (name+'劈柴','两段短劈柴各自落地，斜面交错。','托起中间的低火心。'),
                           ('围石','使用地形安山岩格，沿外缘逐列落地。','前沿留缺口，后排有较高的石肩。'),
                           ('炭床','落在劈柴间的空地。','承接细炭，冷态不发光。')]]
    return unit


def save(label, cells, mm, purpose):
    low = np.min(list(cells),axis=0)
    points = {tuple(np.array(p)-low):v for p,v in cells.items()}
    assert mm==50
    # A single six-connected inventory model.
    reached, stack = set(), [next(iter(points))]
    while stack:
        p = stack.pop()
        if p in reached:continue
        reached.add(p)
        for a in range(3):
            for sign in (-1,1):
                v = list(p)
                v[a] += sign
                if tuple(v) in points: stack.append(tuple(v))
    assert len(reached)==len(points), (label,len(points),len(reached))
    layers, materials = [], {}
    for group in dict.fromkeys(g for g,c in points.values()):
        src = [(p, c) for p,(g,c) in points.items() if g==group]
        xyz = np.array([p for p,c in src],dtype='i4')
        iron = group in ('铁炉箅','铁箍')
        inks = np.array([list(bytes.fromhex(c))+[2 if iron else 0] for p,c in src],dtype='u1')
        layers.append(dict(name=group,visible=True,_source=(xyz,inks)))
        if not iron:materials[group] = {'#'+c.upper():group for p,c in src}
        if '篝火' in label:
            bind_paint(layers[-1],materials[group],paints(label[:2],group,[c for p,c in src],held=True),group)
    raw, _ = write_vox(freeze(dict(id=label,mm=mm,layers=layers)))
    file = label+'.vox'
    if not (here/file).is_file() or (here/file).read_bytes()!=raw:
        (here/file).write_bytes(raw)
    loaded, n, actual, _ = read_scene(here/file,262144,include_faces=False)
    rebuilt = {tuple(p):(layer['name'],bytes(rgb[:3]).hex()) for layer in loaded for p,rgb in zip(*layer['_source'])}
    assert actual==mm and n==len(points) and rebuilt==points
    def material(group):
        if group in ('铁炉箅','铁箍'):return 0x02000000
        if group in ('烧陶炉身','石座','石流嘴','浇铸台','围石'):return 0xd0000000
        return 0x80000000
    data = {p:material(g)|int.from_bytes(bytes.fromhex(c),'little') for p,(g,c) in points.items()}
    extent = np.max(list(points),axis=0)+1
    anchor = tuple(map(int,extent//2))
    binary = label+'.bytes'
    write_parts([grid_part(data,anchor)],here/binary)
    unit = dict(file=file,sha256=hashlib.sha256(raw).hexdigest(),materials=materials,
                sources={binary:hashlib.sha256((here/binary).read_bytes()).hexdigest()},
                name=label,whole=True,reason=purpose,function='整件收纳与取放',
                response='随取放整体切换，拆除后不留散件。火焰、烟、热态和食物不属于静态造型。')
    print(file,extent*mm,n)
    return unit


def main(work):
    rocks=地形.bake(work)
    models, items = [], []
    for key, title, kinds in [('campfire','篝火',('云杉','白桦')),('foundry','熔炼炉',('',)),('furnace','熔炉',('',))]:
        entries, variants, forms = [], [], []
        for name in kinds:
            base = name+title
            part = (('spruce_' if name=='云杉' else 'birch_') if name else '')+key
            if name:
                placed = write_camp(name,camp(name,rocks))
                entries.append(placed)
                variants.append(dict(id=part+'-world',title=name+' · 火塘',file=placed['file'],detail='10 cm 地形格围石，短劈柴低搭交叉'))
            item = save(base+' · 物品',bundle(name) if name else kiln(key=='foundry'),50,
                        '绳结和柴捆不能分取。' if name else '便携炉体以一个物品收纳，炉台与流嘴不在手上操作。')
            entries.append(item)
            variants.append(dict(id=part+'-item',title=(name+' · 柴捆' if name else title+' · 物品'),file=item['file'],detail='5 cm 格，手持、掉落与图标共用'))
            forms.append(dict(id=part,item=item['file'],placed=placed['file'] if name else dict(registered=key)))
        files = [m['file'] for m in entries]
        models.extend(entries)
        evidence = dict(icon=[r['item'] for r in forms])
        if key=='campfire':evidence['placed'] = [r['placed'] for r in forms]
        items.append(dict(id=key, title='篝火 · 柴捆与放置火塘' if key=='campfire' else title+' · 物品模型',
                          category='工作台',profile='building',kind='替换模型',mode='series',
                          summary='云杉与白桦。安山岩沿地图格围成火塘，短柴交叠在暗炭上。' if key=='campfire' else
                          '保留铸台与流嘴，沿用正式安装模型。' if key=='foundry' else '双口冷炉与短烟囱，沿用正式安装模型。',
                          files=files+['接入说明.md']+(['篝火对照.svg','围石格位.svg'] if key=='campfire' else []),
                          sources=([地形.FILE] if key=='campfire' else [])+[s for m in entries for s in m['sources']]+
                          [r['placed'][:-4]+'.装配.json' for r in forms if isinstance(r['placed'],str)],
                          variants=variants,modelForms=forms,
                          cover='篝火对照.svg' if key=='campfire' else files[0],evidence=evidence))
    for file, key, rows in [('model-units.json','models',models),('staged.json','items',items)]:
        (here/file).write_text(json.dumps({'version':1,key:rows},ensure_ascii=False,indent=2)+'\n','utf-8')


if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('制作.py <VerificationStorage 返回的客户端目录>')
    main(sys.argv[1])
    import runpy
    runpy.run_path(str(here/'对照图.py'))['main']()
