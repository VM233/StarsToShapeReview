"""Machine proposals. Local X right, Y up, Z away. Cell coordinates are lower corners."""
from math import atan2, cos, hypot, pi, sin
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
PALETTES = HERE.parents[1]/'Palettes'
WOOD = {'spruce':'云杉木', 'birch':'白桦木'}
# Slot numbers in DrivePart are only used when reading the current source, never as new save IDs.
NAMES = ['drive_shaft', 'pinion', 'spur_gear', 'angle_drive', 'belt_drive', 'rope_drive',
         'flywheel', 'shaft_brake', 'hand_crank', 'water_wheel', 'wide_water_wheel', 'piston_pump']
PARTS = [*NAMES[:4], 'rope_pulley', *NAMES[6:]]
WHEELS = {'water_wheel':8, 'wide_water_wheel':14}
STOCK = {'铁':2, '黄铜':8, '铜':1}
IRON, BRASS, COPPER, STONE, RED = '铁','黄铜','铜','矿石石头','通用红'


def colors(stem):
    with Image.open(PALETTES/(stem+'.png')) as im:
        return [(r,g,b,STOCK.get(stem,0)) for r,g,b,a in im.convert('RGBA').get_flattened_data() if a]


PAINT = {m:colors(m) for m in [*WOOD.values(), *STOCK, STONE, RED, '通用黄', '木头']}
with Image.open(PALETTES/'Textures/木板.png') as tile:
    assert tile.size == (64,20)
    grain = list(tile.convert('RGB').get_flattened_data())
    shades = dict(zip(sorted(set(grain)), (1,2,3,4,6,7,9,10,11), strict=True))
    GRAIN = [shades[p] for p in grain]


class Model:
    def __init__(self, wood, sources):
        self.wood, self.sources = WOOD[wood],sources
        self.groups = {}
        self.anchor = (0,0,0)
        self.joints = {}
        self.ports = {}
        self.hydraulic = None

    def layer(self, key, axis='fixed', origin=(0,0,0)):
        self.cells = self.groups.setdefault(key, {})
        self.joints[key] = dict(motion=axis,origin=origin)

    def put(self, x,y,z, ink='wood', tone=0, along=0):
        p=x,y,z
        if ink=='wood':
            u,v,w=p[along],p[(along+1)%3],p[(along+2)%3]
            index=GRAIN[((v+7*w+5)%20)*64+(u+9*w+14)%64]
            color=PAINT[self.wood][min(11,max(0,index+tone))]
        else:
            color=PAINT[ink][tone]
        self.cells[p]=color

    def box(self,x,y,z,w,h,d,*paint):
        for i in range(x,x+w):
            for j in range(y,y+h):
                for k in range(z,z+d):
                    self.put(i,j,k,*paint)

    def imported(self, kind, offset=(0,0,0), select=None):
        # Preserve the occupied cells and materials of selected working parts.
        for p,color in self.sources[kind].items():
            if select is None or select(*p):
                self.cells[tuple(a+b for a,b in zip(p,offset))]=color

    def axle(self, depth=4):
        self.ports={'-Z':(0,0,-depth),'+Z':(0,0,depth)}

    def hub(self,z):
        self.box(-2,-2,z,4,4,1,BRASS,7)
        self.box(-1,-1,z,2,2,1,IRON,5)


def sector(x, y, n):
    a = round(atan2(y,x)*n/(2*pi))
    b = a*2*pi/n
    return a%n,x*cos(b)+y*sin(b),y*cos(b)-x*sin(b)


def waterwheel(m, width):
    # The paddle face runs the entire width. Two frames meet the paddle roots.
    half=width//2
    m.axle(half+2)
    m.hydraulic=dict(blades=12,radiusCells=16,bladeWidthCells=width,faceHeightCells=4)
    for x in range(-18,18):
        for y in range(-18,18):
            u,v=x+.5,y+.5
            r=hypot(u,v)
            k,s,t=sector(u,v,12)
            _,a,b=sector(u,v,8)
            # Tapered inner spoke, broad double rim and iron shoe at each mortise.
            spoke=abs(b)<(1.52 if a<5 else 1.03) and a<13
            rim=11.8<=r<14.5
            blade=14<=s<18 and (-1.04<=t<1.04 or s>=16.8 and 1.04<=t<1.72)
            if blade:
                m.layer('叶板','roll')
                for z in range(-half,half):
                    m.put(x,y,z,'wood', (2 if s>16 else -1)+(k%3)-1,2)
            for front in (True,False):
                m.layer('前轮圈' if front else '后轮圈','roll')
                z=-half-1 if front else half
                inside=z+(1 if front else -1)
                if rim or spoke or r<3.8 or (13.5<s<15.7 and abs(t)<1.05):
                    axis=0 if abs(u)>abs(v) else 1
                    m.put(x,y,z,'wood', (2 if 13.3<r<14.6 else -2 if rim else 1),1-axis if rim else axis)
                    if not blade and (r<13.25 or s<14):
                        m.put(x,y,inside,'wood',-2,axis)
                    if (12.25<s<14.7 and abs(t)<1.12) or (r>11.3 and r<13.36 and abs(b)<1.1):
                        m.put(x,y,z,IRON,3 if t<0 else 6)
                    if (13<s<=14.4 and abs(t)<.69) or (11.55<r<=12.55 and abs(b)<.68):
                        m.put(x,y,z,BRASS,9)
                    if 2.65<r<3.75:
                        m.put(x,y,z,IRON,5)
                    if 1.1<r<2.65:
                        m.put(x,y,z,BRASS,7)
    m.layer('轮轴','roll')
    m.box(-2,-2,-half+1,4,4,width-2,'wood',-1,2)
    m.box(-1,-1,-half-2,2,2,2*half+4,IRON,6)
    # The square shaft passes through the frame centres.
    for layer in ('前轮圈','后轮圈'):
        for p in m.groups['轮轴']:
            m.groups[layer].pop(p,None)
    for z in (-half-2,half+1):
        m.hub(z)
        m.put(0,0,z,IRON,11)


