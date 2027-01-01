"""山肩、走向交错的雪沟、卧窝和按霜背足迹压低的表层。横轴 X，向谷口为 +Z。"""
import math
import numpy as np

N = 1200
# Local finishes, then actual VoxelMaterial ids for snow, slate, granite, limestone.
PACK, DRIFT, BONE, TOOTH, EDGE, DARK, SNOW, SLATE, GRANITE, LIME = range(1,11)
APRON, RIDGE, SHELTER, LANE, TRACK, RELIC = range(1,7)
BED = (0,-60)
LEVEL = 24
LUT = np.random.default_rng(11893).uniform(-1,1,(256,256)).astype('f')


def sat(t):
    return np.clip(t,0,1)


def fade(t):
    t = sat(t)
    return t*t*(3-2*t)


def noise(x,z,f=1,k=0):
    x = x*f + k*11.72
    z = z*f - k*6.47
    u,v = np.floor(x).astype('i'),np.floor(z).astype('i')
    a,b = fade((x-u).astype('f')),fade((z-v).astype('f'))
    return (1-b)*((1-a)*LUT[v&255,u&255]+a*LUT[v&255,(u+1)&255])+b*((1-a)*LUT[(v+1)&255,u&255]+a*LUT[(v+1)&255,(u+1)&255])


