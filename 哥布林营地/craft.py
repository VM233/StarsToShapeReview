"""营造配方。建筑保持整格，不填小数格，不用缩放拼接。"""
from collections import Counter
from itertools import product
from math import sin, cos

from sources import palette, clan_inks, STOCK

SPRUCE = palette('云杉木',[2,3,4,5,7,8,10,11,12])
STONE = palette('矿石石头')
G = clan_inks()
INK, DENIM, BARK, CUT, TWINE = [G[i] for i in (6,7,10,11,8)]
SKIN, PELT, STRAW, CORD, TREE, WOOL = (STOCK[k] for k in ('leather','raw_hide','hay','rope','spruce_log','wool'))

# 三种文件读取同一套图层。场地、森林和角色仅供摆放预览。
LAYOUTS = (
    {'frame':'偏脊与拉桩','cloth':'缝皮棚面','curtain':'挡风皮帘','rack':'草席','roll':'皮卷'},
    {'frame':'残干与横担','deck':'劈板台面','ladder':'独木梯','cloth':'护板','ties':'风旗吊绳','banner':'风旗布面'},
    {'frame':'斜架与拉绳','cloth':'张开的兽皮','waist':'右侧腰绳','rack':'盾坯'},
    {'frame':'矮桩与编墙','screen':'迎风编篱','cloth':'覆草与压杆','rack':'卧草与枕边'},
)
STAGE = ('base','tuft','bank','plant','tree','leaves','log','fence','chest','lid')
SPECIMENS = {'hollow_windfall':'倒木','loose_stone_form_0':'松石','fern_splayed':'蕨草','tree':'林木'}


def turn(x,y,n):
    return ((x,y),(-y-1,x),(-x-1,-y-1),(y,-x-1))[n%4]


def lerp(a,b,k):
    return round(a*(1-k)+b*k)


def segment(p,q):
    """曼哈顿连通的栅格线，细拉绳和斜梁不会对角悬接。"""
    v=list(p)
    yield tuple(v)
    changes=[]
    for j,(a,b) in enumerate(zip(p,q)):
        for i in range(abs(b-a)):
            changes.append(((i+.5)/abs(b-a),j,1 if b>a else -1))
    for _,j,k in sorted(changes):
        v[j]+=k
        yield tuple(v)


def along(a,b):
    return range(min(a,b),max(a,b)+1)


def elbow(x,y,z):
    return ((x+1,y,z),(x-1,y,z),(x,y+1,z),(x,y-1,z),(x,y,z+1),(x,y,z-1))


