"""倒悬树原格造型。局部 +Y 向上，最高一层 Y=0，裂口朝 -Z。"""
from collections import defaultdict
from math import cos, sin, pi, hypot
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


DARK, BARK = palette('云杉木'), palette('木头')
FERN, JADE = palette('草绿'), palette('通用青绿')
HONEY, SUN = palette('蜂蜜'), palette('通用黄')
LEAVES = [FERN[0], FERN[1], FERN[2], FERN[3], JADE[0], JADE[1], JADE[5], JADE[10], JADE[15]]
WOOD = [DARK[0], DARK[4], DARK[8], BARK[1], BARK[4], BARK[7], HONEY[1], HONEY[2]]
GEM = [HONEY[1], HONEY[2], SUN[0], HONEY[4], SUN[2], HONEY[5], HONEY[6], HONEY[7], HONEY[8]]
LABELS = ['抱岩根', '曲干', '侧枝', '垂叶', '木芯', '琥珀树心', '琥珀', '卷叶']
STOCK = ['悬根木', '悬根木', '悬根木', '玉帘叶', '悬根木', '含琥珀心材', '琥珀', '岩蕨叶']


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


def carve(tree, variant):
    # 把树心嵌进主干。隔一格收一道边，裂隙在最深处仍保留背壁和两侧承重木。
    heart = {}
    for d in range(10, 23):
        t = d-16
        cx = round(.7*sin(t*.48))
        for x in range(-3, 4):
            for z in range(-6, 2):
                p = (x,-d,z)
                if p not in tree:
                    continue
                u = x-cx
                seam = abs(u) <= (1 if -3 <= t <= 3 else 0)
                if z < -1 and seam:
                    del tree[p]
                elif z <= -2 and abs(u) <= 2 and abs(t) <= 5:
                    tree[p] = 1, WOOD[0 if abs(t) < 4 else 6]
                inside = ((u+.18*t)/2.25)**2 + (t/5.1)**2 + ((z+1.15)/2.35)**2
                if inside <= 1 and (z >= -1 or seam):
                    tree.pop(p, None)
                    band = (x+2*d+z+variant) % 9
                    k = 7 if (x == cx-1 and -2 <= t <= 1) else 5 if band < 4 else 4
                    if t >= 3 or t <= -4:
                        k = 2+int(band > 3)
                    if (t, u) in ((0, 0), (1, 0)):
                        k = 8
                    heart[p] = 5, GEM[k]
    connected(tree)
    connected(heart)
    return heart


