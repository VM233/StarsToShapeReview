"""按 10 cm 写入有符号格顶、材料索引、生境和岸边植被区。每列由同一函数决定。"""
import numpy as np
from math import sin,cos

N=1800
# 位置、半长轴、半短轴、高差、转角、峰脊曲率，沙脊迎风面长、背风面陡。
RIDGES=[
 (-71,-50,31,14,6.3,.20,.48),(-43,-54,33,19,8.8,.35,.55),(-13,-69,25,14,6.1,.23,.62),
 (-71,-17,34,18,7.9,-.34,.52),(-37,-21,31,16,7.3,-.37,.73),(-9,-36,21,9,4.5,-.53,.51),
 (-62,18,34,19,9.4,-.29,.77),(-36,11,21,9,3.3,-.38,.44),
 (-76,57,31,17,7.9,.28,.5),(-46,55,38,21,9.0,.2,.9),(-18,63,20,10,4,.08,.42),
 (-23,34,24,12,4.9,.56,.69),(4,43,21,11,4.7,.48,.51),(16,69,19,12,5,.1,.47),
 (60,64,30,13,5.6,-.3,.65),(72,9,21,14,4.6,-.45,.5)]
# 被侵蚀的残台和独立岩柱。岩柱依靠展开的下裙和侧面的次级山肩接回地面。
BLUFFS=[
 (39,-41,20,14,27,-.27),(30,-28,11,8,19,-.72),(52,-36,13,8,15,.65),
 (28,-37,9,11,23,.24),(47,-49,15,8,22,.47),(47,-20,7,5,10,.61),
 (19,-26,4.2,5.3,17,.1),(16,-23,3,3.5,9,.1),(24,-19,6.4,4.5,8.2,-.34),
 (4,-53,12,8,13,.61),(11,-56,6,5,18,.3),(-3,-49,4,5,8,.33),
 (68,-13,10,15,22,-.4),(62,-4,7,9,15,-.7),(59,3,4.6,4,8,.3),
 (66,44,6,8,7,.7),(62,50,4,5.5,5,.26),
 (21,17,7,4,3.8,-.6),(26,13,3.5,3,6.3,.34),
 (-58,-69,9,6,11,.3),(-48,-65,4,5,8,.3),
 (-6.4,-34.3,4.5,4.1,13.7,.62),(-9.5,-33.8,2.7,2.6,10.1,.21),
 (-3.4,-34.3,2.5,2.4,9,.39),(16.9,-20.1,4,3.6,12.2,.81)]
# The windward ends disappear inside the real moving dune profile.
# The stones continue below the sand rather than sitting on its crest.
VENTIFACTS=[
 (-34.7,-10.8,6.9,2.58,4.7,.32),(-31,-8,2.74,1.8,2.15,.26),
 (-41,24,7.6,2.66,5.42,-.47),(-35.8,21,3.1,1.3,3.1,-.34),
 (-14.3,-15.5,5.4,1.94,3.12,-.18),(-10.5,-14.2,2.34,1.1,1.48,-.08)]
GRID=np.random.default_rng(9901).uniform(-1,1,(512,512)).astype('f')
def noise(x,z,f,seed):
    u=x*f+seed*7.2
    v=z*f+seed*3.6
    i=np.floor(u).astype('i')
    j=np.floor(v).astype('i')
    a=(u-i).astype('f')
    b=(v-j).astype('f')
    a*=a*(3-2*a)
    b*=b*(3-2*b)
    lo=GRID[j&511,i&511]*(1-a)+GRID[j&511,(i+1)&511]*a
    hi=GRID[(j+1)&511,i&511]*(1-a)+GRID[(j+1)&511,(i+1)&511]*a
    return lo+(hi-lo)*b

def smooth(a,b,f):
    t=np.clip((f-a)/(b-a),0,1)
    return t*t*(3-2*t)

def axes(x,z,cx,cz,u,v,angle):
    a=x-cx
    b=z-cz
    return (a*cos(angle)+b*sin(angle))/u,(b*cos(angle)-a*sin(angle))/v

