"""切石与捆扎的原格稿。X 横向、Y 向上，-Z 为操作侧，位置均为整数下角。"""
from itertools import product
from math import atan2, hypot, pi
from pathlib import Path
import sys

from PIL import Image
import yaml

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path[:0] = [str(PROJECT/'Tools'), str(PROJECT/'Tools/ItemPreview')]
from VoxelArchive import decode
from rock_families import HOSTS, host_materials, item_key

CONFIG = PROJECT/'Assets/SharedCore/Content/GameResources/Configurations'
ITEM = PROJECT/'Assets/GameResources/Configurations/ItemAppearances'


def colors(name):
    with Image.open(PROJECT/'ArtSource/Palettes'/(name+'.png')) as image:
        return [bytes(p[:3]).hex() for p in image.convert('RGBA').get_flattened_data() if p[3]]


def inventory(group, name):
    src = ITEM/group/(name+'.bytes')
    (size, _, values), = decode(src.read_bytes())
    sx, sy, sz = size
    assert max(size) <= 15 and len(values) == sx*sy*sz
    return {(i % sx, i//sx % sy, i//sx//sy): n.to_bytes(4, 'little')[:3].hex()
            for i, n in enumerate(values) if n}


def stone_samples():
    assert host_materials() == set(HOSTS)
    for key, _ in HOSTS.values():
        for form in ('raw', 'masonry', 'brick'):
            uid = item_key(key, form)
            cfg = CONFIG/'GamePrefabs/ItemConfig'/(uid+'.asset')
            assert ('_id: '+uid+'\n') in cfg.read_text('utf-8-sig')
            src = inventory('Terrain', uid)
            assert len(src) == (125 if form == 'brick' else 119)
            yield uid, src


def mature(name):
    def record(path):
        doc = path.read_text('utf-8-sig')
        return yaml.safe_load(doc[doc.index('MonoBehaviour:'):])['MonoBehaviour']
    root = CONFIG/'Farming'
    cfg = record(root/(name+'.asset'))
    path = root/'Models'/(name+'_3.asset')
    assert cfg['harvestItem'] == name and cfg['stages'][3]['guid'] == yaml.safe_load(
        path.with_suffix('.asset.meta').read_text('utf-8-sig'))['guid']
    cells = {}
    stamps = record(path)['stamps']
    assert len(stamps) <= 68
    for row in stamps:
        assert set(row['size'].values()) == {.1} and set(row['angles'].values()) == {0}
        point = tuple(round(row['position'][d]*10-.5) for d in 'xyz')
        assert all(abs((a+.5)/10-row['position'][d]) < 1e-6 for a,d in zip(point,'xyz'))
        cells[point] = bytes(round(row['color'][c]*255) for c in 'rgb').hex()
    assert len(cells) == len(stamps)
    return cells


WOODS = {'云杉木': colors('云杉木'), '白桦木': colors('白桦木')}
IRON, BRASS = colors('铁'), colors('黄铜')
ROCK, FIBRE = colors('矿石石头'), colors('粗铁')
HAY = sorted(set(inventory('Terrain','hay').values()))
BIND = [WOODS['云杉木'][i] for i in (0, 3, 7, 10, 11)]
CORD = '麻绳'
STOCK = {'铁': 2, '黄铜': 8}


class Model:
    def __init__(self, wood=None):
        self.cells = {}
        self.wood = wood
        self.motion = {}

    def put(self, p, group, mat, color):
        assert p not in self.cells, (p, self.cells.get(p), group)
        self.cells[p] = group, mat, color

    def box(self, group, origin, size, mat, axis=0, seed=0):
        """板长方向留连续明暗段，层间错接，用料在部件上指定。"""
        x0,y0,z0 = origin
        for a,b,c in product(*(range(n) for n in size)):
            x,y,z = x0+a,y0+b,z0+c
            t,u,v = ((x,y,z),(y,z,x),(z,x,y))[axis]
            k = seed + u*3 + v*7
            segment = (t + k%5)//(3+k%4)
            if mat == self.wood:
                ink = WOODS[mat][(2,5,7,9,6,3,8,10,4,11,8)[(k+segment+seed)%11]]
            elif mat == '安山岩':
                ink = ROCK[(0,3,5,6,9,8,5,2)[(k+segment)%8]]
            elif mat == '铁':
                ink = IRON[(0,2,3,5,6,4,8)[(k+segment)%7]]
            elif mat == '黄铜':
                ink = BRASS[(3,6,8,9)[(k+t)%4]]
            else:
                raise ValueError(mat)
            self.put((x,y,z),group,mat,ink)

    def tie(self, x, perimeter, light=False):
        for y,z in perimeter:
            shades = FIBRE if light else BIND
            self.put((x,y,z),'扎绳',CORD,shades[(2*y+z+x)%4+1])

    def normalized(self):
        low = tuple(map(min,zip(*self.cells)))
        return {tuple(i-j for i,j in zip(p,low)):v for p,v in self.cells.items()}


def outline(y0,y1,z0,z1):
    return [(y,z) for y in range(y0,y1+1) for z in range(z0,z1+1)
            if y in (y0,y1) or z in (z0,z1)]


def straw(x,y,z):
    # 侧面压出长茎和几束深色草，端面改为短茬。
    row = (y*7+z*3)%11
    band = (x+row%4)//(3+row%3)
    return HAY[(4,5,5,6,5,4,3,4,5,6,4,5,3)[(row+band*3)%13]]


def bale(held=False):
    m = Model()
    w,h,d = (9,4,5) if held else (14,6,8)
    ties = (2,w-3) if held else (3,w-4)
    for x,y,z in product(range(w),range(h),range(d)):
        edge = y in (0,h-1) and z in (0,d-1)
        if edge and x not in ties:
            continue
        if x in ties and (y in (0,h-1) or z in (0,d-1)):
            continue
        if x in (0,w-1) and (y,z) in ((h-1,1),(0,d-2)):
            continue
        if not held and y == h-2 and z in (0,d-1) and x not in ties:
            ink = HAY[2+(x//5+z)%2]
        elif x in (0,w-1):
            ink = HAY[(3,5,6,4,4,5,3)[(y*2+z//2+x)%7]]
        else:
            ink = straw(x,y,z)
        m.put((x,y,z),'压草', '干草', ink)
    for x in ties:
        m.tie(x,outline(0,h-1,0,d-1))
    # 结头收在侧面，上下接触面都没有凸出的结。
    m.put((ties[0]+1,h//2,-1),'扎绳',CORD,BIND[3])
    m.put((ties[0],h//2,-1),'扎绳',CORD,BIND[1])
    return m


def trio(single):
    m = Model()
    # 绳结同向，两捆平放，顶捆跨过下层中缝。
    for label,dx,dy,dz in [('前捆',0,0,0),('后捆',0,0,10),('顶捆',1,6,5)]:
        for (x,y,z),(group,mat,ink) in single.cells.items():
            m.put((x+dx,y+dy,z+dz),label+group,mat,ink)
    return m


def roll(held=False):
    m = Model()
    w,r = (8,3) if held else (12,5)
    for x in range(w):
        belt = x in (w//4,w-1-w//4)
        for y,z in product(range(-r,r+1), repeat=2):
            dist = hypot(y,z)
            if dist > r+.24:
                continue
            if belt and hypot(abs(y)+1,abs(z)+1)>r+.24:
                m.tie(x,[(y+r,z+r)])
            else:
                if x in (0,w-1):
                    curl = (dist-atan2(y,z)/pi)%2
                    ink = HAY[2 if curl<.54 else 4 if curl<1.19 else 6]
                else:
                    ink = straw(x,y,z)
                m.put((x,y+r,z+r),'草卷','干草',ink)
    return m


def rick(held=False):
    m = Model()
    widths = (3,3,2,2,2,1,0) if held else (5,5,5,5,4,4,4,4,3,3,2,2,1,0)
    for y,r in enumerate(widths):
        def inside(a,b):
            return a*a+b*b <= (r+.4)**2
        for x,z in product(range(-r,r+1),repeat=2):
            if not inside(x,z):
                continue
            edge = not inside(abs(x)+1,abs(z)+1)
            if edge and y in ((2,4) if held else (2,6,10)):
                m.put((x,y,z),'扎绳',CORD,BIND[(x+2*z)%5])
            else:
                j = (x*3 + z*7 + y//4)%9
                ink = HAY[(4,5,6,5,3,4,6,4,5)[j]]
                if r and r!=widths[min(y+1,len(widths)-1)] and edge:
                    ink = HAY[3+(j%2)]
                m.put((x,y,z),'垛身','干草',ink)
    return m


def boards(wood,held=False):
    m = Model(wood)
    w,d,rows = (10,4,3) if held else (16,6,4)
    for row in range(rows):
        for strip in (0,1):
            start = (row+strip)%2
            m.box('板叠',(start,1+row,1+strip*(d//2)),(w-1,1,d//2),wood,0,row)
    light = wood=='云杉木'
    for x in (w//4,w-1-w//4):
        m.tie(x,outline(0,rows+1,0,d+1),light)
    m.put((w//4+1,rows,0),'扎绳',CORD,(FIBRE if light else BIND)[2])
    return m

def carrots(held=False):
    m = Model()
    if held:
        src = {(y-7,x-2,z-2):rgb for (x,y,z),rgb in inventory('Harvest','carrot').items()}
    else:
        src = {(y,x,z):rgb for (x,y,z),rgb in mature('carrot').items()}
    # 采后剪齐会互碰或顶地的侧叶。保留每根主根、根肩、叶心与外沿分叉。
    gap = 5 if held else 4
    for i,(dx,dy,dz) in enumerate([(0,0,-gap//2),(0 if held else 1,0,(gap+1)//2),
                                     (0 if held else -1,gap,0)]):
        for (x,u,v),color in src.items():
            a,b = ((u,v),(-u,-v),(v,-u))[i]
            leaf = color[0] in '456789'
            if leaf and not held and ((i<2 and (a>1 or a< -2)) or (i==0 and b>1) or
                                      (i==1 and b< -1) or (i==2 and a< -2)):
                continue
            m.put((x+dx,a+dy,b+dz),'叶冠' if leaf else '主根',
                  '胡萝卜叶' if leaf else '胡萝卜', color)
    # 两排错开，绳圈沿外轮廓转角，顶端压住第三根。
    span = 3 if held else 2
    left = -gap//2-span
    right = (gap+1)//2+span
    path = set()
    for y in range(-span,gap+span+1):
        taper = min(2,max(0,(y-1)//2))
        for z in (left+taper,right-taper):
            path.add((y,z))
            if y>1 and y%2 and taper<=2:
                path.add((y,z+(-1 if z<0 else 1)))
        if y in (-span,gap+span):
            path.update((y,z) for z in range(left+taper,right-taper+1))
    x = 0 if held else -1
    m.tie(x,sorted(path))
    for a,b in ((1,1),(1,2),(2,1)):
        m.put((x+a,b,left),'扎绳',CORD,BIND[a+b-1])
    return m


def wheat(held=False):
    m = Model()
    if held:
        # 三支错高的穗保留收获物上半段。扎紧后茎脚并拢，露出下端。
        src = inventory('Harvest','wheat')
        for a,b,start in ((-2,-1,4),(3,-1,3),(0,2,5)):
            for (x,y,z),ink in src.items():
                if y>=7:
                    m.put((a+x-2,y-7+start,b+z-1),'茎穗','麦穗',ink)
            for y in range(start):
                m.put((a,y,b),'茎穗','麦秆',HAY[3+(a+b+y//3)%3])
        for y in range(3):
            for x,z in product(range(-2,4),range(-1,3)):
                if (x,y,z) not in m.cells:
                    m.put((x,y,z),'茎穗','麦秆',HAY[3+(x+z+y//2)%3])
        for x,z in outline(-3,4,-2,3):
            m.put((x,2,z),'扎绳',CORD,BIND[(x-z)%5])
        m.put((0,2,-3),'扎绳',CORD,BIND[3])
    else:
        # 收割后根以下留田，把成熟穗向四周展开，腰间茎秆束紧。
        src = mature('wheat')
        for i,(a,b) in enumerate(((-1,-1),(1,-1),(1,1),(-1,1),(0,0))):
            for (x,y,z),ink in src.items():
                if y<0 or (y<7 and (x or z)):
                    continue
                u,v = ((x,z),(-z,x),(-x,-z),(z,-x),(x,z))[i]
                if y<7:
                    # 在两个整格拐点向内收束，穗梗之间保留空隙。
                    reach = 2 if y==0 else 1 if y<5 else 2 if y==5 else 3
                    last = 2 if y==1 else 1 if y==5 else 2 if y==6 else reach
                    if last!=reach and i<4:
                        for p in ((a*last,y,b*last),(a*last,y,b*reach)):
                            m.put(p,'茎穗','麦秆',ink)
                    m.put((a*reach,y,b*reach),'茎穗','麦秆',ink)
                else:
                    h = (0,1,0,1,2)[i]
                    if y==7 and not x and not z:
                        for dh in range(h):
                            m.put((3*a,y+dh,3*b),'茎穗','麦秆',HAY[4])
                    m.put((3*a+u,y+h,3*b+v),'茎穗','麦穗',ink)
        # 外侧四支收短，穗转向空隙。根端形成连续的切口。
        for i,(a,b) in enumerate(((1,0),(0,1),(-1,0),(0,-1))):
            for y in range(6):
                m.put((a,y,b),'茎穗','麦秆',HAY[3+(i+y//4)%3])
            for y in (0,1,2,5):
                m.put((2*a,y,2*b),'茎穗','麦秆',HAY[4+i%2])
            m.put((3*a,5,3*b),'茎穗','麦秆',HAY[4])
            for (x,y,z),ink in src.items():
                if y>=7:
                    m.put((3*a+x,y-1,3*b+z),'茎穗','麦穗',ink)
        for x,z in product(range(-2,3),repeat=2):
            if (x,0,z) not in m.cells:
                m.put((x,0,z),'茎穗','麦秆',HAY[3+(x-z)%3])
        for y in (3,4):
            for x,z in outline(-2,2,-2,2):
                m.put((x,y,z),'扎绳',CORD,BIND[(x-z+y)%5])
        for p in ((0,4,-3),(-1,4,-3),(0,3,-3),(1,2,-3),(1,3,-3)):
            m.put(p,'扎绳',CORD,BIND[3])
    return m

def blade(m,cx,cy,z,small):
    """圆刃的轮毂、摇臂和柄是一件刚性转子。主轴从机背穿到操作侧。"""
    r = 3 if small else 5
    for a,b in product(range(-r,r+1),repeat=2):
        d = hypot(a,b)
        if small:
            if d>3.2:
                continue
        else:
            if d>5.6 or (d>4.95 and (atan2(b,a)*6/pi)%1<.41):
                continue
            if (abs(a),abs(b)) in ((2,2),(3,0),(0,3)):
                continue
        if d<=1.2:
            stock, ink = '黄铜', BRASS[5+(a+b)%5]
        else:
            stock = '铁'
            grade = 10+(a-b)%4 if d>r-.85 else (0 if d>r-1.7 else 3+(a+2*b)%4)
            ink = IRON[grade]
        m.put((cx+a,cy+b,z),'轮刃',stock,ink)
    front = z-1
    if not small:
        for a,b in product(range(-1,2),repeat=2):
            m.put((cx+a,cy+b,front),'轮刃','黄铜',BRASS[2+(a-b)%6])
        front-=1
    m.box('曲柄',(cx,cy,front),(r,1,1),'铁')
    m.box('曲柄',(cx,cy,front-1),(1,1,1),'黄铜')
    m.box('曲柄',(cx+r-1,cy,front-2),(1,1,2),m.wood,2)
    m.box('曲柄',(cx+r-1,cy,front-3),(1,1,1),'黄铜')


def cutter(wood,held=False):
    m = Model(wood)
    if held:
        for x in (1,9):
            m.box('机座',(x,0,0),(2,1,6),'安山岩',2)
            for z in (0,4):
                m.box('机座',(x,1,z),(2,2,2),wood,1)
        m.box('机座',(0,3,0),(12,1,6),'安山岩')
        m.box('轴架',(6,4,4),(3,5,2),wood,1)
        m.box('轴架',(7,8,3),(1,1,1),'铁')
        m.box('滑床',(0,4,1),(4,1,3),wood)
        m.box('滑床',(0,5,1),(1,1,3),'铁',2)
        blade(m,7,8,2,True)
        return m
    # 石墩接两副木马，留出排屑空腔。压条、过轴箍用铁，定位销用黄铜。
    for x in (1,16):
        m.box('机座',(x,0,0),(5,1,11),'安山岩',2)
        for z in (0,7):
            m.box('机座',(x,1,z),(5,1,4),'安山岩',2)
            m.box('机座',(x+1,2,z+1),(3,4,2),wood,1)
            m.box('机座',(x+1,4,z),(3,1,1),'铁')
            m.box('机座',(x+2,4,z-1),(1,1,1),'黄铜')
    m.box('机座',(5,2,1),(12,1,2),wood)
    m.box('机座',(5,2,8),(12,1,2),wood)
    m.box('机座',(0,6,0),(22,1,11),wood)
    for z in range(11):
        m.box('机座',(0,7,z),(22,1,1),'铁' if z in (2,6) else '安山岩')
    for x in (0,6,15,21):
        m.box('机座',(x,6,-1),(1,2,1),'铁',1)
        m.box('机座',(x,7,-2),(1,1,1),'黄铜')
    for x in (7,15):
        m.box('轴架',(x,8,8),(3,3,3),'安山岩',1)
    m.box('轴架',(10,8,8),(5,9,3),wood,1)
    m.box('轴架',(9,17,8),(7,1,3),wood)
    m.box('轴架',(10,18,8),(5,1,3),wood)
    for y in (12,16):
        m.box('轴架',(9,y,8),(1,1,3),'铁',2)
        m.box('轴架',(15,y,8),(1,1,3),'铁',2)
        m.box('轴架',(9,y,7),(7,1,1),'铁')
    m.box('轴架',(11,14,7),(3,2,1),'黄铜')
    m.box('轴架',(11,14,11),(3,3,1),'铁')
    m.box('轴架',(12,15,12),(1,1,1),'黄铜')
    m.box('轮刃',(12,15,5),(1,1,2),'铁',2)
    blade(m,12,15,4,False)
    m.box('滑床',(0,8,2),(8,1,5),wood)
    for z in (1,7):
        m.box('滑床',(0,8,z),(8,1,1),'铁')
    m.box('滑床',(0,9,1),(1,2,7),wood,2)
    for z in (1,7):
        m.box('滑床',(0,11,z),(1,1,1),'黄铜')
    m.box('滑床',(0,11,2),(1,1,5),'铁',2)
    # 滑床进到底后与送出轨齐平。两条纵轨避开轮刃，末端由横轨承托成品。
    for z in (3,5):
        m.box('机座',(14,8,z),(4,1,1),'铁')
    for x in (18,20):
        m.box('机座',(x,8,1),(1,1,7),'铁',2)
    m.motion = {'spin':['轮刃','曲柄'],'axis':'z','pivot':[12.5,15.5,4.5],
                'slide':'滑床','dx':6}
    return m


def spool(m,small):
    cx,cz,r,y0,h = (1,2,1,4,3) if small else (3,5,3,8,6)
    # 轴芯属于设备，外圈只在另投绳后随动，空台和便携模型都不含耗材。
    m.winding = {}
    for y in range(y0,y0+h+2):
        end = y in (y0,y0+h+1)
        for a,b in product(range(-r,r+1),repeat=2):
            d = hypot(a,b)
            if d > r+(.2 if end else -.72) and (not small or d>1):
                continue
            p = (cx+a,y,cz+b)
            if d==0:
                m.put(p,'卷轴','铁',IRON[6])
            elif end:
                if not small and d==3:
                    m.put(p,'卷轴','黄铜',BRASS[8])
                else:
                    m.put(p,'卷轴',m.wood,WOODS[m.wood][2+(a+b//2+y)%10])
            elif small or d<=1.5:
                m.put(p,'卷轴',m.wood,WOODS[m.wood][3+(a*3+b+y//4)%6])
            else:
                k = (y-y0 + int(atan2(b,a)*2/pi+2))%5
                m.winding[p] = FIBRE[(1,3,4,2,3)[k]]
    arm = y0+h+2
    m.box('摇把',(cx,arm,cz),(r+1,1,1),'铁')
    m.box('摇把',(cx,arm+1,cz),(1,1,1),'黄铜')
    m.box('摇把',(cx+r,arm+1,cz),(1,1 if small else 2,1),m.wood,1)
    if not small:
        m.box('摇把',(cx+r,arm+3,cz),(1,1,1),'黄铜')


def binder(wood,held=False):
    m = Model(wood)
    if held:
        for x in (1,10):
            for z in (0,4):
                m.box('架体',(x,0,z),(1,3,1),wood,1)
            m.box('架体',(x,0,1),(1,1,3),wood,2)
        m.box('架体',(0,3,0),(12,1,5),wood)
        m.box('架体',(3,4,0),(1,1,5),'铁',2)
        for x in (5,9):
            m.box('导绳',(x,4,0),(1,1,5),'铁',2)
            for z in (0,4):
                m.box('导绳',(x,5,z),(1,1,1),'黄铜')
        m.box('压板',(11,4,0),(1,2,5),wood,2)
        spool(m,True)
        return m
    for x in (2,23):
        m.box('架体',(x-1,0,0),(5,1,11),wood,2)
        for z in (1,8):
            m.box('架体',(x,1,z),(3,5,2),wood,1)
            m.box('架体',(x,4,z-1),(3,1,1),'铁')
            m.box('架体',(x+1,4,z-2),(1,1,1),'黄铜')
            for i in range(3):
                u = x+3+i if x<10 else x-1-i
                m.box('架体',(u,3+i,z),(1,2 if i<2 else 1,2),wood)
        m.box('架体',(x,1,3),(3,1,5),wood,2)
    m.box('架体',(5,1,4),(18,1,2),wood)
    for z in (0,9):
        m.box('架体',(0,6,z),(29,1,2),wood)
    for x in (0,4,8,12,16,20,24,28):
        m.box('架体',(x,6,2),(1,1,7),wood,2)
    for x in range(29):
        if x in (12,20):
            m.box('导绳',(x,7,0),(1,1,11),'铁',2)
            for z in (0,10):
                end = z+(-1 if z==0 else 1)
                m.box('导绳',(x,8,end),(1,2,1),'铁',1)
                m.box('导绳',(x,10,end),(1,1,1),'黄铜')
                m.box('导绳',(x,6,end),(1,2,1),'黄铜',1)
        else:
            m.box('架体',(x,7,0),(1,1,11),wood,2)
    for x in (1,5,25,27):
        m.box('架体',(x,6,-1),(1,2,1),'铁',1)
    for x,group in ((8,'架体'),(27,'压板')):
        m.box(group,(x,8,1),(1,3,9),wood,2)
        for z in (1,9):
            m.box(group,(x,11,z),(1,1,1),'黄铜')
        m.box(group,(x,11,2),(1,1,7),'铁',2)
    m.box('压板',(28,9,4),(1,1,3),'铁',2)
    m.box('压板',(29,9,5),(1,1,1),'黄铜')
    spool(m,False)
    m.motion = {'spin':['卷轴','摇把'],'axis':'y','pivot':[3.5,8,5.5],
                'slide':'压板','dx':-13, 'bed':[9,8,0,11], 'jaw':27}
    return m