def branch(tree, a, b, width, part):
    for x, y, z in trail(a, b):
        for dx in range(-width, width+1):
            for dz in range(-width, width+1):
                if dx*dx+dz*dz <= width*width:
                    ink = WOOD[(x+dx+3*(z+dz)+y//5) % 5]
                    tree.setdefault((x+dx,y,z+dz), (part,ink))


def spray(tree, foot, angle, length, wide, tone):
    """侧枝末端呈扇形，外缘叶束比内侧更长，枝间保留透光缝。"""
    x, y, z = foot
    for j in range(-wide, wide+1):
        r = abs(j)/wide
        dx = round((4-2*r)*cos(angle)-j*sin(angle))
        dz = round((4-2*r)*sin(angle)+j*cos(angle))
        tip = (x+dx, y-2-round(2*r), z+dz)
        size = round(length*(1-.47*r)) + ((j+tone)*3 % 4)
        for p in trail(foot, tip):
            tree.setdefault(p, (3,LEAVES[2+tone]))
        for k in range(size):
            offset = round(1.6*sin(pi*k/size))
            ex = tip[0]+round(offset*cos(angle))
            ez = tip[2]+round(offset*sin(angle))
            end = (ex,tip[1]-k,ez)
            color = min(8, int(1+tone+4*k/size)+(j%3 == 0))
            for p in trail(tip if k == 0 else prev, end):
                tree.setdefault(p, (3,LEAVES[color]))
            if k < size*.61:
                inner = (ex-round(cos(angle)),end[1],ez-round(sin(angle)))
                for p in trail(end,inner):
                    tree.setdefault(p, (3,LEAVES[max(0,color-2)]))
            prev = end


def tree_form(v):
    tree = {}
    sign = -1 if v == 1 else 1
    length = [37, 32, 42][v]
    # 在石面沿裂隙伸开的板根。高点横走，越靠主轴越厚。
    for i in range(7):
        a = i*.898+v*.41
        r = 10+(i*3+v)%7
        p = (round(7*cos(a)), -2, round(7*sin(a)))
        q = (round(r*cos(a+.19)), 0, round(r*sin(a+.19)))
        branch(tree, (0,-7,0), p, 1, 0)
        branch(tree, p, q, 1, 0)
        branch(tree, q, (q[0]+round(4*cos(a-.9)),0,q[2]+round(4*sin(a-.9))), 0, 0)
    def center(d):
        s = max(0,d-21)
        return round(sign*(.25*s+sin(.28*s))), -d, round(v*.11*s)
    for d in range(length+1):
        x, y, z = center(d)
        radius = 3.28 + max(0,6-d)*.47 + max(0,1-abs(d-16)/7)*1.16 - max(0,d-21)*.112
        for i in range(-6,7):
            for j in range(-6,7):
                if hypot(i,j) > radius+.29*sin(1.1*i-1.38*j+.31*d):
                    continue
                strand = (3*i+7*j+v+round(sin(.28*d+i)))%13
                tree[x+i,y,z+j] = (0 if d<4 else 1), WOOD[(strand%4)+int(strand<6)*2]
    for i in range(6):
        a = (.36+2.4*i+v*.58) if i else (0 if sign>0 else pi)
        d = 21+round((length-23)*i/5)
        p = center(d)
        r = 11+(i*7+2*v)%5 if i<4 else 8
        knee = (p[0]+round(.6*r*cos(a)), -d-3, p[2]+round(.6*r*sin(a)))
        tip = (p[0]+round(r*cos(a+.17)), -d-6-i%3, p[2]+round(r*sin(a+.17)))
        branch(tree, p, knee, 1, 2)
        branch(tree, knee, tip, 1, 2)
        spray(tree, tip, a, 7+(i*5+v)%8, 4, i%3)
        if i%2 == 0:
            fork = (knee[0]+round(5*cos(a-1)), knee[1]-4, knee[2]+round(5*sin(a-1)))
            branch(tree,knee,fork,0,2)
            spray(tree,fork,a-1,9,3,1)
    spray(tree,center(length),2.3,14,3,1)
    heart = carve(tree,v)
    assert len(tree)+2*len(heart) <= 8192 and (0,0,0) in tree
    assert all(max(abs(x),abs(z))<=24 and -80<=y<=0 for x,y,z in tree)
    return tree, heart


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
    for i in range(7):
        a = 2*pi*i/7+v
        h = 3+(i*4+v)%5
        k = (round(2*cos(a)),h,round(2*sin(a)))
        tip = (round(4*cos(a)),h-1,round(4*sin(a)))
        for p in trail((0,0,0),k):
            plant[p] = 7, LEAVES[1+v+p[1]//2]
        for p in trail(k,tip):
            plant[p] = 7, LEAVES[4+v+i%3]
    return plant


def publish(title, cells, mm, units, *, children=(), purpose, response):
    connected(cells)
    grouped = defaultdict(list)
    for p, (i, rgb) in sorted(cells.items()):
        grouped[i].append((p, [*rgb.to_bytes(3,'big'),0]))
    layers, materials = [], {}
    for i, rows in grouped.items():
        points, inks = zip(*rows)
        layers.append(dict(name=LABELS[i], visible=True,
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
            children = [part('垂枝',['侧枝'],'嵌入下段树干','支撑扇形叶束。','失去连接的叶束跟随断枝。'),
                        part('叶帘',['垂叶'],'生在枝端和干梢','向下伸展，叶束间留有空隙。','叶片脱落不结算琥珀。')]
            if heart:
                children.append(part('琥珀树心',['琥珀树心'],'嵌在干内，裂口向外','积存一颗琥珀。',
                                     '挖走后留下空腔，其他木质保持相连。',True))
            title = name+'倒悬树'+('·含心' if heart else '')
            pair.append(publish(title,trunk | (jewel if heart else plug),100,units,
                            children=children,purpose='以顶根固定的独立树体，向下分枝。',
                            response='支撑断裂时复核连接。'+('只有树心单独产琥珀。' if heart else '仅有木芯，不能采出琥珀。')))
        plain, rare = pair
        assert plain.keys()==rare.keys()
        assert all(plain[p]==rare[p] for p in trunk)
        forms.append([rows(plain,0,1,2),rows(plain,3),rows(plain,4),rows(rare,5)])
    item = publish('琥珀',stone(),50,units,purpose='可单独拾取的树脂化石。',response='拾取后整块从地面移除。')
    herbs = [rows(publish(name,fern(v),100,units,purpose='独立扎根洞底的伴生岩蕨。',
                          response='失去根下支撑时移除，不掉琥珀。'),7) for v,name in enumerate(['青岩蕨','嫩岩蕨'])]
    return units, dict(trees=forms, herbs=herbs, item=rows(item,6))