def pulley(m):
    # One grooved sheave. Keep the stock journals, create a rope lane and two cheeks.
    m.layer('绳轮','roll')
    m.axle()
    m.imported('drive_shaft',select=lambda x,y,z:-1<=x<1 and -1<=y<1)
    for x in range(-4,4):
        for y in range(-4,4):
            r=hypot(x+.5,y+.5)
            if r<1.4:
                continue
            if r<2.7:
                m.box(x,y,-1,1,1,2,'wood',-3,2)
            if r<4.05:
                for z in (-2,1):
                    if r<2:
                        m.put(x,y,z,BRASS,8)
                    else:
                        m.put(x,y,z,'wood',2 if r>3 else -1, int(abs(x+.5)<abs(y+.5)))
    for z in (-3,2):
        m.hub(z)
        for x,y in ((-2,1),(1,-2)):
            m.put(x,y,z,IRON,4)
    m.ports['groove']=(0,0,0)


def elbow(m):
    m.layer('箱体')
    m.imported('angle_drive_body',select=lambda x,y,z: -2<=z<2)
    for x in (-2,1):
        for z in (-2,1):
            for y in (-2,1):
                m.put(x,y,z,IRON,6)
    for a in range(-2,2):
        for b in range(-2,2):
            if max(abs(a+.5),abs(b+.5))>1:
                material=IRON if min(abs(a+.5),abs(b+.5))>1 else 'wood'
                m.put(a,b,-2,material,4)
                m.put(1,b,a,material,4)
    m.layer('输入轴','roll')
    m.imported('angle_drive')
    m.layer('输出轴','turn')
    for (x,y,z),ink in m.sources['angle_drive'].items():
        m.cells[-1-z,y,x]=ink
    m.ports={'-Z':(0,0,-4),'+X':(4,0,0)}


def brake(m):
    m.layer('制动鼓','roll')
    m.imported('shaft_brake')
    m.axle()
    m.layer('夹钳')
    # The caliper bolts to the stationary rear case, leaving the axle free.
    m.box(-2,3,1,4,1,2,IRON,5)
    m.box(-2,3,2,4,1,1,'wood',1)
    m.box(-3,-2,2,1,5,1,IRON,4)
    m.box(-3,-3,2,6,1,1,'wood',-2)
    m.box(-3,2,2,6,1,1,'wood',1)
    m.box(2,0,2,1,5,1,IRON,3)
    m.box(2,-2,2,1,3,1,BRASS,5)
    m.box(2,4,1,1,1,2,BRASS,8)
    m.layer('闸柄','clamp')
    m.box(-2,3,-1,4,2,2,STONE,1)
    m.box(-3,5,-1,6,1,2,RED,4)
    m.box(-3,6,-1,2,1,2,RED,7)
    m.box(2,5,-1,1,1,2,BRASS,8)


