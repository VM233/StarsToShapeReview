"""在含主项目的目录运行 python -B -X utf8 制作.py。公开审阅不需要执行脚本。"""
from base64 import b64encode
from collections import defaultdict
from hashlib import sha256
import json
from math import hypot
import 图鉴

import numpy as np
import 造型 as art
from 造型 import HERE, STOCK
from structures import read_scene
from voxel_source import face_swatches, freeze, write_vox

PREVIEW = '工坊预览.html'
NOTES = '接入方案.md'
FOLDER = HERE.name
NAMES = {'cutter':'切石机', 'binder':'捆扎台', 'bale':'双绳方草捆', 'roll':'卷心圆草捆',
         'rick':'尖顶干草垛', 'carrots':'胡萝卜捆', 'wheat':'直立麦捆', 'boards':'木板捆'}
BENCHES = ('cutter','binder')


def check_support(cells, support=None):
    """均匀质量的静态验形。使用底面格的四个角检验质心严格位于接触凸包内。"""
    floor = min(y for x,y,z in cells)
    points = sorted({(x+i,z+j) for x,y,z in cells if y==floor and
                     (support is None or (x,y-1,z) in support) for i,j in ((0,0),(0,1),(1,1),(1,0))})
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
    def chain(seq):
        edge = []
        for p in seq:
            while len(edge)>1 and cross(edge[-2],edge[-1],p)<=0:
                edge.pop()
            edge.append(p)
        return edge[:-1]
    n = len(cells)
    center = (sum(x+.5 for x,y,z in cells)/n, sum(z+.5 for x,y,z in cells)/n)
    hull = chain(points)+chain(reversed(points))
    assert len(hull)>=3 and all(cross(a,b,center)>0 for a,b in zip(hull,hull[1:]+hull[:1])), (center,hull)


def connected(cells):
    unseen = set(cells)
    stack = [unseen.pop()]
    while stack:
        x,y,z = stack.pop()
        for p in ((x+1,y,z),(x-1,y,z),(x,y+1,z),(x,y-1,z),(x,y,z+1),(x,y,z-1)):
            if p in unseen:
                unseen.remove(p)
                stack.append(p)
    assert not unseen, ('孤立体素',len(unseen),min(unseen))


