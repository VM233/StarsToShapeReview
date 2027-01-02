"""倒悬树原格造型。局部 +Y 向上，根颈挂点 Y=0，埋根越过挂点，裂口朝 -Z。"""
from collections import defaultdict
from math import cos, sin, hypot
from pathlib import Path
from hashlib import sha256
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / 'Tools'), str(ROOT / 'Tools/ItemPreview')]
from structures import read_scene
from voxel_source import freeze, write_vox


def palette(name):
    with Image.open(ROOT/'ArtSource/Palettes'/(name+'.png')) as image:
        return [int.from_bytes(bytes(p[:3]), 'big') for p in image.convert('RGBA').get_flattened_data() if p[3]]


PINE = palette('云杉木')
ASH, STONE, RIND = palette('通用灰'), palette('矿石石头'), palette('粗铁')
HONEY, SUN = palette('蜂蜜'), palette('通用黄')
# Long dark grooves, dry flanks, and pale exposed grain at a broken tip.
WOOD = [PINE[0], PINE[7], PINE[11], ASH[0], ASH[1], STONE[0], RIND[0], RIND[1], RIND[2]]
GEM = [HONEY[1], HONEY[2], SUN[0], HONEY[4], SUN[2], HONEY[5], HONEY[6], HONEY[7], HONEY[8]]
EMISSION = .94
LABELS = ['嵌岩根', '曲干', '枯枝', '断梢', '木芯', '琥珀树心', '琥珀', '蜷叶']
STOCK = ['岩隙枯根', '风化悬根木', '风化悬根木', '风化悬根木', '风化悬根木',
         '自发光琥珀心材', '琥珀', '枯蕨叶']


def trail(a, b):
    """每步只跨过一个格面，细枝和卷尖也不靠角接触。"""
    here = list(a)
    yield tuple(here)
    delta = [v-u for u, v in zip(a, b)]
    steps = [((n+.5)/abs(d), i, 1 if d > 0 else -1)
             for i, d in enumerate(delta) for n in range(abs(d))]
    for _, i, step in sorted(steps):
        here[i] += step
        yield tuple(here)


def connected(cells):
    left = set(cells)
    stack = [left.pop()]
    while stack:
        x, y, z = stack.pop()
        for p in ((x-1,y,z),(x+1,y,z),(x,y-1,z),(x,y+1,z),(x,y,z-1),(x,y,z+1)):
            if p in left:
                left.remove(p)
                stack.append(p)
    assert not left, ('悬空格', len(left), min(left))


def carve(tree, v):
    """沿木纹的斜裂。内层树脂连成一体，露出部分收尖、偏转，在翻卷的树皮下断续出现。"""
    # 每一层的裂口中心和宽度。保留中段的视线，窄端有一小段被树皮盖住。
    seams = [
        [2,2,1,1,1,0,0,0,-1,-1,0,0,-1,-1,-2],
        [-2,-1,-1,0,0,1,1,0,0,0,-1,-1,-1,0,0],
        [0,-1,-1,-1,0,0,0,0,1,1,2,2,1,1,1]]
    widths = [
        [1,0,1,1,2,2,2,3,2,1,1,0,1,1,1],
        [1,1,0,1,1,2,3,2,2,1,2,1,1,0,1],
        [1,1,1,0,1,1,2,3,2,2,2,1,0,1,1]]
    heart = {}
    for i,(cx,w) in enumerate(zip(seams[v],widths[v])):
        d = 9+i
        half = min(2, i, 14-i)
        left = cx-(w==3 or w==2 and i%4>=2)
        for x in range(-4,5):
            u = abs(x-cx)
            exposed = left<=x<left+w
            # The buried centre is wider and darker than its visible lip.
            # The hidden pocket stays in the inner five columns. Widening
            # it with the outer split would cut the remaining bark free.
            if u<=half and abs(x)<=2:
                for z in range(-2 if u<half or exposed else -1, 1+(u<half)):
                    p = (x,-d,z)
                    tree.pop(p,None)
                    heart[p] = 5,GEM[1+int(u<half)+int(z<0)]
            if exposed:
                # Air in front of the irregular resin seam, never a plaque.
                lip = -3 if i in (3,6,7,8,10) else -2
                for z in range(-6,lip):
                    tree.pop((x,-d,z),None)
                for z in range(lip,0):
                    p = (x,-d,z)
                    tree.pop(p,None)
                    heat = 1+int(i in range(3,12))+int(i in range(5,10))
                    if x==cx:
                        heat += 2 if i in (6,7,10) else 1
                    heart[p] = 5,GEM[heat]
            elif u<=2:
                # A raised bark edge follows the split rather than outlining it.
                for z in range(-5,-1):
                    p = (x,-d,z)
                    if p in tree:
                        tree[p] = 1, WOOD[0 if u<=1 else 2]
                        break
    connected(heart)
    connected(tree)
    return heart