def pump(m):
    # Crank and horizontal slotted yoke in separate depth planes.
    m.layer('曲轴','roll')
    m.imported('drive_shaft',select=lambda x,y,z:-1<=x<1 and -1<=y<1 and -1<=z<4)
    m.box(-2,-1,-2,5,2,1,IRON,4)
    m.box(-1,-1,-2,2,2,1,BRASS,6)
    m.layer('滑块','orbit',(2,0,0))
    m.box(1,-1,-4,2,2,2,BRASS,9)
    m.layer('活塞','lift')
    for y in (-2,1):
        m.box(-5,y,-4,10,1,1,IRON,7)
    for x in (-5,4):
        m.box(x,-1,-4,1,2,1,BRASS,6)
    m.box(-1,-8,-4,2,6,1,IRON,9)
    m.layer('泵体')
    # Hollow sleeve, fixed to the duct. No rail running beneath the unit.
    for x in range(-2,2):
        for z in range(-5,-2):
            if z==-4 and x in (-1,0):
                continue
            m.box(x,-10,z,1,5,1,'wood',1,1)
            for y in (-10,-6):
                m.put(x,y,z,COPPER,3)
    m.box(-2,-11,-5,4,1,3,COPPER,1)
    m.box(-6,-10,-4,4,2,2,COPPER,2)
    m.box(-6,-10,-4,1,2,2,BRASS,6)
    m.box(2,-9,-4,2,2,2,COPPER,3)
    m.box(3,-9,-2,2,2,3,COPPER,2)
    m.box(3,-7,-1,2,11,2,COPPER,3)
    m.box(3,3,-1,3,2,2,COPPER,1)
    m.box(5,3,-1,1,2,2,BRASS,7)
    m.box(3,-5,-1,2,1,2,BRASS,5)
    m.box(3,1,-1,2,1,2,BRASS,5)
    m.box(2,-1,0,2,2,1,IRON,5)
    m.ports={'+Z':(0,0,4), 'in':(-6,-9,-3), 'out':(6,4,0)}


def installation(m, kind):
    if kind in WHEELS:
        waterwheel(m,WHEELS[kind])
    elif kind=='rope_pulley':
        pulley(m)
    elif kind=='angle_drive':
        elbow(m)
    elif kind=='shaft_brake':
        brake(m)
    elif kind=='piston_pump':
        pump(m)
    else:
        m.layer('转子','roll')
        m.imported(kind)
        m.axle()
        if kind=='drive_shaft':
            # Replace the all-metal core by a timber tenon between iron end ferrules.
            m.box(-1,-1,-1,2,2,2,'wood',1,2)
            m.box(-1,-1,2,2,2,1,'wood',1,2)
            for x in (-2,1):
                m.box(x,-1,-1,1,2,2,'wood',-1,2)
                m.box(-1,x,-1,2,1,2,'wood',2,2)
        if kind in ('pinion','spur_gear'):
            m.ports['pitch']=(4 if kind=='pinion' else 6,0,0)
            if kind=='spur_gear':
                # Original corner teeth only touch an edge. Tie each root to the
                # front cheek without filling the working slot in the pitch band.
                for x in (-5,4):
                    for y in (-5,4):
                        m.box(min(x,3),min(y,3),-2,2,2,1,'wood',-1)
                        m.put(x,y,-2,IRON,4)
            for (x,y,z),color in m.sources[kind].items():
                if color[3]==0:
                    m.put(x,y,z,'wood',2 if x*x+y*y>12 else -1,int(abs(y+.5)>abs(x+.5)))
        if kind=='hand_crank':
            m.ports.pop('-Z')
            for (x,y,z) in list(m.cells):
                if z<-2 and x<2:
                    del m.cells[x,y,z]
            m.box(2,-1,-5,2,2,1,'wood',1,2)
            m.box(2,-1,-6,2,2,1,BRASS,7)
        if kind=='flywheel':
            for (x,y,z),color in m.sources[kind].items():
                if color[3]==2 and z in (-1,0) and hypot(x+.5,y+.5)>2.6:
                    m.put(x,y,z,STONE,4+((x+y)%4))