def strip(start):
    z,x=np.mgrid[start:start+100,:N].astype('f')*.1-89.95
    slow=noise(x,z,.037,3)
    wind=noise(x,z,.069,4)
    small=noise(x,z,.18,5)
    detail=noise(x,z,.64,6)
    grain=noise(x,z,1.25,8)
    px=x+2.65*wind+.64*small
    pz=z+2.4*noise(x,z,.083,7)+.5*noise(x,z,.21,9)
    base=2.55+slow*1.24+wind*.39+small*.14+detail*.043
    sand=np.zeros_like(x)
    for cx,cz,u,v,height,angle,bend in RIDGES:
        if abs(cz-z[50,0])>v*2+u+15:continue
        a,b=axes(x+.89*wind,z+.9*slow,cx,cz,u,v,angle)
        t=np.maximum(0,1-b*b)
        crest=a-bend*b*b+.059*np.sin(6*b+cx)+.024*wind
        # Broad convex windward slope, short slip face and two trailing horns.
        shoulder=np.clip(1+crest*.75,0,1)
        profile=np.where(crest<0,shoulder**1.46,np.maximum(0,1-crest*1.23))
        sand=np.maximum(sand,height*t**1.37*profile)
    blanket=base+sand+(.16*np.sin(.75*x+.36*z+.87*wind)+.04*small)*smooth(1,5,sand)
    rock=np.zeros_like(x)
    for cx,cz,u,v,height,angle in BLUFFS:
        if abs(cz-z[50,0])>max(u,v)*2+16:continue
        a,b=axes(px+.27*detail+.093*grain,pz+.23*detail,cx,cz,u,v,angle)
        rim=(np.abs(a)**2.65+np.abs(b)**2.65)**(1/2.65)+.049*small+.014*grain
        # Differential erosion at several horizons. Keep breaks in a bench
        # registered across adjoining towers and the apron beneath.
        level=(.20*smooth(1.9,.78,rim)+.19*smooth(1.03,.91,rim)
               +.24*smooth(.91,.76,rim)+.32*smooth(.72,.57,rim)+.05*smooth(.6,0,rim))
        rock=np.maximum(rock,level*height)
    for cx,cz,u,v,height,angle in VENTIFACTS:
        if abs(cz-z[50,0])>u+9:continue
        a,b=axes(x+.64*wind+.26*detail,z+.7*small+.12*grain,cx,cz,u,v,angle)
        rim=np.hypot(a,b)+.13*detail+.035*grain
        crown=height*(.74+.54*a-.18*b+.11*small)
        edge=.75*smooth(1,.66,rim)+.25*smooth(1.42,.57,rim)
        rock=np.maximum(rock,crown*edge)
    ledge=rock+base+smooth(0,1.1,rock)*(.5*small+.18*detail+.1*grain+slow*.81)
    ledge+=smooth(2,6,rock)*(.28*np.sin(ledge*1.6+wind)+.16*wind)
    table=np.maximum(blanket,ledge)
    high=(rock>1.35)&(ledge>blanket+.16)
    flank=high|((rock>.6)&(ledge>blanket-.12)&(small+grain*.46>-.12))
    # A former drainage from the saddle to the broad dry lake. The lowest
    # point here stays above the neighbouring spring's water table.
    offset=px-29.5-.62*pz-4.4*np.sin(.19*pz)
    cut=np.abs(offset)
    channel=smooth(6.9,1.1,cut)*smooth(-25,-9,z)*smooth(27,15,z)
    table-=channel*(.85+.35*slow)*smooth(5,1,rock)
    a,b=axes(px,pz,45,34,20,12.8,.46)
    lake=np.hypot(a,b)+.068*small+.024*detail
    basin=.42+.32*lake**2+.095*wind+.049*detail+.018*grain
    table+=(basin-table)*smooth(1.61,.87,lake)*(1-smooth(0,1.35,rock))
    # The wash leaves the saddle as a single stream. Below the mouth
    # older, diverging channels leave gravel bars between tongues of sand.
    split=smooth(-14,18,pz)
    left=np.abs(offset+split*(13+3*wind+2.6*np.sin(.22*pz))+1.4*small)
    right=np.abs(offset-split*(10-4*slow+2.1*np.sin(.31*pz+1))-.8*small)
    bars=np.maximum(smooth(7.6,2.2,left),smooth(6.1,1.9,right))
    fan=np.maximum(smooth(10,4,cut),bars)*smooth(-29,-12,pz)*smooth(35,21,pz)
    # Minor sheet wash reaches the salt flat from neighbouring spurs.
    foot=smooth(.015,.51,rock)*smooth(1.65,.18,rock)
    apron=smooth(1.78,1.02,lake+.13*wind+.09*small)*(.7+.45*slow-.26*b)
    gravel_load=np.maximum(np.maximum(fan,apron),.81*foot)
    gravel_load+=.19*small+.089*detail+.049*grain+.17*wind
    gravel=(gravel_load*smooth(1.08,.04,sand)>.42)&(rock<1.45)
    table+=gravel*(.075*detail+.046*grain)
    # Two overlapping lobes, an exposed bar and a shallow landing.
    a,b=axes(px,pz,-8,5,15,8,-.36)
    c,d=axes(px,pz,2,2,9.4,6.15,.36)
    distance=np.minimum(np.hypot(a,b),np.hypot(c,d))
    distance+=np.minimum(1,distance)*(.067*small+.017*detail)
    spring=-2.66+2.75*distance**1.62+.16*small+.041*detail
    influence=smooth(1.97,1.25,distance)
    table+=(np.minimum(2.27,spring)-table)*influence
    assert np.isfinite(table).all()
    top=np.rint(table*10).astype('<i2')
    biomes=np.where(gravel,3,1)
    surface=np.where(gravel,4,1)
    terrace=(flank|((rock>.21)&(small>.12)))&(distance>1.64)
    biomes[terrace]=2
    stratum=table-.037*x+.022*z+.45*wind+.24*small+.27*detail
    lens=noise(x,z,.095,29)+.38*small+.16*grain
    pale=np.abs(stratum-12.05)<.78*lens
    pale|=np.abs(stratum-18.83)<.51*(.21-lens)
    pale|=(rock<2.45)&(grain+small>-.48)|((stratum>27.7)&(lens>.16))
    surface[terrace]=np.where(pale[terrace],2,3)
    surface[(channel>.53)&(rock<.28)]=5
    margin=(lake<1.17+.061*grain)&(rock<.7)
    biomes[margin]=4
    surface[margin]=5
    surface[(lake+.16*wind+.086*detail+.049*grain<.79)&margin]=6
    oasis=distance<1.66+.13*detail
    biomes[oasis]=5
    # Keep the submerged material intact. On land, use separate contours
    # for grass drying out and for sand encroaching onto the bank. Shelter
    # varies in broad patches. The smaller, wind-stretched tufts break up
    # their margins without scattering independent single-cell speckles.
    wet=oasis&(top<0)
    surface[wet]=np.where(small[wet]>.04,9,10)
    bank=oasis&~wet
    shelter=noise(x+.39*wind,z+.24*small,.31,13)
    tuft=noise(.68*x+.22*z,1.24*z-.38*x,1.17,15)
    drift=noise(.57*x+.31*z,z-.28*x,.58,17)
    dry=smooth(1.03,1.56,distance)
    fertile=wind+.57*small+.33*detail+.27*shelter+.19*tuft
    toe=distance+.054*detail-.072*shelter-.038*tuft+.052*smooth(21,29,top)
    grass=bank&(toe<1.43)&(fertile>-.52+.47*dry)
    dune=distance+.093*drift+.052*grain+.083*small+.038*tuft
    exposed=(dune>1.575-.075*smooth(23,30,top))|((fertile<-.74)&(drift<-.17))
    surface[bank]=7
    surface[bank&exposed]=1
    surface[grass]=8
    # A sheltered palm bank, two sand tongues and an open landing. Use
    # the same corridors for dry sand and the actual planting domain.
    beach=np.abs(x+13.7-.57*(z-14)+.93*wind+.23*detail)
    inlet=np.abs(z+.24*x-3.2+.76*small+.31*detail)
    bar=np.abs(x+.48*z+4.4+.72*wind+.28*detail)
    shore=np.maximum(3.55*smooth(6,14,z)-beach,3.7*smooth(4,10,x)-inlet)
    shore=np.maximum(shore,2.91*smooth(1,-4,z)-bar)
    shore=np.maximum(shore,3.85-np.hypot(x+1.5+.43*wind,.68*(z-11.2)+.79*small))
    bare=shore+1.03*small+.65*drift+.68*shelter+.44*tuft+.27*grain>0
    clear=bank&(bare|((surface==1)&(drift<.43))|(fertile<-.77+.39*dry))
    surface[clear]=1
    biomes[clear]=1
    assert not np.any((top<0)&~oasis)
    # Lobes follow the dune field, bluffs and the dry lake separately.
    # Never clip a high formation against a square tile boundary.
    mask=np.zeros_like(x)
    for cx,cz,u,v,angle in [(-43,-31,41,52,.12),(-40,31,46,51,-.26),
                            (14,7,57,69,-.24),(30,-38,41,38,.25),
                            (59,-8,25,38,.24),(46,32,34,37,.54),(24,54,43,28,-.22)]:
        a,b=axes(px,pz,cx,cz,u,v,angle)
        mask=np.maximum(mask,smooth(1.035,.69,np.hypot(a,b)+.034*small))
    mask*=smooth(89,77,np.maximum(np.abs(x),np.abs(z)))
    assert np.all(mask[top<0]==1)
    return top,surface.astype('u1'),biomes.astype('u1'),np.rint(255*mask).astype('u1')

