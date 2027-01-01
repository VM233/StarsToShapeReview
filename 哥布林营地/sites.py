"""四处棘帽歇脚点。弯木、兽皮、劈板和扎草全部按本来的整格搭成。"""
from bindings import *


def mend_skin(k,top):
    # 补片是顺坡覆在原皮上的第二层。两处裂口大小不同，格面颜色来自旧皮和残留的浅毛。
    pieces=[
        ([(-28,7),(-26,1),(-20,-2),(-16,-3),(-15,1),(-13,2),(-13,9),
          (-16,11),(-17,14),(-24,16),(-24,13),(-27,11)],-1),
        ([(16,-6),(21,-4),(22,0),(25,2),(24,7),(21,8),(19,12),
          (15,10),(14,8),(15,4),(13,1),(14,-4)],1)]
    for outline,side in pieces:
        piece=polygon(outline)
        for x,y in sorted(piece):
            edge=any((x+u,y+v) not in piece for u,v in ((1,0),(-1,0),(0,1),(0,-1)))
            z=top[x,y]
            if edge:
                col=SKIN[0]
            elif side==-1:
                tuft=y+round(.6*(x+22))<4+int(x%4==0)
                col=WOOL[1] if tuft else SKIN[4 if x<-17 else 3]
            else:
                col=SKIN[6] if y>3 else PELT[3]
            # 顺着相邻格收边，避免陡坡上的缝线断开。
            low=min(top.get((x+u,y+v),z) for u,v in ((1,0),(-1,0),(0,1),(0,-1)))
            k.box((x,y,low+1),(x,y,z+1),col,'cloth')
        # 两边各缝三针，绳眼压在补片下面。
        for y in (1,5,9):
            edge=max(x*side for x,b in piece if b==y)
            for u in range(-1,2):
                x=side*(edge+u)
                z=top[x,y]+int((x,y) in piece)
                k.put(x,y,z,WOOL[1] if u else CORD[1],'cloth')