class Plot:
    """整片林地与各座审查台只共享安装规则。地面和站位各自布置。"""
    def __init__(self,src,title,seed,gate,gate_y,treasure):
        self.src=src
        self.title=title
        self.seed=seed
        self.gate=gate
        self.gate_y=gate_y
        self.treasure=treasure
        self.units={}
        self.owners={}
        self.placements=[]
        self.imports=[]
        self.immutable={}
        self.land={}
        self.member=set()
        self.reserved=set()
        self.clearway=set()

    def add(self,x,y,z,c,layer='frame', *, replace=True):
        p=(x,y,z)
        if p in self.immutable:
            raise ValueError((self.title,layer,p,self.immutable[p]))
        if replace or p not in self.units:
            self.units[p]=(layer,c)

    def box(self,p,q,c,layer='frame',replace=True):
        for x,y,z in product(*(along(a,b) for a,b in zip(p,q))):
            self.add(x,y,z,c,layer,replace=replace)

    def rope(self,p,q,slack=1,layer='frame',color=TWINE):
        prev=p
        n=max(abs(a-b) for a,b in zip(p,q))
        for i in range(1,n+1):
            t=i/n
            pt=tuple(lerp(a,b,t)-int(j==2)*round(4*slack*t*(1-t)) for j,(a,b) in enumerate(zip(p,q)))
            for pos in segment(prev,pt):
                self.add(*pos,color,layer)
            prev=pt

    def place(self,kind,name):
        index=len(self.placements)
        self.placements.append(dict(id=index,kind=kind,name=name))
        return index

    def stamp(self,what,cells,x,y,z=0,rot=0,layer='plant',opt=False,*,owner=None,species=None):
        grid={(*[a+b for a,b in zip(turn(i,j,rot),(x,y))],z+k):color for (i,j,k),color in cells.items()}
        assert len(grid)==len(cells)
        bad=next((p for p in grid if p in self.units and not (layer=='tree' and self.units[p][0]=='bank')),None)
        if bad is None:
            bad=next((p for p in grid if p[2]==0 and (p[:2] not in self.land or p[:2] in self.reserved)),None)
        if bad is None:
            bad=next((p for p in grid if p in self.member),None)
        if bad is None and layer=='plant':
            bad=next((p for p in grid if p[2]<19 and p[:2] in self.clearway),None)
        if bad is not None:
            if opt:
                return False
            raise ValueError((self.title,what,bad,self.units.get(bad)))
        if species in SPECIMENS:
            owner=self.place(species,SPECIMENS[species])
        for p,c in grid.items():
            if owner is not None:self.owners[p]=owner
            part='leaves' if layer=='tree' and c in (self.src.colors['GoldenLeaves'],self.src.colors['Leaves']) else layer
            self.units[p]=(part,c)
            self.immutable[p]=what
        self.imports.append((what,len(grid),x,y,z,rot))
        return True

    def nature(self,key,no,x,y,rot=0,*,opt=False):
        return self.stamp(f'{key}/{no}',self.src.scatter[key,no],x,y,0,rot,
                          'log' if key=='hollow_windfall' else 'plant',opt,species=key)

    def tree(self,form,x,y,rot=0):
        self.stamp('tree/'+str(form),self.src.trees[form],x,y,0,rot,'tree',species='tree')

    def fallow(self):
        rows=self.src.fences[self.seed]
        assert all(self.src.colors[k] for k in ('SprucePlank','Wood'))
        cells={(u-22,0,h):self.src.colors[{8:'Wood',47:'SprucePlank'}[m]] for u,h,m in rows}
        self.stamp('RuinWayside.Fallow/'+str(self.seed),cells,self.gate,self.gate_y,0,0,'fence')

    def box_model(self):
        x,y=self.treasure
        chest=self.place('chest','老旧木箱')
        for key,group in (('Body','chest'),('Lid','lid')):
            self.stamp('spruce_antique_chest/'+key,self.src.chest[key],x,y,0,0,group,owner=chest)
        self.reserved.update(product(range(x-7,x+7),range(y-13,y+8)))


