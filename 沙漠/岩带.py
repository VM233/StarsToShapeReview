"""赤沙盆地外围的节理、残台和沙舌。坐标为相对绿洲中心的米。"""
import base64, gzip, hashlib
import numpy as np
from 地貌 import noise, smooth, axes

# 岩层的走向在同一组断崖中保持一致。连续台缘侵蚀成平行的岩鳍，
# 沿断裂错开的短脊和孤塔止于冲积扇。长轴不是山脚的分布边界。
# (中心 x/z, 走向, 长半轴, 宽半轴, 残高, 岩层倾斜)
BEDS = [
    # 拱门后面沿干河谷向东北延伸，主脊和副脊之间留出透景的垭口
    (66,-96,-.62,64,16,23,.15), (114,-107,-.41,43,13,34,-.08),
    (146,-69,-.46,62,18,19,.18), (202,-122,-.38,83,28,48,.04),
    (246,-119,-.49,55,16,36,.06), (264,-173,-.57,34,13,28,-.13),
    (210,-42,-.49,77,13,31,.15), (170,-18,-.46,27,11,16,.1),
    # 风口孤峰，远处沿层面剥离的高台与岩墙
    (-23,-133,-.47,31,18,37,-.26), (-58,-105,-.55,15,6,21,-.14),
    (-85,-157,-.69,17,10,15,.12), (-7,-176,-.55,63,13,22,-.12),
    (-104,-247,-.46,114,35,58,.13), (-30,-273,-.47,79,46,74,-.09),
    (57,-294,-.61,65,27,52,-.19), (-141,-199,-.52,65,10,36,.14),
    (-243,-195,-.47,41,29,45,-.21), (-205,-224,-.39,59,11,28,-.09),
    (-107,-326,-.59,57,24,30,-.04), (132,-333,-.49,46,10,28,.19),
    # 风积沙里露出几道岩背，西侧与南侧留成开阔沙海
    (-151,-36,-.44,59,12,27,.21), (-132,-62,-.54,42,6,16,.1),
    (-188,12,-.49,31,10,35,-.24), (-163,24,-.57,13,6,16,-.26),
    (-224,64,-.61,20,16,12,.02), (-288,132,-.33,102,29,47,-.12),
    (-353,139,-.31,69,22,54,-.15), (-294,178,-.26,55,13,30,.11),
    (-129,228,-.34,41,11,19,.18), (-79,184,-.31,33,6,11,-.12),
    (25,145,-.25,45,11,23,.21), (86,148,-.3,23,9,35,-.2),
    (113,122,-.33,31,5,14,.16), (80,169,-.32,53,14,21,-.28),
    (159,95,-.37,17,8,11,.07), (257,75,-.16,80,36,42,-.04),
    (323,47,-.25,72,30,56,-.22), (311,121,-.28,48,12,23,-.1),
    # 远景仍是可以走近的同一套地层
    (-356,-45,-.74,137,32,58,.06), (-407,-76,-.72,67,18,39,.2),
    (-306,-128,-.71,56,19,27,.17), (-448,106,-.62,32,16,15,-.21),
    (-266,-365,-.62,90,33,38,-.21), (-229,-407,-.56,121,36,64,.13),
    (-47,-453,-.42,94,21,46,.11), (40,-468,-.37,69,15,29,-.13),
    (234,-388,-.52,139,33,61,-.12), (291,-363,-.41,72,29,56,.18),
    (340,-262,-.5,96,23,28,.09), (413,-219,-.42,62,37,59,-.13),
    (469,-111,-.37,61,13,32,.2), (418,-72,-.17,42,18,16,-.1),
    (420,163,-.11,53,24,36,-.14), (315,311,-.28,101,22,51,.02),
    (218,372,-.13,114,36,65,.12), (146,334,-.17,53,16,47,.21),
    (50,390,-.18,92,20,28,-.13), (-80,396,-.33,66,28,43,.19),
    (-187,412,-.45,44,18,34,.18), (-288,352,-.45,116,26,53,-.14),
    (-316,313,-.37,84,17,25,-.21), (-417,313,-.31,44,19,16,.09),
]