def check_ties(m, kind, mm):
    # 每圈单独取平面，四连通绳路须包住内装物。用八方向查外侧是否能漏到中心。
    ties = {p for p,(g,_,_) in m.cells.items() if g=='扎绳'}
    along = 1 if kind in ('rick','wheat') else 0
    bands = defaultdict(set)
    for p in ties:
        bands[p[along]].add(p[:along]+p[along+1:])
    count = 0
    for layer,section in bands.items():
        low = tuple(map(min,zip(*section)))
        high = tuple(map(max,zip(*section)))
        if min(b-a for a,b in zip(low,high))<2:
            continue  # 侧面短结头
        connected({(u,0,v) for u,v in section})
        center = tuple((a+b)//2 for a,b in zip(low,high))
        assert center not in section
        fill = {center}
        todo = [center]
        while todo:
            x,z = todo.pop()
            assert low[0]<x<high[0] and low[1]<z<high[1], ('绳路未闭合',kind,layer)
            for dx,dz in ((0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1)):
                q = x+dx,z+dz
                if q not in fill and q not in section:
                    fill.add(q)
                    todo.append(q)
        count+=1
    expected = {'carrots':1,'rick':3 if mm==100 else 2,'wheat':2 if mm==100 else 1}.get(kind,2)
    assert count==expected, (kind,count,expected)


def clearance(m):
    """同一轴向切片的最远转角与最近固定面，同时计入滑件从起点到终点的整个扫掠。"""
    d = m.motion
    i,j,k = (0,1,2) if d['axis']=='z' else (0,2,1)
    ax = d['pivot']
    radius = defaultdict(float)
    for p,(name,_,_) in m.cells.items():
        if name in d['spin']:
            r = hypot(abs(p[i]+.5-ax[i])+.5, abs(p[j]+.5-ax[j])+.5)
            radius[p[k]] = max(radius[p[k]],r)
    for p in getattr(m,'winding',{}):
        assert p not in m.cells
        r = hypot(abs(p[i]+.5-ax[i])+.5, abs(p[j]+.5-ax[j])+.5)
        radius[p[k]] = max(radius[p[k]],r)
    fixed = {p for p,(name,_,_) in m.cells.items() if name not in d['spin'] and name!=d['slide']}
    for p,(name,_,_) in m.cells.items():
        if name in d['spin']:
            continue
        delta = d['dx'] if name==d['slide'] else 0
        if delta:
            x,y,z = p
            assert all((a,y,z) not in fixed for a in range(min(x,x+delta),max(x,x+delta)+1)), ('滑动干涉',p)
        u = max(0,abs(p[i]+.5-ax[i]+delta/2)-.5-abs(delta)/2)
        v = max(0,abs(p[j]+.5-ax[j])-.5)
        assert hypot(u,v)>=radius[p[k]], ('旋转干涉',name,p)
    for offset in (0,d['dx']):
        check_support({(x+offset*(g==d['slide']),y,z) for (x,y,z),(g,_,_) in m.cells.items()})
    return radius[int(ax[k])]


def reject(test, *args):
    try:
        test(*args)
    except (AssertionError,ValueError):
        return
    raise AssertionError('反例未被检出')


def counterexamples():
    cutter = art.cutter('云杉木')
    cutter.motion['dx'] = 7
    reject(clearance,cutter)
    binder = art.binder('云杉木')
    binder.put((7,8,5),'架体','云杉木',art.WOODS['云杉木'][2])
    reject(clearance,binder)
    carrots = art.carrots()
    carrots.put((5,-3,-1),'叶冠','胡萝卜叶','73a139')
    reject(check_support,carrots.cells)
    broken = art.roll()
    del broken.cells[3,10,5]
    reject(check_ties,broken,'roll',100)
    reject(face_swatches,np.array([[1,2,3,0]],'u1'),'3:010203:ffe299 3:010203:bd8139')


def face_rules(materials):
    # 两端显示板材横截面，绳索上沿和草茬顶面分别整格换色。
    changes = {}
    for color,mat in materials.items():
        base = color[1:].lower()
        if mat in art.WOODS:
            pal = art.WOODS[mat]
            if base not in pal:
                raise ValueError(base)
            changes[3,base] = pal[min(11,pal.index(base)+1)]
            changes[0,base] = pal[max(0,pal.index(base)-1)]
        if mat=='干草':
            changes[3,base] = art.HAY[min(6,art.HAY.index(base)+1)]
        if mat==art.CORD and base in art.BIND:
            changes[3,base] = art.BIND[min(4,art.BIND.index(base)+1)]
    return ' '.join(f'{side}:{src}:{color}' for (side,src),color in sorted(changes.items()) if color!=src)


def export(m, title, filename, mm, group):
    cells = m.normalized()
    extent = [max(v)+1 for v in zip(*cells)]
    assert len(cells)<=4096 and all(x<=y for x,y in zip(extent,(32,24,24)))
    connected(cells)
    if mm==100:
        check_support(cells)
    if m.motion:
        radius = clearance(m)
    if group not in (*BENCHES,'trio'):
        check_ties(m,group,mm)
    if group=='trio':
        top = {p for p,(g,_,_) in cells.items() if g.startswith('顶捆')}
        check_support(top,cells.keys()-top)
        for label in ('前捆','后捆'):
            lower = {p for p,(g,_,_) in cells.items() if g.startswith(label)}
            check_support(lower)
            reject(check_support,top,lower)
    groups, materials = defaultdict(list), {}
    for p,(layer,mat,ink) in cells.items():
        stock = STOCK.get(mat,0)
        groups[layer].append((p, [*bytes.fromhex(ink),stock]))
        if not stock:
            key = '#'+ink.upper()
            assert materials.setdefault(layer,{}).setdefault(key,mat)==mat
    layers, rules = [], {}
    assert len(groups)<=16
    for label,rows in groups.items():
        points,inks = zip(*rows)
        rules[label] = face_rules(materials.get(label,{}))
        layers.append(dict(name=label,visible=True,facePaint=rules[label],
                           _source=(np.array(points,'i4'),np.array(inks,'u1'))))
    raw,n = write_vox(freeze(dict(id=title,mm=mm,layers=layers)))
    assert n<=255
    path = HERE/filename
    path.parent.mkdir(exist_ok=True)
    if not path.is_file() or path.read_bytes()!=raw:
        path.write_bytes(raw)
    loaded,count,pitch,_ = read_scene(path,4096)
    assert count==len(cells) and pitch==mm and {l['name'] for l in loaded}==set(groups)
    back = {}
    for layer in loaded:
        label = layer['name']
        assert layer.get('facePaint','')==rules[label]
        for p,ink in zip(*layer['_source']):
            back[tuple(p)] = (label,int(ink[3]),bytes(ink[:3]).hex())
    assert back=={p:(g,STOCK.get(mat,0),ink) for p,(g,mat,ink) in cells.items()}
    meta = dict(file=filename,sha256=sha256(raw).hexdigest(),name=title,whole=group!='trio',
                materials=materials)
    ownership(meta, group, groups.keys(), mm)
    if group in BENCHES:
        assert all(mat!=art.CORD for layer,mat,ink in cells.values())
        assert not any('捆' in layer for layer in groups)
    view = dict(name=title,file=filename,mm=mm,size=extent,layers=[])
    if m.motion:
        motion = m.motion.copy()
        low = [min(axis) for axis in zip(*m.cells)]
        motion['pivot'] = [a-b for a,b in zip(motion['pivot'],low)]
        if group=='cutter':
            motion['bladeRadius'] = radius
        if 'bed' in motion:
            x,y,z,depth = motion['bed']
            motion['bed'] = [x-low[0],y-low[1],z-low[2],depth]
            motion['jaw'] -= low[0]
            points = [[a-b for a,b in zip(p,low)] for p in m.winding]
            motion['thread'] = pack('投绳',points,np.array([[*bytes.fromhex(c),0]
                                    for c in m.winding.values()],'u1'),'')
        view['motion'] = motion
    for layer in loaded:
        xyz,inks = layer['_source']
        view['layers'].append(pack(layer['name'],xyz,inks,layer.get('facePaint','')))
        if mm==100 and group in ('bale','roll','rick') and layer['name']=='扎绳':
            # 绳沟是压出来的。投料时延续同一层草茎，绳头走到才让出对应的格。
            loose = [p for p in xyz if group!='bale' or p[2]!=0]
            colors = [art.straw(int(x),int(y),int(z)) for x,y,z in loose]
            paint = face_rules({'#'+ink:'干草' for ink in colors})
            view['loose'] = pack('散草',loose,np.array([[*bytes.fromhex(c),0] for c in colors],'u1'),paint)
    return meta,view


def pack(name,xyz,inks,paint):
    palette,indices = np.unique(inks,axis=0,return_inverse=True)
    assert len(palette)<=255
    data = np.column_stack((xyz,indices.ravel())).astype('u1')
    return dict(name=name,colors=[bytes(v).hex() for v in palette],paint=paint,
                cells=b64encode(data.tobytes()).decode('ascii'))


def node(name,layers,join,role,result,separate=False):
    return dict(name=name,connection=join,function=role,response=result,layers=list(layers),
                detachable=separate,selectWithParent=not separate)


def ownership(meta, group, labels, mm):
    if mm==50:
        meta.update(reason='便携造型随物品整件收纳，无法分别取下部件。',
                    function='供图标、手持与掉落使用。',response='放下时切换为对应的安装造型。')
        return
    if group=='trio':
        meta.update(reason='三次独立放置，只有支撑关系，未共用绳索。',function='两捆并排，上层跨缝。',
                    response='上层先取走，下层仍各自承重。抽走下层须重判支撑。',preview=PREVIEW)
        meta['children'] = [node(label,[g for g in labels if g.startswith(label)],
                                 '横跨下层两捆的顶面。' if label=='顶捆' else '底面独立贴地。',
                                 '整捆搬取，绳结与草料一同移动。','取走仅移除本捆，余下各捆重判支撑。',True)
                            for label in ('前捆','后捆','顶捆')]
    elif group=='cutter':
        meta.update(reason='石墩和轴架共同承受进刀压力，传动件与床身一同安装。',
                    function='沿导轨切制同岩种建材。',response='失去支撑时停机，整台拆除后原地不留转子。',
                    layers=['机座','轴架'],preview=PREVIEW,
                    children=[node('铁质圆刃',['轮刃'],'装在后轴架的黄铜轴承上。','绕横轴切石。','卡住时摇柄和进给一同停止。'),
                              node('手摇曲柄',['曲柄'],'紧固在圆刃正面轴头。','随圆刃同轴转动。','断开后不能继续进刀。'),
                              node('进料滑床',['滑床'],'两侧压条夹住床身导轨。','托料并往复进给。','受阻时停止推进，保留未结算投入。')])
    elif group=='binder':
        meta.update(reason='木马承托绳槽、卷筒和挡板，拆下工作台时共同移走。',
                    function='束紧同类材料，收成可放置的整捆。',response='失稳停机，台内物与架体分开结算。',
                    layers=['架体'],preview=PREVIEW,
                    children=[node('绞绳卷筒',['卷轴'],'左端竖轴固定在木座上。','投绳后绕竖轴收线。','空轴不能扎捆。卡住后余绳停在轴上。'),
                              node('上摇把',['摇把'],'固定在卷筒顶面的轴销。','摇动时卷筒跟转。','停转即停止收线。'),
                              node('双绳槽',['导绳'],'两条绳槽横穿台面，两侧有限位钉。','空槽由铁条衬底，投绳后引导扎绳。','失去绳路时不能成捆。'),
                              node('活动压板',['压板'],'沿台面右端内收。','与固定挡板共同拢料。','卡住时停止合拢，原料仍在槽内。')])
    else:
        meta.update(reason='绳圈固定内装物，放置与拾取都以整捆为单位。',
                    function='独立落地，能整体搬取。',response='解开后整捆消失，不能再从原位取走一份。',
                    layers=[g for g in labels if g!='扎绳'],preview=PREVIEW,
                    children=[node('捆绳',['扎绳'],'沿外缘闭合，结头贴紧内装物。','随内装物移动，受力时保持束紧。',
                                   '不能单独摘掉，解开时与整捆同时结算。')])

TOPICS = {
    'cutter': ('切石机','空床投石，摇柄进刀，从右端取走砌石或石砖。可逐步操作或播放全过程。',
               ['cutter'], '核对五种原岩与十种输出，混岩、夹矿、回收和满载均按原料结算'),
    'binder': ('捆扎台（暂名）','空台投料、上绳，摇把带动压板拢料，绳圈收紧后取走。可逐步操作或播放全过程。',
               ['binder'], '核对投绳、同料成批、选型、解捆、重复取走与破坏回收'),
    'hay': ('干草捆与草垛','两道深绳束方捆，另有卷心圆捆、尖顶垛和三捆叠放示例。',
            ['bale','roll','rick'], '保留散装干草，核对堆叠时单捆选中、取下和失稳'),
    'harvest': ('胡萝卜捆与麦捆','横放根菜，立放麦穗，模型取自对应成熟作物和收获物。',
                ['carrots','wheat'], '核对作物收获入包、捆扎与解开，整捆不能直接吃或播种'),
    'lumber': ('木板捆','两端错叠，按云杉和白桦分捆，保留木种和顺纹。',
               ['boards'], '核对分木种结算、混木拒绝、回收和相邻同材质选区')
}


def write(path,text):
    if not path.is_file() or path.read_text('utf-8')!=text:
        path.write_text(text,'utf-8',newline='\n')


def load_bed(m, goods):
    x,y,z,depth = m.motion['bed']
    parts = goods.normalized()
    w,h,d = [max(v)+1 for v in zip(*parts)]
    # 只量压板覆盖的截面。麦穗和最上方的根尖可伸到压板上方。
    rear = z+(depth-d)//2
    section = [a for a,b,c in parts if b<4 and 1<=rear+c<=9]
    x -= min(section)
    pos = (x,y,rear)
    push = x+max(section)+1-m.motion['jaw']
    assert m.motion['dx']<=push<=0 and d<=depth
    loaded = {(a+x,b+y,c+pos[2]):v for (a,b,c),v in parts.items()}
    assert m.cells.keys().isdisjoint(loaded)
    check_support(loaded,m.cells)
    test = art.Model(m.wood)
    test.motion = dict(m.motion,dx=push)
    test.cells = m.cells | loaded
    test.winding = m.winding
    assert len(test.cells)+len(test.winding)<=4096
    clearance(test)
    # 两侧夹口都必须实际接触。允许刻意外伸的结和短端。
    for side,stop in ((-1,'架体'),(1,'压板')):
        fixed = {(a+push*(g=='压板'),b,c) for (a,b,c),(g,_,_) in m.cells.items() if g==stop}
        assert any((a+side,b,c) in fixed for a,b,c in loaded), (w,h,d,side)
    return dict(offset=[a-min(i) for a,i in zip(pos,zip(*m.cells))],travel=push,
                size=[max(a)+1 for a in zip(*test.normalized())])


def build():
    counterexamples()
    items,models,views = [],[],{}
    benches,goods = {},{}
    for order,(key,(title,summary,kinds,step)) in enumerate(TOPICS.items()):
        variants, forms, paths = [],[],[]
        for kind in kinds:
            recipe = getattr(art,kind)
            for prefix,wood in (('spruce','云杉木'),('birch','白桦木')) if kind in (*BENCHES,'boards') else [('',None)]:
                name = (wood[:2] if wood else '')+NAMES[kind]
                uid = (prefix+'_' if prefix else '')+kind
                form = dict(id=uid)
                for mm,mode,tag in [(100,'placed','放置'),(50,'item','物品')]:
                    shape = recipe(wood,mm==50) if wood else recipe(mm==50)
                    label = name+' · '+tag
                    file = tag+'/'+name+'.vox'
                    meta,view = export(shape,label,file,mm,kind)
                    if mm==100:
                        if kind=='binder':
                            benches[uid] = shape
                        elif kind!='cutter':
                            goods[uid] = shape
                    models.append(meta)
                    views[uid+'_'+mode] = view
                    paths.append(file)
                    form[mode] = file
                    size = ' × '.join(str(s*mm//10) for s in view['size'])
                    variants.append(dict(id=uid+'-'+mode,title=label,file=file,detail=size+' 厘米（宽、高、深）'))
                forms.append(form)
        if key=='hay':
            file = '放置/三捆叠放.vox'
            meta,view = export(art.trio(art.bale()),'三捆叠放',file,100,'trio')
            models.append(meta)
            views['trio'] = view
            paths.append(file)
            variants.append(dict(id='trio',title='三捆叠放',file=file,detail='三个独立的方捆，选中顶捆可看拆下后。'))
        bench = key in BENCHES
        plan = dict(id=key,title=title,category='工作台' if bench else '建造',order=order,
                    kind='新增工作台' if bench else '新增放置物',profile='building',mode='series',
                    summary=summary,cover=paths[0],files=paths+[PREVIEW,'工坊图鉴.svg',NOTES],variants=variants,
                    modelForms=forms,labels={PREVIEW:'工坊交互动效'},
                    evidence=dict(placed=[r['placed'] for r in forms],icon=[r['item'] for r in forms]),
                    integration=[dict(id='supply',title='按普通与高产路线核算净入包、耗时、配方与回收',need='none'),
                                 dict(id='identity',title='核对正式登记、名称和各语言文本，检查重进后材料与状态',need='image'),
                                 dict(id='art',title='对照各款图标、手持、掉落与落地的格距、面色和支撑',need='image'),
                                 dict(id='use',title=step,need='video')])
        if bench:
            plan['integration'].append(dict(id='motion',title='检查传动、进料、卡住停机、取消和恢复，核对联机只产出一次',need='video'))
        else:
            plan['modelOf'] = FOLDER+'/binder'
        items.append(plan)
    for uid,bench in benches.items():
        view = views[uid+'_placed']
        view['fits'] = {name:load_bed(bench,m) for name,m in goods.items()}
    samples = {}
    for uid,cells in art.stone_samples():
        samples[uid] = pack(uid,list(cells),np.array([[*bytes.fromhex(c),0] for c in cells.values()],'u1'),'')
    assert len(samples)==15 and len(models)==23
    for file,label,data in [('staged','items',items),('model-units','models',models)]:
        write(HERE/(file+'.json'),json.dumps({'version':1,label:data},ensure_ascii=False,indent=2)+'\n')
    write(HERE/'原格.js','const workshop = '+json.dumps(dict(views=views,samples=samples),
          ensure_ascii=False,separators=(',',':'))+';\n')
    write(HERE/'工坊图鉴.svg',图鉴.plate(views))
    print('放置与物品',len(models),'切石试样',len(samples),'条目',len(items))


if __name__=='__main__':
    build()