def limb(tree, points, widths, part, tone):
    """一条主干线连同直角折点按面连通，粗枝向末梢逐格收尖。"""
    for j,(a,b) in enumerate(zip(points,points[1:])):
        steps = list(trail(a,b))
        for k,(x,y,z) in enumerate(steps):
            f = k/max(1,len(steps)-1)
            width = widths[j]*(1-f)+widths[j+1]*f
            r = int(width)
            for dx in range(-r,r+1):
                for dz in range(-r,r+1):
                    for dy in range(-r,r+1):
                        if dx*dx+dz*dz+dy*dy>width*width:
                            continue
                        i = tone + (dx-dz+3*dy>0) + (dy<0) - (dx+dz>1)
                        tip = part==2 and j==len(points)-2 and k>=len(steps)-2
                        tree.setdefault((x+dx,y+dy,z+dz),
                                        (3 if tip else part,WOOD[min(8,i+2*tip)]))


def roots(tree,v):
    # Unequal buttresses spread along bedding planes, then dive back into rock.
    # Their last few cells are embedded in the matching roof, not decorations.
    for j,(azimuth,reach,depth) in enumerate([
            (.06,18,6),(1.14,13,5),(1.87,19,4),(3.06,16,7),(4.10,20,5),(5.42,14,7)]):
        a = azimuth+v*.44
        turn = (-1 if j%2 else 1)*(.16+.05*v)
        def at(r,y,bend=0):
            return round(r*cos(a+bend)),y,round(r*sin(a+bend))
        elbow = at(7,-5-(j%3),turn)
        knee = at(reach-4,-2,turn*.3)
        limb(tree,[(0,-10,0),elbow,knee,at(reach,depth,-turn*.32)],
             [2.65,2.35 if j%2 else 3.1,1.65,.7],0,2+j%3)
        fork = at(reach-2,-3,turn*2.2)
        limb(tree,[elbow,fork,at(reach+1,4,turn*2.6)],[1.6,1.1,0],0,3+j%2)
        if j%2==0:
            limb(tree,[knee,at(reach+2,-2,-turn),at(reach+4,3,-turn*1.4)],[1.3,1.,0],0,3)


# Each silhouette has its own broken leader and an unequal counterweight.
# Branch coordinates start below the split. Positive X is right from the front.
BOUGHS = [
    [[(0,-23,0),(-6,-29,0),(-13,-31,-2),(-18,-37,-3),(-20,-46,0)],
     [(0,-26,0),(5,-33,0),(11,-35,1),(15,-41,3),(14,-49,4)],
     [(0,-26,0),(-1,-32,6),(-5,-35,12),(-3,-43,16)],
     [(0,-24,0),(4,-28,-5),(6,-36,-10),(10,-41,-13)],
     [(0,-29,0),(1,-36,-1),(-3,-43,-2),(-6,-52,1)]],
    [[(0,-22,0),(3,-29,0),(9,-34,1),(17,-36,-2),(21,-41,-3)],
     [(0,-25,0),(-6,-27,2),(-10,-34,2),(-9,-42,4)],
     [(0,-27,0),(4,-31,6),(12,-36,10),(16,-45,12)],
     [(0,-26,0),(-2,-32,-4),(2,-38,-9),(0,-45,-14)],
     [(0,-28,0),(4,-37,-2),(10,-41,2),(9,-50,3)]],
    [[(0,-24,0),(-4,-31,1),(-11,-38,2),(-12,-45,4),(-10,-54,5)],
     [(0,-27,0),(6,-31,-3),(9,-39,-1),(8,-49,2)],
     [(0,-26,0),(2,-34,7),(6,-39,11),(5,-52,13)],
     [(0,-25,0),(-4,-29,-5),(-7,-39,-9),(-11,-44,-14)],
     [(0,-28,0),(-2,-36,-1),(2,-44,-3),(1,-50,0),(4,-59,-2)]]]