def skin_roof(k):
    # 尖耳只出现在屋脊的高头。皮从三个受力点向桩脚下垂，门沿中间比端头松。
    front=[(-31,-2),(-23,-6),(-13,-13),(-7,-10),(4,-9),(14,-14),(20,-10),(28,-4)]
    back=[(-31,14),(-25,22),(-12,26),(-4,29),(14,26),(25,20),(28,16)]
    lip=[(-31,4),(-26,12),(-22,20),(-18,26),(-13,38),(-9,33),(-3,29),(5,27),
         (11,28),(14,30),(18,20),(24,9),(28,4)]
    shoulder=[(-31,3),(-21,13),(-14,21),(-6,29),(4,25),(13,20),(21,12),(28,4)]
    top={}
    for x in range(-31,29):
        a=interp(front,x)
        b=interp(back,x)
        for y in along(a,b):
            crest=interp(lip,x)
            h=interp(shoulder,x)
            mid=15-round(abs(x+6)*.15)
            if y<=mid:
                t=(y-a)/(mid-a)
                z=lerp(crest,h,t)-round((1.3+1.7*cos(.25*x))*4*t*(1-t))
            else:
                t=(y-mid)/(b-mid)
                z=lerp(h,3+(x//4)%2,t)-round(1.9*sin(3.14*t))
            # 皮子搭接处有一格高差。补过的那片从桩眼斜向后侧。
            top[x,y]=z+int(2*x-y>12 and 3*x+y<59)
    def color(x,y,d):
        a=2*x-y
        b=3*x+y
        if x<-13+(y+13)*.24:
            return SKIN[1] if y<2 else BARK if y<13 else PELT[1]
        if b>=59:
            c=SKIN[0] if y>10 else SKIN[1]
        elif a>12:
            c=SKIN[5] if y>4 else SKIN[4]
            if b>55 or a<15:c=SKIN[2]
        elif y>17:
            c=PELT[2] if x<1 else SKIN[1]
        else:
            c=SKIN[2] if y<7 else SKIN[3]
        if d>=2:c=SKIN[0]
        return c
    canopy(k,top,color,lambda x,y:2)
    mend_skin(k,top)
    # 裹边的牛皮沿着张力走，接缝只钉几针，布边用松垂和缺口交代重量。
    for x in range(-31,29):
        a,b=interp(front,x),interp(back,x)
        height=top[x,a]
        hang=interp([(-31,1),(-21,4),(-14,1),(-9,5),(-6,2),(0,4),(7,2),(11,4),(14,1),(18,7),(22,4),(28,1)],x)
        if x in (-16,-7,2,3,10,19):hang-=1
        for h in range(max(2,hang+1)):
            z=height-h
            col=SKIN[0] if h else BARK
            if h==hang:col=SKIN[3] if x<0 else PELT[1]
            k.put(x,a,z,col,'cloth')
            k.put(x,a+1,z,SKIN[0],'cloth')
        k.box((x,b,0),(x,b,top[x,b]),TREE[3],'cloth')
    for x in range(1,13):
        y=2*x-12
        if (x,y) not in top:continue
        for u in range(2):
            if (x,y+u) in top:
                z=top[x,y+u]
                k.put(x,y+u,z,SKIN[0],'cloth')
        if x in (3,6,9,11):
            for q in (x-1,x,x+1):
                k.put(q,y,top[q,y],CORD[3],'cloth')
    for x in (-31,28):
        for y in along(interp(front,x),interp(back,x)):
            z=top[x,y]
            k.box((x,y,max(0,z-4)),(x,y,z),BARK,'cloth')
    # 风帘整张横跨高杆，右下角回收到绳套里，留出侧身进出的缺口。
    # 两片皮以斜口搭接，磨白的下角和外露线脚只在接合处出现。
    for x in range(-27,9):
        edge=interp([(-27,5),(-21,2),(-19,4),(-16,1),(-14,3),(-11,2),
                     (-10,12),(-9,18),(-5,23),(1,25),(8,27)],x)
        a=interp(front,x)
        h=top[x,a]
        for z in range(edge,h+1):
            t=(h-z)/max(1,h-edge)
            tied=interp([(-27,-7),(-15,-15),(-8,-14),(0,-11),(8,-10)],x)
            y=lerp(a,tied,min(1,t*1.9))
            change=round((x+19)*.64+13)
            u=x+round(.26*z)
            col=SKIN[4] if z>change else PELT[4]
            if z<=change:
                if u<-15:col=SKIN[1]
                elif u<-13:col=SKIN[2]
                else:col=SKIN[6 if z>edge+2 else 5]
            if z==change:col=SKIN[0]
            if z in (change-1,change,change+1) and x%4==0:col=WOOL[1]
            if x<-21 or z>h-2:col=SKIN[1]
            if z==edge and x>-10:col=SKIN[0]
            k.box((x,y,z),(x,y+1,z),col,'curtain')
    # 折回右半幅向外露出一片浅色内皮，靠柱留一排不齐的尖端。
    for x in range(3,20):
        a=interp(front,x)
        z0=top[x,a]
        tail=interp([(3,1),(7,4),(9,2),(12,7),(14,3),(17,6),(19,1)],x)
        for dz in range(tail+1):
            col=(SKIN[4] if dz<2 else SKIN[6]) if x<11 else PELT[3]
            k.box((x,a-1,z0-dz),(x,a,z0-dz),col,'cloth')


def meal_floor(k):
    # 坐席只铺后半边，侧沿卷回去。门口的泥地一直留到落脚处。
    corners=[(-16,6),(-9,1),(1,1),(7,4),(13,9),(11,16),(-1,19),(-11,17),(-15,12)]
    for x,y in polygon(corners):
        if y<2:continue
        t=3+(x+2*y)%3
        if (x-y)%7 in (2,3):t-=1
        k.put(x,y,0,STRAW[t],'rack')
    for x in range(-12,6):
        y=13-x//6
        for j in range(6):
            for z in range(5):
                r=(j-2.5)**2+(z-2)**2
                if r>7.7:continue
                col=PELT[3] if j<3 else SKIN[2]
                if x in (-8,2):col=CORD[1] if j==0 else CORD[3]
                if x in (-12,5):col=PELT[1 if r<2 or r>=6 else 4]
                k.put(x,y+j,z,col,'roll')


def first(s,guards):
    c=Camp(s,1,'尖耳皮棚','高杆挑起一角，旧皮斜牵到地桩',0,0,(37,20))
    k=Kit(c)
    skin_roof(k)
    # 三根受力木。高杆斜向路口，短柱在另一角托起檐边。
    k.stem((-18,-10,0,5),(-16,-11,13,4),(-16,-11,23,4),(-13,-13,37,3),(-10,-14,43,2),(-6,-14,46,1),tip=1)
    k.stem((-15,-10,24,3),(-18,-11,27,2),(-20,-10,28,2))
    k.stem((19,-9,0,4),(17,-11,12,3),(17,-13,17,3),(14,-14,29,3),(14,-15,32,2),tip=1)
    k.stem((-6,18,0,4),(-5,16,16,4),(-6,15,28,3),(-5,15,31,1))
    k.stem((-13,-13,36,2),(-10,0,28,2),(-6,15,27,2))
    k.stem((14,-14,28,2),(5,0,22,2),(-6,15,27,2))
    # 一长一短两条外拉绳都系在实际木桩上。
    for start,foot in [((-13,-13,37),(-33,-4)),((14,-14,29),(27,-7)),((-5,15,28),(3,28))]:
        x,y=foot
        k.stem((x,y,0,3),(x+1,y,6,2),(x+2,y,8,1),tip=1)
        k.cord(start,(x+1,y,5),2,ink=CORD[2])
        k.wrap(x+1,y,5,2,1)
    k.wrap(-13,-13,36,3,3)
    k.wrap(14,-14,28,3,2)
    k.cord((-23,-11,14),(-16,-16,16),1)
    k.cord((-16,-16,16),(-10,-15,20),0)
    k.wrap(-16,-14,16,4,2,blue=True)
    k.tie_end(-16,-17,17,1,7)
    meal_floor(k)
    c.nature('hollow_windfall',6,33,-4)
    c.entourage([(1,-31,-14,0,0),(2,23,11,0,0)],guards)
    c.terrain([('cover0',1,-47,17,2),('loose_stone_form_0',0,10,-5,0)])
    c.focus=[
        ('挑杆',[-27,1,27],-13,11,55,'皮面绕过挑杆，长绳拉住棚角，旧布把挡风帘扎在杆腰。'),
        ('缝皮',[-2,13,20],49,29,64,'两张旧皮错开搭接，沿斜缝留下几道穿绳。')]
    return c


def pennant(k):
    # 风旗在背离射界的断枝上，上沿三道吊绳，右下沿顺撕口分成两条。
    k.stem((13,10,42,3),(23,9,43,2),(29,10,42,1))
    for x in (16,22,26):
        for y in (8,9,10,11):
            k.bar((x,y,41),(x,y,44),CORD[2],'ties')
    hem=[(15,30),(17,28),(19,30),(21,25),(22,24),(23,28),(24,32),(25,31),(27,29)]
    for x in range(15,28):
        bottom=interp(hem,x)
        for z in along(bottom,42):
            u=x+round(.24*(42-z))
            y=9-round(1.35*sin((x-15)*.54+(42-z)*.2))
            cloth=INK if x in (15,16,22,23) or z in (bottom,41) else DENIM
            # 一截浅色的旧皮在深蓝布面上缝成两枚向下的木牙。
            if (33<=z<=38 and (18<=x<=19 or 23<=x<=24)) or (z==32 and x==19) or (z in (31,32) and x==23):
                cloth=WOOL[2] if z in (36,37,38) else WOOL[1]
            k.box((u,y,z),(u,y+1,z),cloth,'banner')
    # 左侧绳环下的包边压在枝面外。两格归布面，挂点与旗身按面相连。
    for z in (40,41):
        assert k.at(16,8,z)[0]=='frame'
        k.c.add(16-13,8+12,z,INK,'banner',replace=True)


def second(s,guards):
    c=Camp(s,2,'树杈哨台','劈板跨过老树杈，断枝下挂着风旗',3,0,(37,19))
    k=Kit(c)
    # 偏在一侧的主干穿过台沿。树皮被剥去一条，断面高低不同。
    k.stem((4,3,0,12),(5,3,6,11),(9,7,13,9),(13,12,22,7),
           (11,13,32,7),(13,10,41,5),(10,10,49,3),tip=2)
    k.stem((13,11,36,4),(17,9,42,4),(19,10,48,2),(22,11,50,1),tip=2)
    k.stem((11,13,29,4),(6,14,35,3),(4,13,37,2),tip=2)
    k.stem((11,11,46,3),(9,10,50,2),(9,10,52,1),tip=2)
    for dx,dy,endx,endy,d in [(-6,0,-14,-3,5),(7,-5,13,-10,6),(13,6,20,8,6),(-3,10,-8,15,4)]:
        k.stem((4,3,8,d+1),(dx,dy,2,d),(endx,endy,0,2))
    # 一根主杈和一根支杈支住前沿，后面半圆木嵌在树干里。
    k.stem((5,3,5,8),(-3,0,11,6),(-7,-5,15,4),(-13,-5,18,4))
    k.stem((2,3,9,6),(-5,6,14,5),(-13,9,17,4))
    k.stem((6,4,7,6),(8,-3,12,6),(13,-6,18,4))
    k.stem((7,-1,11,4),(3,-4,15,3),(-1,-5,17,3))
    k.stem((0,-1,8,4),(-1,-5,8,3),(-1,-6,9,2),tip=2)
    for y in (-5,8):
        k.stem((-16,y,17,3),(3,y,17,3),(15,y,17,3))
    k.stem((10,-5,17,3),(12,3,17,3),(13,11,18,4))
    k.wrap(11,-5,15,4,2)
    # 脚下九块旧板从树心向左挑出，外沿不齐，缺口让弓手最后一步站稳。
    plank_runs=[(-17,3,-5,7),(-14,3,-8,11),(-11,5,-10,13),(-6,4,-11,14),
                (-2,5,-9,11),(3,4,-10,13),(7,4,-6,10),(11,4,-7,9),(15,2,-4,7)]
    for j,(x,w,a,b) in enumerate(plank_runs):
        for i in range(w):
            start=a+int(i==0 and j%2==1)
            end=b-int(i==w-1)-int(j==5 and i<2)
            for y in range(start,end+1):
                tone=(2,6,5,7,4,6,5,3,6)[j]
                if not i:tone=0
                elif i==1 and (y+j*4)%14<6:tone=8
                elif i==w-1 and abs(y-j)<3:tone=max(1,tone-3)
                elif j in (1,6) and y<-4 and i==2:tone=2
                ink=SPRUCE[tone]
                if y in (start,end):ink=SKIN[0] if i else SPRUCE[0]
                k.put(x+i,y,19,TREE[1] if y>start else BARK,'deck')
                k.put(x+i,y,20,ink,'deck')
    # 腰高的短护板挡在背面，开口留在弓手左手一侧。
    for x,w,h,dark in [(-16,4,30,5),(-12,4,27,7),(-8,3,28,4),(-5,4,25,6),(-1,5,24,3),(4,4,26,5)]:
        plank(k,x,x+w-1,18,h,10,2,dark,'cloth')
    k.stem((-15,10,23,2),(-6,10,22,2),(10,11,23,2),part='cloth')
    for j,h in enumerate((28,32,30,26)):
        k.stem((13,-4+j*4,17,4),(14,-4+j*4,22,4),(15,-4+j*4,h,3),part='cloth',tip=1)
    k.stem((15,-6,24,2),(16,1,24,2),(15,10,26,2),part='cloth')
    k.wrap(14,-4,23,4,2,'cloth')
    pennant(k)
    # 树干正面削去一截做落脚处，脚窝留着露出的浅色木芯。
    for z in range(20):
        x=-10+round(z/9)
        y=-16+round(z*.39)
        for a in range(-3,4):
            notch=abs(a)<3 and z%4 in (0,1) and z>2
            lip=z%4==3 and abs(a)<3
            edge=abs(a)==3
            col=TREE[1] if edge else BARK if a in (0,2) else TREE[4]
            start=y-2+(1 if edge else 2 if notch else 0)
            k.box((x+a,start,z),(x+a,y+2-int(edge),z),col,'ladder')
            if lip and (a!=(-2 if z in (3,15) else 2) or z in (7,19)):
                k.box((x+a,start,z),(x+a,y-1,z),SKIN[1+int(a==1 or (a==0 and z==11))],'ladder')
            if notch:
                k.put(x+a,start,z,TREE[0],'ladder')
    c.nature('hollow_windfall',3,27,-6,1)
    c.entourage([(3,10,-3,0,0),(2,-13,15,21,0)],guards)
    c.terrain([('cover8',0,-31,9,1),('cover0',0,-5,-3,3),('loose_stone_form_0',0,-29,0,0)])
    c.focus=[
        ('脚窝',[-22,0,10],26,17,49,'一侧树皮削开，脚窝向里凿。留在外面的短边能兜住脚跟。'),
        ('断枝风旗',[3,22,35],32,10,46,'用三道短绳把旧布吊在枯枝上。两片白皮从远处也能认出来。')]
    return c


def stretched_hide(k):
    # 颈口、腋窝和四肢承担不同的拉力。扣绳处往外凸，前胸和腰线收回。
    outline=[(-6,24),(0,24),(2,21),(5,20),(9,21),(12,22),(12,20),
             (8,16),(7,14),(8,13),(7,12),(7,9),(10,6),(12,4),(10,3),
             (5,6),(3,6),(1,4),(0,2),(-2,3),(-4,6),(-7,7),(-12,4),
             (-13,6),(-9,10),(-8,13),(-10,16),(-14,20),(-13,22),
             (-8,20),(-6,20),(-5,22)]
    cells=polygon(outline)
    for x,z in sorted(cells):
        edge=any((x+dx,z+dz) not in cells for dx,dz in ((0,1),(0,-1),(-1,0),(1,0)))
        spine=x+2+round(sin(z*.4))
        # 皮板厚度在腰部稍薄，刮过的背面和留毛的正面分开。
        k.put(x,0,z,PELT[0 if edge else 3 if z<13 else 2],'cloth')
        amber=abs(spine)<interp([(3,1),(8,4),(14,5),(17,7),(21,3),(24,4)],z)
        if edge:col=WOOL[0] if z>6 else PELT[2]
        elif (x+7)**2+(z-17)**2<7 or (x-2)**2+(z-10)**2<4:
            col=WOOL[2]
        elif amber or (-8<x<-3 and 10<z<16):
            col=SKIN[0] if -2<=spine<=0 else SKIN[2+int(spine>0)]
            if z>18 and x<0:col=BARK
        else:
            col=WOOL[2] if x>0 or z<13 else WOOL[1]
        k.put(x,-1,z,col,'cloth')
    # 每个绳头压在皮边，腰部的两个格子和动作预演共用同一个实际握点。
    for x,z,b,target in [(-13,21,-18,24),(-6,24,-9,29),(0,24,3,28),
                         (12,22,16,24),(8,13,17,14),(12,4,18,2),
                         (-12,5,-18,2),(-9,13,-19,14),(0,2,1,0)]:
        tie='waist' if (x,z)==(8,13) else 'frame'
        k.cord((x,0,z),(b,2,target),part=tie,ink=CORD[3])
        k.put(x,-1,z,CORD[4],tie)
        k.put(x,-1,z-1,CORD[1],tie)


def third(s,guards):
    c=Camp(s,3,'绷皮架','长枝弯成绷圈，皮边拉出九个绳眼',1,0,(37,18))
    k=Kit(c)
    # 右边一段留给绷紧腰绳的手。左肩向上弯，两个梢头只在顶端相压。
    k.stem((-23,0,0,5),(-19,2,9,4),(-19,2,18,3),(-16,2,26,3),
            (-10,2,30,3),(1,3,29,3),(9,4,27,2))
    k.stem((21,-1,0,4),(18,2,9,4),(18,2,16,4),(16,2,23,3),
            (11,2,26,3),(4,2,28,3),(-5,1,30,2))
    k.stem((-21,1,3,3),(-11,2,1,2),(3,2,1,2),(20,0,3,3))
    # 两根短腿向后岔开，左边保留一截削过的侧枝。
    k.stem((-18,2,14,4),(-22,9,0,4))
    k.stem((18,2,15,4),(22,10,0,3))
    k.stem((-19,2,18,3),(-22,1,22,2),(-25,0,23,1),tip=1)
    k.wrap(-19,2,12,4,2)
    k.wrap(18,2,14,4,2)
    for x,h in [(-5,30),(0,29),(4,28)]:
        k.box((x,0,h-2),(x+1,4,h+1),CORD[1])
        k.box((x,0,h),(x+1,0,h+1),CORD[3])
    stretched_hide(k)
    # 护手备用的半块弧盾还没削底，三条劈木沿左脚斜倚。
    for i,(x,h) in enumerate(((-24,10),(-21,13),(-18,12),(-15,8))):
        for z in range(h):
            y=-7+round(z*.42)
            for u in range(3):
                if (z>h-3 and u==0) or (z<3 and (i==0 or i==3)) or (i==3 and u>0):continue
                shade=SKIN[0] if i%2 else BARK
                if u==0:shade=TREE[1]
                if z==h-1:shade=SKIN[4]
                k.box((x+u,y,z),(x+u,y+1,z),shade,'rack')
    k.stem((-24,-6,4,2),(-15,-5,6,2),part='rack')
    k.bar((-23,-5,8),(-16,-4,9),CORD[2],'rack')
    k.stem((-25,-4,0,3),(-22,1,0,3),part='rack')
    c.tree(1,20,30,1)
    c.nature('hollow_windfall',5,36,-3)
    c.entourage([(4,-22,-6,0,0),(1,13,-9,0,0)],guards)
    c.terrain([('cover0',1,-38,17,1),('cover8',0,13,10,0),('loose_stone_form_0',1,-17,4,0)])
    c.focus=[
        ('腰绳',[-9,12,14],14,9,42,'皮边向绳眼处凸起，萨满握住右侧突出的短绳头。'),
        ('绷圈',[-15,13,25],-38,25,49,'弯枝在顶端交叠，用三道绳圈扎在一起。架脚向后撑开。')]
    return c


def thatch(k):
    # 脊线向左抬高。长坡背风落到木墙下缘，短坡在门上悬挑，梢头长短随草束走。
    eave=[(-33,-6),(-27,-12),(-20,-17),(-10,-18),(1,-18),(14,-17),(24,-14),(34,-6)]
    back=[(-33,12),(-28,21),(-13,27),(10,27),(25,23),(34,14)]
    ridge=[(-33,21),(-26,33),(-20,36),(-14,39),(-4,37),(9,34),(19,31),
           (26,24),(31,13),(34,6)]
    brow=[(-33,12),(-27,24),(-20,29),(-12,30),(0,30),(9,29),(18,24),(26,16),(34,6)]
    # 每把草在横向占三至六格，相邻搭层的束口错开；分片的色差沿茎而非沿等高线走。
    rows=[(-34,0,4),(-29,1,5),(-25,-1,4),(-21,0,6),(-16,1,5),(-12,-1,6),
          (-7,0,5),(-4,2,4),(2,0,5),(7,-1,6),(11,0,5),(17,1,4),(21,0,5),
          (24,-1,4),(29,1,5),(33,0,4),(38,1,3)]
    def bundle(x):
        return next(p for p,q in zip(rows,rows[1:]) if p[0]<=x<q[0])
    top={}
    colors={}
    thick={}
    for x in range(-33,35):
        start,lift,tone=bundle(x)
        side=x-start
        a=interp(eave,x)+lift+int(side==0)
        b=interp(back,x)-lift
        peak=interp([(-33,1),(-19,-1),(-5,0),(15,3),(34,5)],x)
        h=interp(ridge,x)
        for y in along(a,b):
            front=y<peak
            t=abs(y-peak)/(peak-a if front else b-peak)
            tip=interp(brow,x) if front else interp([(-33,7),(-24,11),(9,8),(34,4)],x)
            z=lerp(h,tip,t)-round(1.5*sin(3.14*t))
            crest=1-t
            u=max(-34,min(37,x+(2 if crest>.43 else 0)+int(y>peak)))
            root,rough,shade=bundle(u)
            # 盖脊的短草与两坡的草把错开。压住下层的根头在阴处显暗。
            overlap=.5+rough*.045+.024*cos(x*.42)
            r=3 if t<overlap else 0
            if t>.57 and y>peak and abs(x)<22:r-=1
            z+=r+int(rough>0 and t<.91)
            if abs(y-peak)<=1:
                z=h+3+int((x+8)//5%3==0)
            end=t>.92
            body=4+int(t<overlap)+int(side in (0,2) and end)
            if y<0 and -17<=x<=10:z=max(z,22+body)
            top[x,y]=z
            thick[x,y]=body
            shade=shade-1+int(t<overlap)-int(x>18)
            if 0<=t-overlap<.18:shade-=2
            if u==root:shade-=1
            if t>.69 and side==1:shade+=1
            colors[x,y]=shade
    def ink(x,y,d):
        t=colors[x,y]
        if d>=thick[x,y]-1:return STRAW[1]
        if d>0:t-=1 if d<=2 else 2
        return STRAW[max(1,t)]
    canopy(k,top,ink,lambda x,y:thick[x,y])
    # 每道檐下的散梢接在草把的下侧。在入口前不垂到耳尖的高度。
    for x in range(-32,34):
        root,lift,tone=bundle(x)
        a=interp(eave,x)+lift+int(x==root)
        h=top[x,a]
        length=(4,6,5,4,7,5,6)[(x-root+x//4)%7]
        low=h-length
        if -17<=x<=10:low=max(22,low)
        for z in range(low,h):
            color=STRAW[tone-2 if z==low else tone-1+int(x==root+2)]
            k.put(x,a,z,color,'cloth')
            if z>=low+1:k.put(x,a-1,z,color,'cloth')
    # 两侧用捡来的长木压住草层，杆尾从檐边探出，屋脊留短截斜杈。
    for x,step in ((-23,1),(20,-1)):
        first=interp(eave,x)+3
        pts=[(x,first),(x+step,-9),(x+2*step,-3),(x+2*step,1),
             (x+step,7),(x,13),(x-step,19)]
        for (ax,ay),(bx,by) in zip(pts,pts[1:]):
            k.stem((ax,ay,top[ax,ay]+1,2),(bx,by,top[bx,by]+1,2),part='cloth')
    k.stem((-26,0,38,3),(-15,-1,42,3),(-7,0,41,2),(12,3,37,2),(22,4,33,2),part='cloth')
    # 左边的压杆用余下的草梗缠住，束头从粗绳下向两边散开。
    k.stem((-22,0,39,3),(-23,0,44,2),part='cloth')
    k.wrap(-22,0,39,3,2,'cloth')
    return {p:z-thick[p]+1 for p,z in top.items()}


def weave(k,points,ceiling):
    # 挨着粗桩一进一出编入柳条，每两道换一次前后。低墙贴着下垂的草层收口。
    for (x,y),(a,b) in zip(points,points[1:]):
        dx,dy=a-x,b-y
        cross=abs(dx)>abs(dy)
        for u,v in segment((x,y),(a,b)):
            count=abs(u-x) if cross else abs(v-y)
            for z in range(ceiling[u,v]+2):
                j=z//2
                swing=(count+j%2*3)%6
                off=int(swing in (2,3,4))
                i,l=(u,v+off) if cross else (u+off,v)
                tone=(2,4,3,2,3,1,4)[j%7]
                c=TREE[tone] if z%2 else SPRUCE[4 if j%3 else 6]
                if z in (0,1):c=TREE[0]
                k.put(i,l,z,c)
                if off:k.put(u,v,z,TREE[1])
        k.stem((x,y,0,3),(x,y,ceiling[x,y]+2,3))
    x,y=points[-1]
    k.stem((x,y,0,3),(x,y,ceiling[x,y]+2,3))


def fourth(s,guards):
    c=Camp(s,4,'厚草窝棚','低檐顺坡落下，窝口藏在编墙旁',5,0,(36,18))
    k=Kit(c)
    ceiling=thatch(k)
    weave(k,[(-20,-14),(-24,-6),(-24,3),(-21,12),(-15,18),(-6,20),(4,20),(14,18),
             (21,14),(24,6),(24,-3),(21,-10),(16,-12),(11,-13)],ceiling)
    # 长梁直接跨门，右侧让出编墙，左边的粗桩顶到高肩。
    k.stem((-21,-14,0,5),(-21,-15,12,5),(-19,-14,23,4),(-19,-13,28,4))
    k.stem((12,-13,0,4),(12,-14,9,4),(12,-14,22,4),(11,-12,26,3))
    k.stem((-24,-14,24,3),(-15,-14,26,4),(-1,-14,25,3),(12,-14,23,3),(18,-13,21,2))
    k.stem((-20,-14,24,3),(-16,0,37,3),(-14,15,17,3))
    k.stem((-23,1,0,4),(-22,1,20,4),(-16,0,37,4))
    k.stem((12,-13,23,3),(13,3,32,3),(13,16,12,3))
    k.stem((21,4,0,4),(19,4,18,4),(13,3,32,4))
    k.stem((-16,0,36,3),(0,1,34,3),(14,3,32,3))
    k.wrap(-20,-14,23,4,2)
    k.wrap(12,-14,21,4,2)
    # 迎风的小半面做成编篱。树枝压住下一道的梢，避开退入草窝的路线。
    for x,y,h in ((10,-16,16),(17,-15,15),(24,-12,15)):
        k.stem((x,y,0,3),(x-1,y,9,3),(x,y,h,2),part='screen',tip=1)
    for row in range(7):
        z=1+row*2
        d=1 if row%2 else -1
        color=(SKIN[1],TREE[3],BARK,SKIN[0],BARK,TREE[4],SKIN[1])[row]
        for x in range(9,26):
            y=interp([(9,-16+d),(13,-16),(17,-15-d),(21,-14),(25,-12+d)],x)
            k.box((x,y,z-1),(x,y+1,z),color,'screen')
            if x in (9,25):k.put(x,y,z,SKIN[3],'screen')
    k.wrap(10,-16,12,3,2,'screen')
    k.wrap(24,-12,12,3,2,'screen')
    # 保留压实的睡窝。没有被身体压过的草一直堆到后墙，侧边翻出几束草梢。
    k.nest(-4,8,10,11)
    for x in range(-17,17):
        y0=15-round(.035*(x+1)**2)
        y1=18-max(0,(abs(x)-10)//3)
        for y in along(y0,y1):
            u=(x+y//4)%6
            h=max(0,min(5,(y-y0)//2+int(u<2)))
            for z in range(h):
                k.put(x,y,z,STRAW[4+(u==0) if z==h-1 else 2],'rack',False)
    c.nature('hollow_windfall',8,33,-4)
    c.entourage([(5,-35,-13,0,0),(3,26,-14,0,0)],guards)
    c.terrain([('cover0',1,-47,14,2),('cover0',0,-46,4,0),('loose_stone_form_0',0,12,-6,0)])
    c.focus=[
        ('挡风墙',[6,2,11],35,11,44,'长条从立桩间穿过，墙头都收进了低檐下。'),
        ('压草杆',[-11,14,27],53,32,78,'两根弯木跨过屋脊压住草层。檐下留出长短不同的散梢。')]
    return c


BUILDERS=(first,second,third,fourth,)