def sandstone_window(top,soil,biome,mask):
    # Upper and lower surfaces share the same folding and fractures.
    # Use the existing terrain as the floor. Where it rises through the
    # soffit the two solids meet, leaving no hidden faces at the roots.
    box=dict(x=760,z=491,width=368,height=288)
    x0,z0,w,h=box.values()
    sl=np.s_[z0:z0+h,x0:x0+w]
    z,x=np.mgrid[z0:z0+h,x0:x0+w].astype('f')*.1-89.95
    a,b=axes(x,z,5.45,-27.3,1,1,.529)
    broad=noise(x,z,.21,52)
    grain=noise(a,b,.82,53)
    seam=noise(x,z,.38,54)
    u=a+.43*broad+.19*seam
    v=b-.84*np.sin(.29*u+.7)+.5*broad+.15*grain
    # A rib has fallen from the windward shoulder. Its notch opens into
    # the span, leaving a narrow, higher strand in the rear bed.
    split=u-1.3+.48*v+.18*grain
    notch=smooth(3.5,.46,np.abs(split))*smooth(-1.2,1.15,v)
    width=2.65+.46*np.sin(u*.55)+.47*seam+.16*grain+.15*np.maximum(0,np.abs(u)-5)
    edge=1-(v/width)**2-1.22*notch
    foot=smooth(14.2,10.2,np.abs(u))
    section=np.sqrt(np.clip(edge,0,1))*foot
    crown=16.55+.13*u+1.13*np.cos(u*.51)+.98*seam+.29*grain
    crown-=2.4*smooth(1.6,.3,np.abs(split))+.65*notch
    ceiling=12.6-.078*(u-.8)**2-.16*u+.62*broad-.39*seam-.23*grain
    ceiling-=1.7*smooth(2.7,.28,np.abs(u+5+.53*v))
    seam_y=.63*crown+.37*ceiling
    peak=np.rint(10*((seam_y+(crown-seam_y)*section)*foot+2*(1-foot))).astype('<i2')
    low=np.rint(10*(seam_y+(ceiling-seam_y)*section)).astype('<i2')
    old=top[sl]
    rock=(section>0)&(peak>old)&(peak>low)
    gap=rock&(low>old)
    assert np.all(mask[sl][rock]==255) and np.all(old[rock]>0)
    payload=b''.join(np.where(gap,q,0).astype(q.dtype).tobytes() for q in (old,low,soil[sl],biome[sl]))
    old[rock]=peak[rock]
    pale=(np.abs(peak*.1-.037*x+.022*z-15.26)<.51+.41*seam)
    soil[sl][rock]=np.where(pale[rock],2,3)
    biome[sl][rock]=2
    assert len(payload)==6*w*h and np.count_nonzero(gap)>0
    return box,payload