def canopy(tree,v):
    for j,line in enumerate(BOUGHS[v]):
        limb(tree,line,([3.1,2.25,1.55,1.1,.2] if len(line)==5 else [2.5,1.85,1.15,.4]),2,2+j%3)
        # Narrow side twigs emerge from the outer bend, leaving air between tiers.
        for k in (1,2):
            x,y,z = line[k]
            angle = j*1.67+v*.5+k*2.1
            ax,az = round(4.6*cos(angle)),round(4.6*sin(angle))
            length = (5+((j*2+k)%4)) if v!=2 else 10
            elbow = x+ax,y-3,z+az
            end = x+ax*2,y-length,z+az*2
            tip = end[0]+round(az*.42),end[1]-3-k,end[2]-round(ax*.42)
            limb(tree,[line[k],elbow,end,tip],[1.52,1.08,.48,0],2,4-j%2)
            limb(tree,[end,(end[0]-az,end[1]-2,end[2]+ax)],[.65,0],2,5)
        a,b,c = line[-2]
        side = 1 if j%2 else -1
        limb(tree,[(a,b,c),(a+3*side,b-3,c-2),(a+side*4,b-8,c-2)],
             [1.25,.72,0],2,3+j%2)


def tree_form(v):
    tree = {}
    for d in range(32):
        # Longitudinal grooves wrap the grain; the root flare and knot are offset.
        cx = round(1.35*sin((d-2)*.19)) if d<9 else 0
        cz = -int(4<=d<=7)
        radius = 3.42+max(0,9-d)*.48+1.05*max(0,1-abs(d-16)/7)-max(0,d-22)*.105
        for x in range(-8,9):
            for z in range(-8,9):
                line = .22*sin(1.7*x+v+.17*d)+.25*sin(2*z+x-.13*d)
                if hypot(x-cx,z-cz)>radius+line:
                    continue
                stripe = sin(1.8*x+.67*z+v+.09*d)+sin(1.6*z-.05*d)
                tone = 0 if stripe< -1.28 else 1 if stripe<-.6 else 2 if stripe<.28 else 4 if stripe<1.2 else 6
                tree[x,-d,z] = (0 if d<8 else 1),WOOD[tone]
    roots(tree,v)
    canopy(tree,v)
    heart = carve(tree,v)
    assert len(tree)+2*len(heart)<=8192 and (0,0,0) in tree
    assert all(max(abs(x),abs(z))<=24 and -80<=y<=(8 if part==0 else 0)
               for (x,y,z),(part,_) in tree.items())
    return tree,heart


def stone():
    stone = {}
    for y, (left, right, radius) in enumerate([(-1,1,1),(-2,2,1),(-2,2,2),(-2,1,2),(-1,1,1),(0,1,0)]):
        for x in range(left,right+1):
            for z in range(-radius,radius+1):
                if abs(x)+abs(z)>3:
                    continue
                k = 1+y+int(x<=0)-int(z>0)
                if (x,y,z) in ((-1,3,-2),(0,4,-1),(0,5,0)):
                    k = 8
                stone[x,y,z] = 6,GEM[k]
    return stone


def fern(v):
    plant = {}
    for i in range(5+v):
        a = i*2.4+v
        h = 2+(i+v*2)%3
        knee = round(1.4*cos(a)),h,round(1.4*sin(a))
        end = round((3+v)*cos(a)),h-1,round((3+v)*sin(a))
        for p in trail((0,0,0),knee):
            plant[p] = 7,WOOD[1+v+(i%2)]
        for p in trail(knee,end):
            plant[p] = 7,WOOD[4+i%3]
        plant[end[0],end[1]-1,end[2]] = 7,WOOD[6+i%3]
    return plant


