"""卧石、悬檐与古生物化石。全部造型在米制空间定义，取 10 cm 整格。"""
import math
import numpy as np
from 雪坡 import N, BED, LEVEL, SNOW, PACK, DRIFT, SLATE, GRANITE, BONE, TOOTH, DARK, EDGE, SHELTER, RELIC, RIDGE, noise, fade

X0,Z0 = -320,-250
W,D,H = 640,480,220


class Forms:
    def __init__(self, surface):
        self.top=surface[0][N//2+Z0:N//2+Z0+D,N//2+X0:N//2+X0+W]
        self.cells=np.zeros((D,W,H),'u1')
        self.x=(np.arange(X0,X0+W,dtype='f')[None,:]+.5)*.1
        self.z=(np.arange(Z0,Z0+D,dtype='f')[:,None]+.5)*.1
        self.y=(np.arange(H,dtype='f')+.5)*.1-LEVEL*.1
        self.count=0
        self.work=0

    def shape(self,center,extent,mat,inside):
        cx,cy,cz=center
        w,h,d=extent
        ix=max(0,math.floor((cx-w)*10)-X0)
        ax=min(W,math.ceil((cx+w)*10)-X0)
        iz=max(0,math.floor((cz-d)*10)-Z0)
        az=min(D,math.ceil((cz+d)*10)-Z0)
        bottom=max(0,math.floor((cy-h)*10)+LEVEL)
        end=min(H,math.ceil((cy+h)*10)+LEVEL)
        self.count+=1
        assert self.count<=512 and ax>ix and az>iz and end>bottom
        step=max(1,4000000//((ax-ix)*(end-bottom)))
        for j in range(iz,az,step):
            limit=min(j+step,az)
            target=self.cells[j:limit,ix:ax,bottom:end]
            self.work+=target.size
            assert target.size<=4000000 and self.work<=2048000000
            mask=inside(self.x[:,ix:ax,None]-cx,self.y[None,None,bottom:end]-cy,self.z[j:limit,:,None]-cz)
            target[mask]=mat

    def lobe(self,center,dims,mat,yaw=0,power=2.25,pitch=0,roll=0):
        a,b,d=dims
        c,s=math.cos(yaw),math.sin(yaw)
        def test(x,y,z):
            u,v=x*c-z*s,x*s+z*c
            return abs(u/a)**power+abs((y-pitch*v-roll*u)/b)**power+abs(v/d)**power<1
        self.shape(center,(a*abs(c)+d*abs(s),b+abs(pitch)*d+abs(roll)*a,d*abs(c)+a*abs(s)),mat,test)

    def branch(self,nodes,mat,vertical=1.):
        for p,q in zip(nodes,nodes[1:]):
            x,y,z,r=p
            u,v,w,t=q
            radius=max(r,t)
            a,b,d=(u-x)*.5,(v-y)*.5,(w-z)*.5
            dx,dy,dz=a,b/vertical,d
            norm=dx**2+dy**2+dz**2
            def test(X,Y,Z):
                Y=Y/vertical
                f=np.clip((X*dx+Y*dy+Z*dz)/norm,-1,1)
                return (X-f*dx)**2+(Y-f*dy)**2+(Z-f*dz)**2 < (.5*((r+t)+(t-r)*f))**2
            self.shape((x+a,y+b,z+d),(abs(a)+radius,abs(b)+radius*vertical,abs(d)+radius),mat,test)

    def boulder(self,cx,cz,w,d,h,yaw,style,loaded=True):
        c,s=math.cos(yaw),math.sin(yaw)
        extent=math.hypot(w,d)*1.20
        # Exposed shoulders are cut by sloping joints. Each slab has a
        # different long axis, crest, broken face and windward edge.
        slope=(-.31,.22,.14,-.15,.07)[style%5]
        reach=(.67,.86,.94,.56,1.,.8)[style%6]
        def faces(x,z):
            u,v=(x*c-z*s)/w,(x*s+z*c)/d
            coarse=noise(x,z,.44,style+5)
            lip=noise(x,z,1.21,style+1)
            ridge=.074*coarse+.038*lip
            # Two directions of fracture break the corners of a flat slab.
            axis=np.maximum(abs(u+.11*v),abs(v-.12*u))
            cross=np.maximum(abs(.70*u+.73*v),abs(.73*u-.61*v))
            edge=np.maximum(axis*.96,cross*.86)+ridge
            crown=.81+slope*u-.14*v+.084*coarse+.025*lip
            fault=fade((.83*u-.55*v+.13*coarse-.24)/.12)
            crown-=fault*(.075+.042*(style%3))
            over=fade((edge-.51)/.59)
            crown=np.maximum(.05,reach*(crown-.29*over))
            # The lower shoulder is wider than the cap.
            return edge,crown,u,v,coarse,lip
        def rock(x,y,z):
            edge,crown,u,v,coarse,lip=faces(x,z)
            sy=y/h
            return (sy<crown)&(edge<1.035-.13*sy-.034*abs(sy-.23))
        self.shape((cx,0,cz),(extent,h*1.36,extent),SLATE if style%4 else GRANITE,rock)
        if not loaded:
            return
        def coat(x,y,z):
            edge,crown,u,v,coarse,lip=faces(x,z)
            # Vary how much rock shows at the upwind side. A drift follows
            # the planes of its host and rounds the exposed upper edge.
            lee=.32*u-.18*v+.22*coarse+.073*lip
            distance=edge+.10*lee
            cap=fade((1.08-.07*(style%3)-distance)/.39)
            depth=(.25+.23*min(h,4.8))*(.8-.55*lee)*cap
            skirt=fade((edge-.62)/.35)*(.16-.13*lee)
            return (distance<1.03-.06*(style%3))&(y<=h*crown+depth)&(y>=h*(crown-.105-skirt))
        self.shape((cx,0,cz),(extent,h*1.73+.42,extent),DRIFT,coat)

    def crags(self,rare):
        # Back and side walls leave one meandering pass, not a closed ring.
        rocks=[(-24,12.6,5.6,4.4,6.1,-.69),(-22.15,15.9,3.9,3.1,3.55,.4),
            (-25.85,6.6,4.5,6.2,5.65,.33),(21.6,5.3,5.1,4.8,7.6,-.15),
            (24.5,13.8,5.2,6.5,4.9,.32),(18,16.1,2.8,3.2,3.36,-.65),
            (18.9,-16.7,6.7,5.1,8.2,1.1),(-18.8,-18.4,6.8,4.55,9.4,.2),
            (-11.7,-16.8,5.4,4.2,6.8,.35),(6.7,-18.1,5.8,4.9,7.85,-.55),
            (-11,14,3.32,2.72,2.8,-.34),(-9.7,16.3,2.31,1.72,1.58,.4),
            (11.3,12,3.05,2.36,2.45,.33),(12.9,10.6,2.12,1.6,1.72,.13),
            (-11.4,9.5,1.48,1.09,1.26,-.55),(9.6,15.2,1.42,1,1.09,.41)]
        if not rare:
            rocks += [(-13.23,-3.45,4.68,4.23,4.93,.37),(-12.72,1.88,3.38,1.94,2.45,-.4),
                (14.6,-2.8,5.41,4.63,5.9,-.65),(14.2,3.61,3.63,3.35,3.25,.32),
                (-7.85,-6.4,3.52,3.29,3.98,.31),(-6.42,-3.8,2.08,1.81,1.87,.18),
                (-9.58,-4.32,1.75,1.39,2.15,.25),(6.6,-6.05,2.62,2.76,2.47,-.21),
                (7.09,-4.34,1.92,1.36,1.85,.12),(5.32,-4.35,1.26,1.14,1.29,-.4),
                (9.03,-10.52,4.21,3.5,5.38,.41),(-4.4,-10.62,2.55,1.94,2.9,-.23),
                (-13.17,6.25,1.5,2.3,1.47,.2),(11,5,1.95,1.81,1.67,.9),
                (-19,-9,3.86,3.6,6.1,.54),(25,-4,4.53,4,5.16,.41)]
        else:
            rocks += [(13.1,5.3,3.83,3.18,3.7,.62),(-11.1,9.7,3.27,2.65,2.56,.51),
                      (-24.4,-10.6,3.65,3.92,3.2,-.26),(27.4,-13,3.6,4,4.92,.21)]
        for i,p in enumerate(rocks):
            self.boulder(*p,i+1)
        rng=np.random.default_rng(842 if rare else 211)
        for i in range(58):
            t,r=rng.uniform(0,2*math.pi),rng.uniform(10,26)
            x,z=math.cos(t)*r,math.sin(t)*r+2
            if abs(x)<7 or not -17<z<20 or (rare and z<3) or (x<-13 and z>-8):continue
            size=rng.uniform(.29,1.175)
            self.boulder(x,z,size,size*.72,size*.73,t,i+8,i%4>0)

    def slab(self,cx,cz,w,d,h,yaw,lean,drift,seed):
        # Tilted outcrops share a cleavage direction. Shear the cross
        # section along the joint, then cut it on three unequal planes.
        c,s=math.cos(yaw),math.sin(yaw)
        def in_rock(x,y,z):
            a=noise(x,z,.47,seed)
            b=noise(x,z,1.31,seed+1)
            level=y+.5*h
            t=level/h
            dx,dz=x-lean*t,z-drift*t
            u,v=(dx*c-dz*s)/w,(dx*s+dz*c)/d
            cut=.58*u-.84*v+.064*a
            crest=.94-.36*abs(u+.28)-.21*abs(v+.18)+.034*a+.018*b
            crest-=fade((cut-.21)/.09)*.164
            lip=np.minimum(.36,np.maximum(0,t-.31))
            face=np.maximum(abs(u+.15*v),abs(v-.085*u))
            side=np.maximum(abs(.71*u+.70*v+.18*t),abs(.81*u-.54*v))
            shape=np.maximum(face,.9*side)+.056*a+.017*b
            # A recessed bedding joint is a real step in the rock face.
            notch=fade(1-abs((level+.25*x-.086*z)/h-.33)*13)
            return (shape<1.07-.28*t-.41*lip-.072*notch)&(t<crest)
        size=(1.47*(abs(w*c)+abs(d*s))+abs(lean)+.62,.55*h+1.48,
              1.47*(abs(w*s)+abs(d*c))+abs(drift)+.62)
        self.shape((cx,.5*h,cz),size,SLATE,in_rock)

    def tilted_rocks(self,rare):
        # Broken strata at the foot of the retreating slope, largest at
        # the back. The west-facing side stays clear of the mountain pass.
        rocks=[
            (-14.1,-17.1,3.94,3.41,10.04,.62,2.81,-.84),
            (-7.45,-18.47,5.58,4.17,13.62,.42,2.42,-.74),
            (-2.07,-19.71,3.57,3.21,9.72,.11,1.97,.22),
            (6.13,-16.82,3.94,3.11,8.59,.61,2.02,-.92),
            (16.15,-10.63,3.8,2.97,7.88,.53,1.52,-.65),
            (-12.86,12.4,1.19,.91,1.67,.32,.45,.18),
            (-8.24,14.9,.96,1.51,1.35,.28,.22,.08),
            (-8.32,13.5,.69,.56,.68,.33,.12,-.18),
            (10.01,10.15,1.34,.81,1.38,.54,.36,-.23),
            (8.81,10.37,.71,.69,.74,.28,.21,0),
            (-23.85,.92,1.68,1.15,2.42,.45,.55,-.21),
            (-22.18,.98,.65,.51,1.35,.31,.36,-.12),
            (-21.27,1.19,.53,.38,.66,.26,.24,.04),
            (-24.81,-7.42,1.91,1.55,3.47,.68,1.06,-.2),
            (-23.77,-6.18,1.43,.83,1.84,.48,.51,.15),
            (-22.18,-5.54,.89,1.27,1.29,.55,.21,.09)]
        if rare:
            rocks.extend([
                (-19.34,-11.23,2.19,2.63,4.49,.15,1.03,.11),
                (16.4,-.77,1.58,1.55,1.29,.41,.44,.43),
                (18.13,-1.81,2.13,2.59,3.16,.56,.79,.16)])
        else:
            rocks.extend([
                (-12.65,-8.04,3.27,3.45,9.34,.55,2.36,-1.37),
                (-9.86,-8.55,3.06,3.19,13.41,.44,2.88,-.52),
                (-8.45,-6.13,3.14,2.72,8.22,.31,1.95,-.37),
                (-6.88,-5.81,1.77,1.45,6.12,.19,1.74,-.08),
                (-4.84,-4.22,1.44,1.06,2.58,.31,.73,.18),
                (-5.82,-2.95,1.04,.81,1.76,.18,.38,-.11),
                (-6.02,-1.85,.66,.53,.75,.12,.13,-.12),
                (5.55,-6.62,1.66,2.3,6.08,.27,2.09,-.28),
                (7.02,-7.67,2.51,3.58,8.41,.58,2.46,-.74),
                (8.81,-8.12,2.99,3.23,6.47,.31,2.33,-.18),
                (11.4,-5.15,2.21,2.51,5.02,.58,1.31,-.38),
                (7.27,-3.41,1.21,1.8,3.12,.52,.79,.14),
                (6.21,-2.28,.8,.77,1.57,.31,.48,.21),
                (10.02,-1.34,1.61,1.11,2.19,.91,.62,-.06)])
        for i,rock in enumerate(rocks):
            self.slab(*rock,seed=23+i)

    def ledge(self):
        # The snow advances past the broken face of the rock. One exposed
        # shoulder is high, with a split lip and a shorter, lower eastern tail.
        at=(-1.36,6.17,-10.55)
        size=(10.96,8.48,7.98)
        def roof(x,z):
            u=(x-1.25)/8.53
            a=noise(x,z,.355,9)
            b=noise(x,z,1.12,11)
            # A gully in the uphill slab separates two projecting tongues.
            gully=fade(1-abs(x+1.62-.31*z+.29*a)/1.03)
            broken=.82*fade((x+.22*z-3.68+.27*b)/.45)
            front=6.81-2.74*u*u-1.42*gully-broken+.59*a+.14*b
            side=8.76-abs(x)-.16*z+.29*a+.16*b
            reach=np.minimum(front-z,side)
            bench=fade((reach+.67)/3.63)
            seam=fade(1-abs(x+.52*z+.34*a-1.55)/.35)
            bottom=-1.36-.97*u+.27*a+.11*b+.056*z-.28*broken+.21*seam
            top=1.41-1.79*u+.38*a+.1*b+.46*bench-.225*z-.39*gully-.35*broken
            return reach,bottom,np.maximum(bottom+.41,top),gully
        def rock(x,y,z):
            edge,base,top,gully=roof(x,z)
            joint=fade(1-abs(y+.19*x-.075*z-.77)*3.8)
            return (edge>.51+.14*y+.22*joint)&(y>=base)&(y<top)
        def crust(x,y,z):
            edge,base,top,gully=roof(x,z)
            return (edge>.49*(y-top+.19)**2)&(y>=top-.73)&(y<=top+.43)
        def snow(x,y,z):
            edge,base,top,gully=roof(x,z)
            rise=.91+.38*noise(x,z,.36,41)-.28*np.sin(.68*x-.58)-.35*gully
            return (edge>-.24+.57*(y-top-.37)**2)&(y>=top+.01)&(y<=top+rise)
        self.shape(at,size,SLATE,rock)
        self.shape(at,size,PACK,crust)
        self.shape(at,size,DRIFT,snow)
        # Ice grows down from the underside of the actual freezing line.
        # The three groups live on ledges at different depths.
        fringe=[(-6.61,1.16),(-6.38,1.85),(-6.04,2.41),(-5.7,1.45),
                (-5.47,.65),(-4.99,1.72),(-4.68,.92),(-4.56,1.34),
                (-3.91,.46),(-3.63,.77),(-2.93,.96),(-2.63,.55),
                (1.88,.48),(2.36,.69),(3.31,1.05),(3.68,1.66),
                (3.85,1.17),(4.21,.62),(4.94,.83),(5.43,.51)]
        for i,(x,length) in enumerate(fringe):
            column=self.cells[:,math.floor(x*10)-X0]
            mask=(column==PACK)|(column==DRIFT)
            face=np.flatnonzero(mask[-96-Z0:-23-Z0,LEVEL+39:].any(axis=1))
            if not len(face):continue
            j=int(face[-1])-96-Z0-1-i%3
            # There can be a bank or a fallen block in this same column.
            # Locate the air-to-rock transition of the hanging layer.
            sky=column[j]!=0
            soffits=np.flatnonzero(sky[1:]&~sky[:-1])+1
            soffits=soffits[soffits>=LEVEL+39]
            if not len(soffits):continue
            y=int(soffits[0])
            anchor=(y-LEVEL)*.1
            lower=max(int(self.top[j,math.floor(x*10)-X0]),y-1-math.ceil(length*10))
            if sky[lower:y].any() or y<=lower+math.ceil(length*10):continue
            if abs(x)<2.9 and anchor-length<4.15:continue
            z=(j+Z0+.5)*.1
            width=.12+length*.067
            self.branch([(x,anchor+.11,z,width),(x-.015,anchor-length*.38,z+.04,width*.69),
                         (x-.052,anchor-length,z+.082,.047)],PACK)

    def cornice(self,rare):
        self.tilted_rocks(rare)
        # Rear cliff and bedding. Solid down to the snow at the back, split
        # into low drift shelves where the open chamber meets the hillside.
        self.lobe((-2.4,1.25,-17.8),(9.8,6.54,4.56),SLATE,.04,3.4,0,-.165)
        # Exposed slate under the overhang. Snow only settles on upper
        # surfaces open to the sky, not on hidden caps inside the den.
        self.slab(-3.62,-13.83,5.12,2.83,7.67,.14,1.65,-.14,83)
        self.slab(3.58,-13.51,4.25,2.61,5.81,.51,1.05,-.24,85)
        self.slab(-1.59,-12.55,3.75,1.41,4.29,.17,.91,.38,86)
        self.boulder(-6.59,-11.17,3.31,2.31,2.91,.39,27,False)
        self.boulder(6.83,-11.21,3.46,1.84,3.27,-.33,16,False)
        if not rare:
            self.ledge()

    def drift(self):
        # Wind accumulation on the sky-facing silhouette only. Variable
        # thickness makes stepped shoulders, chipped horn tips and open gaps.
        rows=np.arange(H)[None,None,:]
        maximum=np.where(self.cells.any(axis=2),H-self.cells[:,:,::-1].argmax(axis=2),0)
        mask=maximum>0
        z,x=np.nonzero(mask)
        top=maximum[z,x]
        m=self.cells[z,x,top-1]
        soft=np.zeros_like(maximum)
        soft[z,x]=(m==DRIFT)|(m==PACK)
        dx,dz=np.gradient(maximum.astype('f'))
        s=noise(self.x,self.z,.53,6)
        broad=noise(self.x,self.z,.16,8)
        depth=np.rint((2.55+2.1*s+2.2*broad+soft*1.35)*fade((3.9-np.hypot(dx,dz))/3.65))
        height=(maximum+np.maximum(0,depth)).astype('i2')
        assert height.max()<H
        for j in range(0,D,24):
            sl=slice(j,j+24)
            self.cells[sl][(rows>=maximum[sl,:,None])&(rows<height[sl,:,None])&mask[sl,:,None]]=SNOW
            self.cells[sl][rows<self.top[sl,:,None]]=0

    def ground(self):
        # Each maximal occupied Y run is a vertex. Merge face neighbours by
        # sweeping the two sorted lists, including contacts with higher ground.
        solid=np.pad(self.cells!=0,((0,0),(0,0),(1,1)))
        ends=solid[:,:,1:]!=solid[:,:,:-1]
        z,x,y=np.nonzero(ends&solid[:,:,1:])
        zz,xx,top=np.nonzero(ends&solid[:,:,:-1])
        assert len(x)<=200000 and np.array_equal(x,xx) and np.array_equal(z,zz)
        lo,hi=y.tolist(),top.tolist()
        index=z*W+x
        offsets=np.searchsorted(index,np.arange(W*D+1)).tolist()
        levels=self.top.ravel().tolist()
        anchor=len(index)
        roots=list(range(anchor+1))
        def root(i):
            while roots[i]!=i:
                roots[i]=roots[roots[i]]
                i=roots[i]
            return i
        assert not (np.any(x==0) or np.any(x==W-1) or np.any(z==0) or np.any(z==D-1))
        for k in np.unique(index).tolist():
            base=max(levels[k]+1,levels[k-1],levels[k+1],levels[k-W],levels[k+W])
            for i in range(offsets[k],offsets[k+1]):
                if lo[i]<base:roots[root(i)]=anchor
            for other in (k-1,k-W):
                a,b=offsets[k],offsets[other]
                while a<offsets[k+1] and b<offsets[other+1]:
                    if lo[a]<hi[b] and lo[b]<hi[a]:
                        f,g=root(a),root(b)
                        roots[min(f,g)]=max(f,g)
                    if hi[a]<=hi[b]:a+=1
                    else:b+=1
        chips=[i for i in range(anchor) if root(i)!=anchor]
        removed=sum(hi[i]-lo[i] for i in chips)
        assert removed<=32,('悬空形体',removed)
        for i in chips:
            self.cells[z[i],x[i],lo[i]:hi[i]]=0
        print('supported spans',anchor-len(chips),'edge chips removed',removed)

    def room(self,profile):
        # Cover and clearance are separate. Open sky alone would pass an
        # empty-height test even if the den ended up in front of the ledge.
        a,b=profile['clearAlertM']
        n=math.ceil(a*5)
        rear,front=[math.ceil(i*10) for i in profile['alertDepthM']]
        x,z=BED
        bed=(slice(z-Z0-rear,z-Z0+front),slice(x-X0-n,x-X0+n))
        assert np.all(self.top[bed]==LEVEL)
        solid=self.cells[bed][:,:,LEVEL:]!=0
        covered=solid.any(axis=2)
        assert covered.any() and covered[rear,n], '卧窝正上方无掩体'
        headroom=solid.argmax(axis=2)[covered].min()/10
        assert headroom>=max(b,3.81), '卧窝举拳空间不足'
        n=math.ceil(profile['clearRunM'][0]*5)
        gate=(slice(z-Z0,100-Z0),slice(x-X0-n,x-X0+n))
        assert np.ptp(self.top[gate])<=6
        assert not self.cells[gate][:,:,LEVEL:LEVEL+40].any()
        print('bed cover',round(float(covered.mean())*100,1),'% clearance',headroom,'m')

    def boxes(self):
        # Run ends in Y carry the actual material. The second pass joins
        # neighbouring identical runs along X. Interiors never overlap.
        block=np.zeros((D,W,H+2),'u1')
        block[:,:,1:-1]=self.cells
        crossing=block[:,:,1:]!=block[:,:,:-1]
        z,x,y=np.nonzero(crossing & (block[:,:,1:]>0))
        zz,xx,top=np.nonzero(crossing & (block[:,:,:-1]>0))
        assert np.array_equal(zz,z) and np.array_equal(xx,x)
        m=self.cells[z,x,y]
        start=np.lexsort((x,z,m,top,y))
        z,x,y,top,m=[a[start] for a in (z,x,y,top,m)]
        join=(np.diff(z)==0)&(np.diff(x)==1)&(np.diff(y)==0)&(np.diff(top)==0)&(np.diff(m)==0)
        i=np.flatnonzero(np.r_[True,~join])
        end=np.r_[i[1:]-1,len(y)-1]
        x0,x1=x[i]+X0,x[end]+X0+1
        z=z[i]+Z0
        y,top,m=y[i],top[i],m[i]
        over_bed=(z< -27)&(z> -141)&(x0<61)&(x1> -68)
        cat=np.where((m==BONE)|(m==TOOTH)|(m==DARK)|(m==EDGE),RELIC,np.where(over_bed,SHELTER,RIDGE))
        result=np.stack([x0,y,z,x1,top,z+1,m,cat],axis=1).astype('<i2')
        assert len(result)<=262144 and (x1-x0).sum()<=2000000
        print('shapes',self.count,'tests',self.work,'boxes',len(result),'columns',int((x1-x0).sum()))
        return result