def generate():
    assert len(RIDGES)+len(BLUFFS)+len(VENTIFACTS)<=48
    data=[strip(i) for i in range(0,N,100)]
    top,soil,biome,mask=(np.concatenate(v) for v in zip(*data))
    box,openings=sandstone_window(top,soil,biome,mask)
    dry=(biome==5)&(top>=0)
    assert np.all(np.isin(soil[dry],(1,7,8)))
    assert np.all(np.isin(soil[top<0],(9,10))) and np.all((soil!=7)|dry)
    assert np.all((soil!=8)|dry)
    for a in [soil,biome]:
        print('格数',np.bincount(a.flatten()).tolist())
    assert np.all(np.bincount(soil.flatten())[1:]>1000)
    print('水面',np.sum(top<0),'标高',top.min(),top.max())
    return top,soil,biome,mask,box,openings

def plants():
    # The existing catalogue has no cactus. Each arm shares a solid elbow
    # with the stem. Crown fruit and highlights are solid 10 cm cells.
    import json
    out=[]
    colors=[0x106764,0x157267,0x1e7e5f,0x238c6a,0x279974]
    for size,arms in [(36,[(-1,12,8,14),(1,18,7,12)]),(27,[(1,10,8,11)]),(13,[]),(7,[])]:
        cells={}
        def put(x,y,z,c):
            cells[x,y,z]=c
        def stalk(ox,y0,stop,r):
            for y in range(y0,stop):
                radius=r-(y==stop-1)
                if size<=13 and y in (0,1):radius-=1
                for x in range(-radius,radius+1):
                    for z in range(-radius,radius+1):
                        if x*x+z*z>radius*radius+1:continue
                        rank=(int(x%2==0)+int(z%2==0)+int(y>stop-4)+int(y==stop-1))
                        put(ox+x,y,z,colors[rank])
        stalk(0,0,size,3 if size==13 else 2)
        for sign,y,span,height in arms:
            for t in range(1,span+1):
                for v in range(-1,2):
                    for z in range(-1,2):put(sign*t,y+v+int(t==span),z,colors[(v+1)%3])
            stalk(sign*span,y,height+y,1)
        if size!=27:
            for x,z in [(0,0),(-1,0),(0,1),(1,0)]:
                put(x,size,z,0xffc64b if size<14 else 0xf75b46)
            put(0,size+1,0,0xffed90)
        out.append([[*p,c] for p,c in cells.items()])
    return json.dumps(out,separators=(',',':')).encode()

if __name__=='__main__': generate()