def publish(title, cells, mm, units, *, children=(), purpose, response):
    connected(cells)
    grouped = defaultdict(list)
    for p, (i, rgb) in sorted(cells.items()):
        grouped[i].append((p, [*rgb.to_bytes(3,'big'),0]))
    layers, materials = [], {}
    for i, rows in grouped.items():
        points, inks = zip(*rows)
        layers.append(dict(name=LABELS[i], visible=True, emission=EMISSION if i==5 else 0,
                           _source=(np.array(points,'i4'),np.array(inks,'u1'))))
        materials[LABELS[i]] = {'#'+bytes(ink[:3]).hex().upper():STOCK[i] for ink in inks}
    data, colors = write_vox(freeze(dict(id=title,mm=mm,layers=layers)))
    assert colors <= 255
    path = HERE/(title+'.vox')
    path.write_bytes(data)
    loaded, total, pitch, _ = read_scene(path,8192,include_faces=False)
    assert total == len(cells) and pitch == mm
    # 预览读取器将包围盒移到零点，转回树根和物品原点。
    origin = np.min(list(cells), axis=0)
    back = {}
    for layer in loaded:
        assert layer.get('emission',0)==(EMISSION if layer['name']==LABELS[5] else 0)
        for point, color in zip(*layer['_source']):
            back[tuple(map(int,point+origin))] = LABELS.index(layer['name']), int.from_bytes(bytes(color[:3]),'big')
    assert back == cells
    units.append(dict(file=path.name, sha256=sha256(data).hexdigest(),name=title,whole=True,
                      reason=purpose,function=purpose,response=response,materials=materials,
                      layers=[LABELS[i] for i in grouped if not children or i in (0,1,4)],
                      children=children))
    print(title, pitch, total, colors)
    return back


def part(name, layers, connection, purpose, response, loose=False):
    return dict(name=name, layers=layers, connection=connection, function=purpose,
                response=response, detachable=loose, selectWithParent=not loose)


def rows(cells, *indices):
    return [list(p)+[ink] for p,(i,ink) in sorted(cells.items()) if i in indices]


def models():
    units, forms = [], []
    for v, name in enumerate(['展枝','偏冠','长帘']):
        trunk, jewel = tree_form(v)
        plug = {p:(4, WOOD[2+sum(p)%4]) for p in jewel}
        pair = []
        for heart in (False, True):
            children = [part('枯枝',['枯枝','断梢'],'嵌入下段树干','歪斜的干枝向下分叉，断梢露出浅色木质。',
                             '脱离主干后随断枝掉落，不结算琥珀。')]
            if heart:
                children.append(part('琥珀树心',['琥珀树心'],'埋在树干内，沿木纹从裂口露出','内含一块琥珀，树脂本身发光。',
                                     '挖走后留下暗腔，木质保持相连，树干上的暖光消失。',True))
            title = name+'倒悬树'+('·含心' if heart else '')
            pair.append(publish(title,trunk | (jewel if heart else plug),100,units,
                            children=children,purpose='以嵌入岩层的老根固定，风化枯枝向下分叉。',
                            response='支撑断裂时复核连接。'+('只有树心单独产琥珀。' if heart else '仅有木芯，不能采出琥珀。')))
        plain, rare = pair
        assert plain.keys()==rare.keys()
        assert all(plain[p]==rare[p] for p in trunk)
        forms.append([rows(plain,1,2,3),rows(plain,0),rows(plain,4),rows(rare,5)])
    item = publish('琥珀',stone(),50,units,purpose='可单独拾取的树脂化石。',response='拾取后整块从地面移除。')
    herbs = [rows(publish(name,fern(v),100,units,purpose='岩屑缝隙间伏地的枯蕨。',
                          response='失去根下支撑时移除，不掉琥珀。'),7) for v,name in enumerate(['卷叶枯蕨','伏地枯蕨'])]
    return units, dict(trees=forms, herbs=herbs, item=rows(item,6))