def strip(start,end):
    z,x=np.mgrid[start:end,0:2401].astype('f')*.5-600
    broad=noise(x,z,.015,81)
    drift=noise(x,z,.047,82)
    fragment=noise(x,z,.155,83)
    grain=noise(x,z,.54,84)
    u=x+8.5*broad+3.2*drift+1.05*fragment+.31*grain
    v=z+7.2*noise(x,z,.021,85)+2.8*noise(x,z,.062,86)+.9*noise(x,z,.22,87)+.22*grain
    # 纵向裂隙割开较宽的台面，断崖脚下沉积坡宽于风化上缘。
    joint=np.abs(np.sin((v+.43*u+.6*drift)*.187+.6*broad))
    cross=np.abs(np.sin((.94*u-.37*v)*.087+drift*.16))
    cleft=smooth(.31,.025,joint)*smooth(-.12,.65,noise(x,z,.044,88))
    valley=smooth(.31,.04,cross)*smooth(-.16,.42,noise(x,z,.028,89))
    rock=np.zeros_like(x)
    for cx,cz,angle,length,width,height,dip in BEDS:
        reach=1.85*(abs(np.sin(angle))*length+width)+18
        if cz+reach<z[0,0] or cz-reach>z[-1,0]:continue
        span=1.85*(length+width)+18
        sl=np.s_[:,max(0,int(2*(cx+600-span))):min(2401,int(2*(cx+600+span))+1)]
        a,b=axes(u[sl],v[sl],cx,cz,length,width,angle)
        # Exposed bed corners retreat obliquely along the second joint set.
        edge=np.maximum(np.maximum(np.abs(a),np.abs(b)),.68*np.abs(a)+.65*np.abs(b))
        rim=edge+.13*drift[sl]+.044*fragment[sl]+.017*grain[sl]
        gully=.48*cleft[sl]+.38*valley[sl]
        wall=rim+gully
        shelf=(.18*smooth(1.98,.88,rim+.32*gully)+.1*smooth(1.2,.96,rim+.6*gully)
               +.32*smooth(1.01,.83,wall)+.31*smooth(.82,.66,wall)+.09*smooth(.69,.33,wall))
        cap=height*(1+dip*a-.058*b+.052*drift[sl])*(1-.48*valley[sl]-.25*cleft[sl])
        rock[sl]=np.maximum(rock[sl],shelf*cap)
    cut=smooth(.25,3.8,rock)
    rock+=cut*(.94*fragment+.26*grain+.41*np.sin(.98*rock+1.9*broad))
    # Wind-driven sand continues through the open passages. The downwind
    # slipface is short, and only the taller fragments pierce the sand.
    flow=.104*(x+.29*z+5.8*broad+1.6*drift)+1.1*np.sin(.072*z+broad*.56)
    wave=np.remainder(flow/(2*np.pi),1)
    slip=np.minimum(wave/.75,(1-wave)/.25)
    blanket=slip**1.8*smooth(-.53,.69,noise(x,z,.018,90))*(3.6+1.52*drift)
    distance=np.hypot(x*.99,z)
    # Treat the exposed 180 m study as a basin, with buried bedrock
    # under its existing dunes. Let the irregular fringe climb across
    # the edge so that the cliffs are not cut along a page or tile.
    apron=(np.abs(x)**6+np.abs(z)**6)**(1/6)
    fade=smooth(83,138,apron+3.4*drift+2.7*broad)*smooth(582,485,distance+14*broad)
    h=np.maximum(rock,blanket)*fade
    # The same sedimentary layers cross neighbouring joints. Lighter
    # sandstone lenses die away before they form stripes around a mesa.
    weather=fragment+.43*grain
    lens=noise(x,z,.064,91)+.32*weather
    bed=h-.037*x+.022*z+1.7*broad+.64*drift+.28*weather
    pale=(np.abs(bed-12.05)<1.05*lens)|(np.abs(bed-18.83)<.87*(-lens+.14))
    pale|=(np.abs(bed-35.6)<1.26*lens)|(np.abs(bed-50.3)<1.9*(-lens))
    # A pale seam on a steep face would project over its entire height.
    # Keep outcrops on exposed shelves. Gravel forms in fan-shaped drifts
    # on the windward toe rather than tracing a ring around every cliff.
    slope=np.hypot(*np.gradient(h,.5))
    pale|=((h<3+.72*weather)&(lens+.42*broad>.15))|((h>24)&(lens+.68*broad>.92))
    pale&=slope<1.0+.44*drift
    exposed=(rock>blanket+.15)&(h>1.68+1.21*broad+.54*weather)
    fan=(h<3.35-.65*lens)&(drift+.74*broad+.48*fragment>.35)&(slope<.55)
    family=np.where(exposed,np.where(fan,1,np.where(pale,2,3)),0)
    lift=np.rint(h*100).astype('<u2')
    assert np.all(lift<16384)
    return np.where(lift,lift|(family<<14),0).astype('<u2')

def publish_beds(folder):
    # Read a one-sample halo for the physical slope at strip boundaries.
    raw=b''.join(strip(i-1,min(2401,i+100)+1)[1:-1].tobytes() for i in range(0,2401,100))
    packed=base64.b64encode(gzip.compress(raw,compresslevel=6,mtime=0))
    assert len(packed)<8*1024**2 and len(raw)==2*2401**2
    file='层岩地貌.txt'
    (folder/file).write_bytes(packed)
    return dict(file=file,digest=hashlib.sha256(packed).hexdigest(),bytes=len(raw),
                materials=[1,4,2,3],zones=[1,3,2,2])