def region(x,z,w,d):
    return (slice(max(0,N//2+math.floor((z-d)*10)),min(N,N//2+math.ceil((z+d)*10))),
            slice(max(0,N//2+math.floor((x-w)*10)),min(N,N//2+math.ceil((x+w)*10))))


def coords(window):
    a,b=window
    return ((np.arange(b.start,b.stop,dtype='f')[None,:]+.5-N//2)*.1,
            (np.arange(a.start,a.stop,dtype='f')[:,None]+.5-N//2)*.1)


# Each rocky shoulder has a tilted crown, a steep wall, then a runout of
# collected snow. The pass winds between the flanks and opens downstream.
RIDGES = [
 (-69,-54,21,26,27,-.4),(-53,-43,24,21,36,.33),(-34,-58,26,17,31,-.38),
 (-13,-55,15,25,24,.29),(5,-66,21,21,34,.28),(21,-49,22,22,30,-.29),
 (32,-40,18,17,24,-.63),(52,-39,22,29,42,.38),(61,-13,18,31,32,-.22),
 (54,14,22,26,26,.06),(47,34,24,18,19,-.4),(67,49,14,26,21,-.26),
 (-53,-11,20,26,25,.12),(-44,8,18,28,23,-.47),(-52,27,17,14,15,.3),
 (-57,45,19,22,18,-.42),(-31,51,21,15,10,.08),(-20,61,18,18,11,-.17),
 (24,57,14,14,9,-.1),(45,64,20,11,11,.17),
 (-29,-25,16,18,17,.41),(-12,-31,15,16,14,-.15),(1,-28,13,15,15,.2),
 (13,-27,13,16,12,-.38),(23,-24,14,12,15,.08),
 (36,-8,11,24,17,.05),(-38,-1,10,21,15,-.37),
 (-28,20,9,14,11,-.6),(28,23,10,12,9,.72), (34,5,9,13,10,.3),
 (-21,36,13,8,6,.3),(21,37,10,9,6,-.12), (3,-43,7,12,21,.04)]


# Foot centre, heading change and load. The stride shortens, splays
# and finally plants both feet near the bed. X is across the pass.
STEPS = [
    (-.36,-2.61,-.28,1.03),(.41,-2.37,.21,1.18),
    (-.01,-1.35,.12,.91),(1.14,-.62,.58,1.04),
    (1.2,.69,.32,.83),(2.47,1.34,.49,1.11),
    (2.39,2.86,.12,1.02),(3.53,3.95,.31,.94),
    (3.04,5.44,-.16,.88),(3.7,6.84,.08,1.07),
    (2.84,8.23,-.37,1.04),(3.17,9.81,-.1,.95),
    (1.9,11.23,-.56,.86),(1.79,12.77,-.35,.84),
    (.29,14.19,-.6,.74),(.24,15.63,-.34,.72)]
HANDS = [(-1.65,-3.06,.33,1.05),(1.67,-3.07,-.29,.92)]


def tracks(top,mat,zone):
    # A 50 x 55 cm foot displaces the snow beyond its sole. The palm
    # spans 80 cm. Fingers drag towards the body as it rises, leaving
    # four shallow furrows and a ridge on the far side of each hand.
    assert len(STEPS)==16 and len(HANDS)==2
    for j,(xx,zz,angle,weight) in enumerate(STEPS+HANDS):
        hand=j>=len(STEPS)
        win=region(xx,zz,1.13,1.21)
        X,Z=coords(win)
        c,s=math.cos(angle),math.sin(angle)
        u=(X-xx)*c-(Z-zz)*s
        v=(X-xx)*s+(Z-zz)*c
        assert max(u.shape)<=32
        width=.38 if hand else .275
        pad=abs(u/width)**3+abs((v-.035)/(.226 if hand else .279))**2.8
        load=fade((1.4-pad)/1.03)
        fingers=np.zeros_like(u)
        for i,d in enumerate((-.28,-.09,.11,.29) if hand else (-.197,0,.197)):
            if hand:
                offset=u-d*(1.03+.39*v)
                tip=.41+.115*math.sin(2.7*j+i)
                depth=(offset/.08)**2+((v-.32)/tip)**4
            else:
                depth=((u-d)/.082)**2+((v+.285-.044*abs(i-1))/.139)**2
            fingers=np.maximum(fingers,fade((1.4-depth)/.96))
        if hand:
            heel=fade((.85-(u/.52)**2-((v+.39)/.18)**2)*1.7)
        else:
            flank=(-1 if j%2==0 else 1)*u
            heel=fade((1.38-((flank-.137)/.285)**2-((v-.284)/.157)**2)*1.3)
        press=np.maximum(load*(1.52+.37*np.cos(13*u+1.61*j)),fingers*1.36)
        displaced=heel*(1-load)*(1-fingers)*(1.08+.24*np.sin(24*u+j))
        delta=np.rint(weight*(displaced-press)).astype('<i2')
        top[win]+=delta
        mat[win][delta<0]=PACK
        mat[win][delta>0]=DRIFT
        zone[win][delta<0]=TRACK


def windbanks(h,mat,rare):
    # Outcrops catch snow on one face. Their tails extend along the same
    # crosswind, with scoured gaps between them. Support and openings are
    # checked on the final snow surface, including buried tips of the ribs.
    drifts=[
        (-10.27,11.46,3.9,1.3,.32,.4),(10.08,11.2,3.6,1.63,.64,.265),
        (-9.8,7,2.58,.95,-.24,.34),(-6.84,5.58,2.99,.52,.35,.23),
        (8.74,2.72,3.04,1.17,.62,.53),(7.53,6.14,2.8,.56,.35,.22),
        (-5.13,-2.9,2.35,1.48,.24,.79),(4.24,-3.41,1.57,.88,.59,.53),
        (-4.55,-6.85,1.88,2.19,.27,.81),(4.93,-6.39,1.8,2.55,-.31,.91),
        (-22.3,9.88,4.8,1.4,.71,.84),(-21.9,4.26,2.96,1.34,.13,.61),
        (-13.31,13.7,2.67,1.69,.24,.83),(-8.81,18.8,3.84,.71,.51,.32)]
    if rare:
        drifts+=[
            (-15.42,-3.82,4.7,2.77,-.17,1.91),(-14.58,-1.45,3.9,1.2,.33,.73),
            (-11.75,.34,2.42,.81,.4,.43),(-6.38,-1.8,2.44,1.51,.73,.84),
            (6.34,.6,2.17,1.69,.21,1.14),(10.03,.75,3.61,1.24,.55,.88),
            (11.48,-4.28,3.11,1.6,-.73,1.1),(15.98,-3.63,3.31,1.42,.32,.83)]
    else:
        drifts+=[
            (-10.66,-1.13,4.93,1.85,.6,1.19),(-6.3,-1.84,2.39,1.11,.59,.52),
            (11.49,2.63,3.49,1.49,.36,.74),(7.39,-2.36,2.68,1.03,.43,.68),
            (-13.13,5.48,2.73,1.14,-.31,.63),(9.73,-5.64,2.47,2.16,.41,.72)]
    for j,(cx,cz,a,b,yaw,depth) in enumerate(drifts):
        radius=math.hypot(a,b)+.62
        window=region(cx,cz,radius,radius)
        X,Z=coords(window)
        c,s=math.cos(yaw),math.sin(yaw)
        u=((X-cx)*c+(Z-cz)*s)/a
        v=((Z-cz)*c-(X-cx)*s)/b
        grain=noise(X,Z,1.24,6)
        edge=1-(u+.033*grain)**2-(v+.18*u**2+.11*grain)**2
        crest=fade(edge)*(.89-.42*u+.17*grain)
        h[window]+=depth*crest
        mat[window][(crest>.51)&(grain>-.18)]=DRIFT


def heightfield(rare):
    x,z = coords((slice(0,N),slice(0,N)))
    # Both variants occupy one site. Vary only the interior. An identical
    # apron gives the native view the exact same ownership and merged spans.
    interior=fade((37-np.maximum(abs(x),abs(z)))/12) if rare else None
    def detail(scale,layer):
        host=noise(x,z,scale,4+layer)
        if not rare:return host
        return host+interior*(noise(x,z,scale,6+layer)-host)
    bulk=detail(.046,0)
    fold=detail(.128,2)
    ripple=detail(.44,1)
    dx=bulk*2.15+ripple*.31+.12*detail(1.8,5)
    dz=fold*1.62+ripple*.29+.13*detail(1.45,7)
    # Preserve two openings through the valley. The high western shelf
    # breaks the line of sight from the low approach.
    h = np.zeros((N,N),'f')
    for j,(cx,cz,a,b,peak,angle) in enumerate(RIDGES):
        radius=min(max(a,b)*1.31+3,44)
        window=region(cx,cz,radius,radius)
        X,Z=coords(window)
        u=X+dx[window]-cx
        v=Z+dz[window]-cz
        c,s=math.cos(angle),math.sin(angle)
        r1,r2=(u*c+v*s)/a,(v*c-u*s)/b
        t=(abs(r1)**2.45+abs(r2)**2.45)**(1/2.45)
        w=fade((1.16-t)/.49)
        cap = np.maximum(0,1-.61*t-.20*r1+(.15 if j%2 else -.12)*r2)
        ribs = np.sin(8*r1+1.4*r2+fold[window]) + .48*np.sin(19*r1+2*r2)
        relief = cap*peak + ribs*(.73+.085*peak)*np.minimum(1,t*1.9)
        face = fade((.91-t+.05*fold[window])/.16)
        shoulder = w*((.45+.53*face)*relief+.09*peak)
        view=h[window]
        blend=np.maximum(0,1.4-abs(view-shoulder))
        view[:]=np.maximum(view,shoulder)+.14*blend**2*(view>0)
    # Low-amplitude wind ridges and small outcrops follow a different
    # direction from the supporting rock. The inner snow is traversable.
    radius=np.sqrt((x*.93)**2+((z-3)*.79)**2)
    apron=fade((radius-9)/17)
    h += (.7+.52*bulk+.34*fold+.155*ripple+.07*noise(x,z,1.38,13))*apron
    h += fade((h-3)/9)*(.9*fold+.45*ripple+.145*noise(x,z,1.07,15))
    # West pass: a second outlet with a saddle and a sinuous approach behind
    # the outcrops. Blend into the original mountains on the same border.
    trail=[(-65,-5.6),(-52,-10.4),(-42,-11.6),(-32,-6.75),(-26,-3.2),
           (-20.5,-.95),(-17.74,4.8),(-16.65,9.6),(-15.88,15.62),(-11,21.5),(-6,26)]
    distance=np.full_like(h,100)
    for (ax,az),(bx,bz) in zip(trail,trail[1:]):
        window=region((ax+bx)*.5,(az+bz)*.5,abs(ax-bx)*.5+14,abs(az-bz)*.5+14)
        X,Z=coords(window)
        u,v=bx-ax,bz-az
        t=sat(((X-ax)*u+(Z-az)*v)/(u*u+v*v))
        ds=(X-ax-t*u)**2+(Z-az-t*v)**2
        distance[window]=np.minimum(distance[window],ds)
    gap=np.sqrt(distance)
    width=1.9+.48*bulk+.45*fold+.11*ripple
    border=fade((gap-width)/9.6)
    shoulder=fade((gap-width)/3.8)
    traillevel=.43+.21*fold+.10*ripple+.75*fade((-x-20)/17)+.14*bulk
    runout=traillevel+shoulder*(1.52+.63*bulk)+border*39
    h=np.minimum(h,runout)
    # Bare rock occurs on steep facets of actual outcrops. Snow builds
    # on their upper edges. Keep each rock unit spatially continuous.
    north,east=np.gradient(h)
    steep=10*np.hypot(north,east)
    rock=(steep>1.05+.47*bulk+.25*fold)&(h>1.3)
    mat=np.where(rock,np.where(bulk+.18*fold>.35,GRANITE,SLATE),SNOW).astype('u1')
    zone=np.where(h>4,RIDGE,LANE).astype('u1')
    zone[radius<18]=APRON
    zone[(z<-1)&(z>-13)&(abs(x)<8)]=SHELTER
    # A narrow broken line of windblown snow crosses the knees of the ridge.
    h += (1-apron)*(.09*fold+.038*ripple)
    h += LEVEL*.1
    # The outer snow lip is swept up behind the den, not a circular dam.
    forms=[(-8.1,-9,4.9,4.2,1.43), (8.7,-8,5.5,4.6,1.62),(-11,5,3.9,3.6,.54),
           (12,3,4.8,6,.93),(-7,16,5,4,.69),(8.4,21,6,5,.93),
           (0,-12,7.9,2.8,2.11), (6,-13,4.1,4,1.43),(-13,-4,7,6,.77)]
    for cx,cz,a,b,rise in forms:
        win=region(cx,cz,a+1,b+1)
        X,Z=coords(win)
        t=((X-cx)/a)**2+((Z-cz)/b)**2
        h[win]+=rise*fade(1.-t)*(.92+.19*ripple[win])
    rim=np.sqrt((x/3.9)**2+((z+5.9)/3.1)**2)
    arc=fade((-z-3.35+.4*fold)/1.8)*fade((rim-.68)*3.8)*fade((1.65-rim)*2)
    h+=arc*(.64+.25*ripple+.2*fold)
    mat[(arc>.56)&(ripple<.37)]=DRIFT
    floor=(x>=-2.9)&(x<2.9)&(z>=-7.5)&(z<-3.7)
    # The loose bank and scooped snow are outside the animal's footing.
    windbanks(h,mat,rare)
    for cx,cz,rise,a,b in [(-3.4,-3.65,.46,.82,.56),(-2.82,-3.14,.29,.51,.74),
                             (2.53,-3.49,.39,.62,.54),(2.98,-2.63,.26,.73,.51),
                             (3.38,-3.55,.48,.61,.78),(-2.17,-2.59,.19,.36,.45)]:
        win=region(cx,cz,a+.1,b+.1)
        X,Z=coords(win)
        t=((X-cx)/a)**2+((Z-cz)/b)**2
        h[win]+=rise*fade(1.-t)
        mat[win][t<.55]=DRIFT
    h[floor]=LEVEL*.1
    mat[floor]=SNOW
    top=np.rint(h*10).astype('<i2')
    tracks(top,mat,zone)
    width=np.maximum(abs(x),abs(z))
    # Fade into the selected site's own 10 cm columns, keeping its edge intact.
    coverage=np.rint(255*fade((58-width+bulk*.76)/20)).astype('u1')
    coverage[width>58]=0
    # Keep trees on the banks rather than in the western trail or at a
    # landing. RIDGE covers rock and forest, LANE is the through route.
    zone[zone==LANE]=APRON
    bank=(((z>24)&(z<41)&(abs(x)>6.8)&(abs(x)<18.8))|
          ((x< -32.5)&(x> -44)&(gap>2.45)&(gap<5.25)))
    zone[bank&(mat==SNOW)&(steep<.48)]=RIDGE
    zone[(gap<2.45)&(mat==SNOW)&(width<53)]=LANE
    zone[(zone==RIDGE)&(top<60)&(~bank|(steep>=.48)|(mat!=SNOW))]=APRON
    assert top.min()>0 and top.max()<2000
    return top,mat,zone,coverage