class Camp(Plot):
    def __init__(self,src,num,title,subtitle,seed,gate,treasure):
        self.road=-37
        super().__init__(src,title,seed,gate,self.road+15,treasure)
        self.num=num
        self.layers=LAYOUTS[num-1]
        self.subtitle=subtitle
        self.main_half=57
        self.detour_x=52
        self.retinue=[]
        self.focus=[]
        self.floor()
        self.fallow()
        self.box_model()

    def floor(self):
        """旧路切片。岩台切面逐层收进，体块覆盖草甸、踏实的土与磨圆的铺路石。"""
        colors=self.src.colors
        def noise(x,y,n):
            return sin(x*.31/n+cos(y*.25/n))+cos(.35*y/n+sin(x*.32/n))*.72+sin((x+y)*.39/n)*.38
        def height(x,y):
            return y-self.road-round(1.6*sin(x*.087+self.num))
        target_x,target_y=self.treasure
        bend=target_y-10
        for x,y in product(range(-65,66),range(-48,51)):
            a,b=abs(x),abs(y-1)
            g=noise(x+10*self.num,y,1.8)
            rim=round(min(62-a,46-b,(96-a-b)*.7)+g*1.25)
            # 道路出片的位置留完整肩宽，靠外的基底再逐层收边。
            if abs(height(x,y))<=7:
                rim=max(rim,63-a)
            if rim<0:
                continue
            depth=max(2,min(4,2+rim))
            r=height(x,y)
            side_x=self.detour_x+(1 if self.num!=2 else -1)
            aisle=(abs(x-side_x)<=4 and self.road<=y<=bend+4) or (target_x-4<=x<=side_x+4 and abs(y-bend)<=4)
            if aisle:
                self.clearway.add((x,y))
            # 主体下方只截一块小草地，放回路边时与周边地形严丝合缝。
            radius=((41,35),(35,26),(30,19),(41,34))[self.num-1]
            u,v=abs(x+13)/radius[0],abs(y-12)/radius[1]
            edge=1-(u**2.65+v**2.65)**(1/2.65)+.036*noise(x+12,y,.86)+.018*noise(x,y,.47)
            island=edge>0
            rx,ry=((26,19),(21,14),(21,7),(26,19))[self.num-1]
            yard=((x+13)/rx)**2+((y-11)/ry)**2+g*.1<1
            walk=abs(x-self.gate-round(sin(y/7)))<5+round(g) and self.road+4<y<0
            path=abs(r)<=6+round(g)
            approach=self.num==2 and (abs(x-43-.20*(y+32))<5+g and y<-7)
            mud=self.num==3 and ((x-10)/15)**2+((y-10)/13)**2<1+g*.10
            if island:
                local=x+13
                wear=noise(x,y,.70)+.28*noise(x+3,y,.31)
                track=(-2,-9,3,-4)[self.num-1]
                trample=y<12 and abs(local-track-2*sin((y+7)*.23))<5.7+1.7*wear
                if yard or trample:
                    c=colors['Mud' if wear>.59 else 'Soil']
                    tag='yard'
                else:
                    c=colors['GoldenLeaves' if g+.3*wear>.25 else 'Grass']
                    tag='grass'
            elif path or approach or (walk and self.num!=1) or (self.num==3 and -10<y<6 and abs(x-self.gate-1)<7):
                # 石面不挡脚。连续磨痕、粗灰缝和缺角比等长棋盘更显得像旧路。
                a1,b1=(x,r) if not approach else (y,x-43)
                row=(b1+18)//4
                width=(8,11,7,9,10)[row%5]
                block=(a1+row*5+128)//width
                u,v=(a1+row*5+128)%width,(b1+18)%4
                k=(row*7+block*13)%8
                c=STONE[5+k//3] if u and v else STONE[3]
                if (not u and not v) or (u<=1 and k==1) or (abs(r)>5 and path and noise(x-5,y,.62)>.8):
                    c=colors['Soil']
                tag='path'
            elif mud:
                c=colors['Mud'] if g<.9 else colors['Soil']
                tag='mud'
            elif yard or walk or abs(r)<=8+g or aisle:
                c=colors['Soil'] if noise(x,y,1.4)<.9 else colors['Mud']
                tag='yard'
            else:
                c=colors['Grass'] if g<.55 else colors['GoldenLeaves']
                tag='grass'
            self.land[x,y]=tag
            for h in range(-depth,0):
                value=c if h==-1 else colors['Soil'] if island or h>-4 or (x//8+y//9)%4 else STONE[1]
                if island and h==-2 and tag=='grass' and wear>.22:
                    value=colors['Grass']
                if island and h==-3 and g<-.7:
                    value=colors['Mud']
                # 下层的草皮和泥土向内错半步，路边视图仍使用连贯的原地面。
                standalone=island and edge>max(0,-h-2)*.041
                self.add(x,y,h,value,'base' if standalone else 'bank')

    def entourage(self,sequence,guards):
        for i,x,y,h,rot in sequence:
            # 模型原件握柄与手掌有交格，握住处只显示手。参照格使用双倍整数坐标。
            b,w=guards[i]
            points={ (2*x+a,2*y+d,2*h+k):c for (u,v,k),c in (w|b).items() for a,d in [turn(u,v,rot)] }
            foot={(a//2,b//2) for (a,b,z) in points if z==h*2}
            collision=Counter(self.units[p][0] for a,b,z in points if (p:=(a//2,b//2,z//2)) in self.units)
            overlap=sum(len(points.keys() & old[-1].keys()) for old in self.retinue)
            unsupported=[(a,b,h-1) for a,b in foot if (a,b,h-1) not in self.units]
            assert not (collision or overlap or unsupported),(self.title,i,collision,overlap,unsupported[:2])
            self.retinue.append((i,x,y,h,rot,points))
            self.member.update((a//2,b//2,z//2) for a,b,z in points)
            self.reserved.update((a//2,b//2) for a,b,z in points if z<2*h+16)

    def terrain(self,tufts):
        # 每组只摆几簇已登记草木。其余位置保持空旷。
        for t in tufts:
            key,no,x,y,rot=t
            assert self.units[x,y,-1][0]=='base'
            self.stamp(f'{key}/{no}',self.src.scatter[key,no],x,y,0,rot,'tuft',species=key)
        for spec in [('fern_splayed',0,-49,26,2),('loose_stone_form_0',6,-46,-12,1),
                     ('cover0',1,30,34,1),('cover8',1,-36,-19,1),('cover0',0,42,-19,2)]:
            self.nature(*spec,opt=True)


class Glade(Plot):
    """同一队在林缘落脚的摆放示例。只安排原建筑的位置，场地不写进四份 VOX。"""
    def __init__(self,src,camps):
        super().__init__(src,'棘帽营地',1,4,-41,(30,-8))
        self.road=-63
        self.origins=[(-50,25,1),(69,-5,0),(-77,-25,0),(25,39,0)]
        self.floor()
        self.fallow()
        self.box_model()
        for c,(x,y,rot) in zip(camps,self.origins,strict=True):
            # Preserve authored parts in the clearing so each hit maps to its source VOX.
            by_part={key:{} for key in c.layers}
            for (u,v,z),(key,col) in c.units.items():
                if key in by_part:
                    by_part[key][u+13,v-12,z]=col
            for key,positions in by_part.items():
                assert positions and (key!='banner' or rot==0)
                slot='banner' if key=='banner' else f'camp{c.num}.{key}'
                self.stamp(c.title,positions,x,y,rot=rot,layer=slot)
        for variant,x,y,turns in ((9,-104,-9,2),(9,-94,30,3),(9,-59,69,1),(0,-15,65,1),
                                  (9,24,73,3),(9,70,62,2),(9,99,25,1)):
            self.tree(variant,x,y,turns)
        self.nature('hollow_windfall',6,42,-34,0)
        self.nature('hollow_windfall',3,-25,-31,1)
        # 草木都来自项目的地表散布源。小簇靠草坡边缘和桩脚，夯实的路上不补草。
        for i,(x,y) in enumerate([(-101,3),(-78,8),(-99,-37),(-56,-32),(-28,10),(-16,15),
                                   (-9,29),(6,16),(51,8),(84,23),(91,-28),(62,-34),
                                   (-41,-48),(27,-52),(71,-46),(-45,-67),(53,-63),(3,-78),
                                   (97,-23),(96,-17),(-21,55),(-14,43),(-23,34),(-3,53),
                                   (-91,4),(-71,59),(60,42),(64,53),(-96,-52),(86,-47)]):
            if i%3!=1:self.nature('fern_splayed',i%3,x,y,i%4,opt=True)
            for j,(u,v) in enumerate(((1,5),(-5,2),(7,-3),(4,3),(-6,-3))):
                species='cover0' if (i+j)%3 else 'cover8'
                self.nature(species,(i*5+j)%3,x+u,y+v,(i+2*j)%4,opt=True)
        for m,x,y in [(0,-94,-29),(6,88,-29),(1,21,-33),(0,-58,3),(1,-59,-66),(0,73,-51)]:
            self.nature('loose_stone_form_0',m,x,y,m%4,opt=True)

    def floor(self):
        colors=self.src.colors
        for x,y in product(range(-117,118),range(-85,86)):
            # 旧路沿斜坡绕进画面。林地的外轮廓随路肩和树根收进。
            a=sin(x*.13+y*.16)+.85*sin(.29*x-.19*y)+.64*cos(.4*y+.11*x)
            b=sin(x*.068-.08*y)+cos(.052*x+.14*y)
            depth=min(111-abs(x),82-abs(y),.67*(168-abs(x)-abs(y)))
            r=y-self.road-round(7*sin(x*.032)-.04*x)
            if abs(r)<=7:depth=max(depth,112-abs(x))
            edge=round(depth+1.8*a+1.6*b)
            if edge<0:continue
            # 出入口、脚窝和铺位所在的地面保持连续。远离建筑后略有起伏。
            top=-1+max(0,min(3,round((8-depth)*.45+.6*b))) if abs(r)>12 else -1
            low=-min(5,2+edge)
            on_road=abs(r)<6+round(.8*a)
            yard=((x+3)/75)**2+((y+9)/26)**2+.068*a+.06*b<1
            gate=abs(x-3-3*cos(y*.19))<5+a and self.road<y<-13
            near_foot=((x+53)/24)**2+((y-8)/17)**2+.12*b<1 or ((x-19)/23)**2+((y-15)/20)**2+.11*a<1
            if on_road:
                p=(x+12*(r//4))%15
                stone=(p>1 and r%4 and abs(r)<=4 and a>-.9)
                color=STONE[5+int(b>0)] if stone else colors['Soil' if b<.78 else 'Mud']
            elif (yard or gate or near_foot) and a+.62*b<2.46:
                color=colors['Soil' if a+.4*b<.5 else 'Mud']
            else:
                color=colors['GoldenLeaves' if b+a*.23>.55 else 'Grass' if b+a*.22>-1.21 else 'Leaves']
            self.land[x,y]=color
            if on_road or gate:self.clearway.add((x,y))
            for h in range(low,top+1):
                shade=color if h==top or (top-h==1 and a>0) else colors['Soil' if a<1.1 else 'Mud']
                self.add(x,y,h,shade,'bank')
