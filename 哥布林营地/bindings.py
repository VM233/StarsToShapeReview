"""棘帽的生木搭法。局部 10 cm 整格，Z 向上，负 Y 是迎路面。"""
from math import ceil,floor
from craft import *


class Kit:
    def __init__(self,c):
        self.c=c

    def put(self,x,y,z,color,part='frame',replace=True):
        # 绷面、草帘和绑带贴在已有承重构件外面。接合处的格子归木架，拆去外皮仍有完整支点。
        if part not in ('frame','screen') and self.at(x,y,z) and self.at(x,y,z)[0]=='frame':
            return
        self.c.add(x-13,y+12,z,color,part,replace=replace)

    def at(self,x,y,z):
        return self.c.units.get((x-13,y+12,z))

    def bar(self,p,q,color,part='frame',replace=True):
        for pos in segment(p,q):
            self.put(*pos,color,part,replace)

    def box(self,p,q,color,part='frame',replace=True):
        for u,v,w in product(*(along(a,b) for a,b in zip(p,q))):
            self.put(u,v,w,color,part,replace)

    def cord(self,p,q,sag=0,part='frame',ink=None):
        a,b=(p[0]-13,p[1]+12,p[2]),(q[0]-13,q[1]+12,q[2])
        self.c.rope(a,b,sag,part,ink or CORD[3])

    def stem(self,*points,part='frame',tip=0,wood=None):
        """每个关节指定格心与直径。沿轴留整段树皮与削痕，尖端露出木芯。"""
        grain=wood or (TREE[0],SPRUCE[4],TREE[3],BARK,TREE[4])
        for j,(p,q) in enumerate(zip(points,points[1:])):
            a,b=p[:3],q[:3]
            k=max(range(3),key=lambda i:abs(a[i]-b[i]))
            u,v=(k+1)%3,(k+2)%3
            n=max(1,abs(a[k]-b[k]))
            end=j==len(points)-2
            for center in segment(a,b):
                t=abs(center[k]-a[k])
                d=lerp(p[3],q[3],t/n)
                low=-((d-1)//2)
                for i,h in product(range(d),repeat=2):
                    if d>=4 and i in (0,d-1) and h in (0,d-1):
                        continue
                    pos=list(center)
                    pos[u]+=low+i
                    pos[v]+=low+h
                    if pos[2]<0:
                        continue
                    stripe=(i*5+3*h+a[u]*3+b[v])%7
                    shade=(2,1,4,1,3,2,2)[stripe]
                    if stripe in (2,3) and (t+stripe)%13<4:
                        shade-=1
                    c=grain[shade]
                    if end and n-t<tip:
                        c=(CUT,SKIN[5],TWINE)[min(2,tip-1-n+t)]
                        if i==0 and d>1 and n-t>=2:
                            c=SKIN[0]
                    elif end and center==b and not tip:
                        c=CUT if i or h else SKIN[0]
                    self.put(*pos,c,part)

    def wrap(self,x,y,z,d=3,h=2,part='frame',blue=False):
        """绑带贴着竖桩，朝前的绳头压住下圈。"""
        a=-((d-1)//2)
        b=a+d-1
        for k in range(h):
            for u,v in product((a,b),repeat=2):
                self.put(x+u,y+v,z+k,INK if blue else CORD[1],part,False)
            for i in range(a,b+1):
                for dx,dy in [(i,a-1),(i,b+1),(a-1,i),(b+1,i)]:
                    if blue:
                        c=INK if k==0 or i==b else DENIM
                    else:
                        c=CORD[2+int(k%2==1)] if i!=a else CORD[1]
                    self.put(x+dx,y+dy,z+k,c,part)
        self.put(x+b,y+a-1,z-1,INK if blue else CORD[2],part)

    def tie_end(self,x,y,z,side=1,n=5,part='frame'):
        """旧围巾撕成的结带，末端不齐。"""
        for i in range(3):
            for j in range(n-(0,2,1)[i]):
                a=x+side*(i+int(j>n//2))
                if j==n//2+1:
                    self.put(x+side*i,y,z-j,INK,part)
                self.put(a,y,z-j,INK if i==0 or j==n-2 else DENIM,part)

    def nest(self,x,y,rx,ry):
        """抱成低窝的卧草。中央被压扁，边沿留下断茎。"""
        for u,v in product(range(-rx,rx+1),range(-ry,ry+1)):
            g=sin(.7*u+.4*v)*.07+cos(v*.9-u*.3)*.06
            r=(u/rx)**2+(v/ry)**2+g
            if r>1:
                continue
            level=int(r>.51)+int(r>.72 and v>0)
            shade=3+round(1.2*sin(u*1.9+v*.44)+.6*cos(v))
            if r>.5:
                shade+=2
            for z in range(level+1):
                self.put(x+u,y+v,z,STRAW[shade if z==level else 2],'rack',False)
        for a,b in [(-rx-1,-2),(rx-2,-4),(-5,-ry),(0,-ry-1),(-rx,1)]:
            self.bar((x+a,y+b,0),(x+a+2,y+b+1,0),STRAW[5],'rack',False)


def interp(seq,i):
    """两组不等高的轮廓点之间取整格。"""
    if i<=seq[0][0]:
        return seq[0][1]
    for (x,a),(y,b) in zip(seq,seq[1:]):
        if i<=y:
            return lerp(a,b,(i-x)/(y-x))
    return seq[-1][1]


def polygon(loop):
    """整数格截面，包含边界线，供上下两道轮廓间封口。"""
    edges=list(zip(loop,loop[1:]+loop[:1]))
    cells=set()
    for a,b in edges:
        cells.update(segment(a,b))
    for y in range(min(v for x,v in loop),max(v for x,v in loop)+1):
        xs=sorted(a+(b-a)*(y-u)/(v-u) for (a,u),(b,v) in edges if min(u,v)<=y<max(u,v))
        for lo,hi in zip(xs[::2],xs[1::2]):
            cells.update((x,y) for x in range(ceil(lo),floor(hi)+1))
    return cells


def canopy(k,heights,ink,depth):
    """同一张屋面按纵横相邻高度封口。坡陡时竖向补齐，薄皮仍保留薄边。"""
    for (x,y),top in heights.items():
        bottom=top-depth(x,y)+1
        for dx,dy in ((0,1),(1,0),(0,-1),(-1,0)):
            bottom=min(bottom,heights.get((x+dx,y+dy),top))
        for z in range(bottom,top+1):
            k.put(x,y,z,ink(x,y,top-z),'cloth')


def plank(k,left,right,foot,peak,y,lean,shade,part):
    """从劈木的侧面接到断口，沿长边保留一两段浅木筋。"""
    for x in along(left,right):
        i=x-left
        head=peak-(0,1,0,2,1)[(x+peak)%5]
        if x==left or x==right:
            head-=1
        for z in along(foot,head):
            depth=y+round(lean*(z-foot)/(peak-foot))
            t=shade
            if x==left:t=0
            elif z>=head-1:t=8
            elif i==1 and (z+left)%11<6:t=min(8,t+2)
            elif x==right and z<head-3:t=max(0,t-2)
            color=SKIN[3] if z==head else SPRUCE[t]
            k.put(x,depth,z,color,part)
            k.put(x,depth+1,z,TREE[2],part)