def carry(m, kind):
    # Each tool is sculpted on the 50 mm lattice, around a positive grip cell.
    m.layer('物品')
    if kind=='drive_shaft':
        m.box(-1,-1,-5,2,2,10,'wood',1,2)
        for z in (-4,3):
            m.box(-2,-1,z,4,2,1,IRON,4)
            m.box(-1,-2,z,2,4,1,IRON,6)
            m.box(-1,-1,z,2,2,1,BRASS,8)
        m.box(-1,-1,-5,2,2,1,BRASS,6)
        m.box(-1,-1,4,2,2,1,BRASS,6)
        m.box(-1,-1,-6,2,2,1,IRON,9)
        m.box(-1,-1,5,2,2,1,IRON,9)
    elif kind in ('pinion','spur_gear'):
        # Open keyway, no long spindle. Four mortises stay legible on the large gear.
        small=kind=='pinion'
        radius=3 if small else 5
        m.box(-radius+1,-radius+1,-1,radius*2-2,radius*2-2,2,'wood',0)
        for i in (-1,1):
            for j in (-1,1):
                if not small:
                    del m.cells[(2 if i>0 else -3,2 if j>0 else -3,0)]
                    del m.cells[(2 if i>0 else -3,2 if j>0 else -3,-1)]
                    m.box(3 if i>0 else -5,3 if j>0 else -5,-1,2,2,2,'wood',3)
                x=radius-1 if i>0 else -radius-1
                y=(1 if j>0 else -2)
                m.box(x,y,-1,2,1,2,'wood',3)
                m.box(y,x,-1,1,2,2,'wood',3,1)
        m.hub(-2)
        for z in range(-2,1):
            for x in (-1,0):
                for y in (-1,0):
                    del m.cells[x,y,z]
        m.anchor=(-2,-1,0)
    elif kind=='angle_drive':
        # Transport with both journals retracted. Open keyways face the two axes.
        m.box(-3,-3,-3,6,6,6,'wood',1)
        for x in (-3,2):
            m.box(x,2,-3,1,1,6,IRON,4)
            for z in (-3,2):
                m.box(x,-3,z,1,5,1,IRON,4)
                m.put(x,2,z,BRASS,8)
        for u in range(-2,2):
            for v in range(-2,2):
                if max(abs(u+.5),abs(v+.5))>1:
                    m.put(u,v,-4,BRASS,6)
                    m.put(3,v,u,BRASS,6)
                else:
                    for d in (1,2):
                        del m.cells[u,v,-1-d]
                        del m.cells[d,v,u]
                    m.put(u,v,-1,IRON,0)
                    m.put(0,v,u,IRON,0)
    elif kind=='rope_pulley':
        for z in (-2,1):
            for x in range(-4,4):
                for y in range(-4,4):
                    if hypot(x+.5,y+.5)<3.75:
                        m.put(x,y,z,'wood',1,0)
        m.box(-2,-2,-1,4,4,2,'wood',-3,2)
        for z in (-3,2):
            m.hub(z)
        for z in range(-3,3):
            for x in (-1,0):
                for y in (-1,0):
                    del m.cells[x,y,z]
        m.anchor=(1,0,0)
    elif kind=='flywheel':
        for x in range(-5,5):
            for y in range(-5,5):
                r=hypot(x+.5,y+.5)
                if 3.2<r<5.1:
                    m.box(x,y,-2,1,1,4,STONE,6)
                    for z in (-2,1):
                        m.put(x,y,z,IRON,4+(x+2*y)%5)
                elif r<=3.2 and min(abs(x+.5),abs(y+.5))<1:
                    m.box(x,y,-1,1,1,2,'wood',1)
        m.hub(-2)
        m.hub(1)
    elif kind=='shaft_brake':
        m.box(-3,-2,-1,6,2,2,'wood',1)
        m.box(-3,1,-1,6,2,2,RED,6)
        m.box(-3,-1,-1,1,2,2,IRON,5)
        m.box(-3,0,-2,2,2,1,BRASS,8)
        m.box(-1,-1,-1,2,2,2,IRON,6)
        m.box(2,2,-1,3,1,2,RED,4)
    elif kind=='hand_crank':
        m.box(-1,-1,-1,2,2,4,IRON,6)
        m.box(0,-1,-1,5,2,2,IRON,5)
        m.box(3,-1,-5,2,2,4,'wood',2,2)
        m.box(3,-1,-6,2,2,1,BRASS,7)
        m.box(-1,-1,-2,2,2,1,BRASS,7)
        m.anchor=(3,0,-3)
    elif kind in WHEELS:
        # Transport kit: stacked loose paddles, two straps, detached hub, disassembled rim.
        wide=kind=='wide_water_wheel'
        half=8 if wide else 6
        for j in range(2):
            m.box(-half,-2+2*j,0,half*2,2,3,'wood',2 if j else -2)
        for x in (-half+1,half-2):
            m.box(x,-2,0,1,4,3,IRON,4)
            m.put(x,0,0,BRASS,8)
        for x in range(-6,6):
            for y in range(-6,6):
                r=hypot(x+.5,y+.5)
                if 4.25<r<5.9 or r<5 and min(abs(x+.5),abs(y+.5))<1:
                    m.box(x,y,-2,1,1,2,'wood',2 if r>4 else -1,int(abs(x+.5)<abs(y+.5)))
                    if 4.25<r<5 and min(abs(x+.5),abs(y+.5))<1:
                        m.put(x,y,-2,IRON,5)
        m.hub(-3)
        m.box(-1,-1,-4,2,2,1,IRON,9)
        m.anchor=(0,0,0)
    elif kind=='piston_pump':
        m.box(-2,-4,-2,4,6,4,'wood',1,1)
        for y in (-4,0):
            m.box(-2,y,-2,4,1,4,COPPER,3)
        m.box(-1,2,-1,2,2,2,IRON,6)
        m.box(-2,4,-1,4,1,2,BRASS,7)
        m.box(2,0,0,2,2,2,COPPER,2)
        m.box(3,1,0,1,2,2,BRASS,6)
        m.box(-4,-4,-1,2,2,2,COPPER,3)
    else:
        raise ValueError(kind)
    assert m.anchor in m.cells
