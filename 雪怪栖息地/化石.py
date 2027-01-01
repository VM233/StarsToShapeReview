"""埋入雪谷的角兽遗骸，单位米，完整形体按 10 厘米格取样。"""
from math import cos,sin,sqrt
import numpy as np
from 立体 import BONE, TOOTH, EDGE, DARK, X0, Z0


def fracture(g,root,tip,seed,outer=BONE):
    # A broken end has a sloping edge, a lip of pale cortical bone and a
    # recessed core. Stop the intact shaft before the break. A round end
    # cap here would close the recess again.
    x,y,z,r=tip
    a,b,c,t=root
    length=sqrt((x-a)**2+(y-b)**2+(z-c)**2)
    dx,dy,dz=(x-a)/length,(y-b)/length,(z-c)/length
    axis=sqrt(dx*dx+dz*dz)
    assert axis>.01 and length>t
    phase=seed*2.7
    def section(X,Y,Z):
        u=(X*dz-Z*dx)/axis
        v=(X*dx*dy+Z*dz*dy)/axis-Y*axis
        along=X*dx+Y*dy+Z*dz
        radius=r+(t-r)*np.clip(-along/length,0,1)
        u,v=u/radius,v/radius
        rim=r*(.49*u*cos(phase)+.51*v*sin(phase)+.29*np.sin(4*u+phase)+
               .18*np.cos(7*v-3*u)+.11*np.sin(11*u-6*v))
        rho=(u*1.06)**2+(.94*v)**2
        # Different fracture planes expose very different amounts of marrow.
        cavity=(u-.08-.11*v)**2+(v*(1.45+.32*cos(phase))+.045)**2
        cut=rim+.57*r*(u*sin(phase)-v*cos(phase))-along
        solid=(along>=-length-.18*t)&(rho<1)&(cut>=0)
        return solid,cut,cavity
    def wall(X,Y,Z):
        solid,cut,core=section(X,Y,Z)
        return solid&((core>.34)|(cut>r*.84))
    def inside(X,Y,Z):
        solid,cut,core=section(X,Y,Z)
        return solid&(core<.49)&(cut>.37*r)&((core>.34)|(cut>.84*r))
    def edge(X,Y,Z):
        solid,cut,core=section(X,Y,Z)
        return solid&(core>.34)&(core<.78)&(cut<.16*r)
    radius=max(t,r)*1.85
    bounds=(abs(a-x)+radius,abs(b-y)+radius,abs(c-z)+radius)
    for material,fn in [(outer,wall),(DARK,inside),(TOOTH if outer==BONE else BONE,edge)]:
        g.shape((x,y,z),bounds,material,fn)


def skeleton(g):
    skull(g)
    # Preserve the face and the recesses in the finished grid. The neck
    # is allowed to meet only the back of the cranium.
    head=g.cells[-150-Z0:50-Z0,-260-X0:-40-X0]
    front=g.z[-150-Z0:50-Z0,:,None]>-9.4
    protected=(head==DARK)|(head==TOOTH)|(front&((head==BONE)|(head==EDGE)))
    original=head[protected]
    ribcage(g)
    assert np.array_equal(original,head[protected]), '颈椎或肋骨穿过了角颅正面、眼窝或獠牙'


def skull(g):
    # The left cheek has sunk. The long horn is raised from the bank,
    # turning towards the viewer. The right horn snapped near its base.
    yaw=.624
    c,s=cos(yaw),sin(yaw)
    def p(u,y,v):
        return (-13.54+u*c+v*s, y+.123*u+.08, -7.85-u*s+v*c)
    def blob(xyz,sz,material=BONE,turn=0,roll=0,**kw):
        g.lobe(p(*xyz),sz,material,yaw+turn,roll=roll+.123,**kw)
    def line(points,material=BONE,**kw):
        g.branch([(*p(u,y,v),r) for u,y,v,r in points],material,**kw)

    # High narrow sagittal ridge and a recessed nasal bridge. The jaw is
    # offset as a separate bone, sunk deeper on the snowward side.
    blob((0,3.84,-.84),(4.09,3.86,3.51),power=2.68,pitch=-.11)
    blob((0,5.76,.14),(3.9,2.35,2.66),pitch=-.16,power=2.61)
    blob((0,5.31,3.01),(1.91,1.77,3.46),pitch=-.45,power=2.44)
    # The upper jaw tapers along the tooth row. Its front is cut on
    # paired planes with a missing piece above the lost left incisor.
    def maxilla(x,y,z):
        u,v=x*c-z*s,x*s+z*c
        level=y-.123*u+.13*v
        chip=np.clip(1-abs(u+.88+.29*level)/.46,0,1)
        reach=1.89-.49*abs(u)-.34*chip
        return ((abs(u)<2.17-.18*v-.14*level)&(v<reach)&(v> -1.76)&
                (level<1.17-.41*v-.23*abs(u))&(level>-.92+.28*chip))
    g.shape(p(0,3.39,5.53),(3.45,2.62,3.45),BONE,maxilla)
    blob((0,2.04,4.09),(2.02,.87,2.63),DARK,pitch=-.16)
    blob((.23,.31,3.47),(2.46,1.03,3.46),EDGE,power=2.8)
    blob((.26,.67,6.05),(1.92,.56,1.32),BONE,turn=-.11)
    line([(0,5.4,5.77,.35),(0,7.24,2.37,.59),(-.04,8.27,.69,.73),
          (.02,8.82,-.61,.56),(.11,9.65,-2.38,.18)],EDGE,vertical=.79)

    for k in (-1,1):
        blob((k*3.19,3.41,1.46),(1.46,2.53,2.02),pitch=-.18)
        line([(k*3.26,5.86,-.62,1.13),(k*4.44,3.73,1.07,.86),
              (k*3.58,2.64,2.91,.59),(k*1.97,3.14,5.51,.63)],EDGE)
        line([(k*3.64,3.47,1.72,.71),(k*3.24,.86,2.25,.79),
              (k*2.37+.23,.44,4.72,.53),(k*1.31+.25,.76,6.68,.41)])
        blob((k*3.24,6.41,.52),(1.79,1.34,2.33),EDGE,turn=.19*k,pitch=-.1,roll=.24*k)
        # Broad horn bases carry tapering growth flanges. The two surviving
        # lengths end in different silhouettes even when seen head-on.
        points=[(k*2.85,6.52,-.29,1.48),(k*4.39,6.95,.11,1.29),
                (k*5.91,7.62,.37,1.08),(k*7.33,8.5,.48,.91)]
        if k<0:
            points.extend([(-8.46,9.73,.26,.77),(-9.14,11.31,-.51,.62),
                           (-9.26,12.85,-1.92,.48),(-8.77,14.12,-3.47,.28),
                           (-8.02,14.96,-4.87,.057)])
        line(points,EDGE)
        if k>0:
            fracture(g,(*p(*points[-1][:3]),points[-1][3]),(*p(8.55,10.11,.23),.84),13,EDGE)
        for u,h,v,r in [(4.29,6.93,.08,1.39),(5.19,7.25,.25,1.28),(6.27,7.87,.39,1.13),
                        (7.29,8.51,.44,.965)]:
            blob((u*k,h,v),(.32,r*1.06,r),BONE,turn=-k*.17,roll=-k*.74)
        if k<0:
            blob((-8.39,9.72,.26),(.41,.9,.89),BONE,turn=-.14,roll=1.24)

    # Carve the apertures after the skull plates are united. The nasal opening
    # has a high broken septum. Deep sockets remain hollow under the brows.
    blob((.15,1.83,6.13),(3.16,.63,2.68),0,pitch=-.042,power=2.81)
    blob((0,4.55,5.17),(1.11,1.45,.97),DARK,pitch=-.36)
    def nostrils(x,y,z):
        u,v=x*c-z*s,x*s+z*c
        level=y-.123*u+.09*v
        outline=1.26-.23*level-.19*abs(level+.08)
        return ((abs(u)<outline)&(level> -1.21+.21*abs(u-.25))&
                (level<1.77-.57*abs(u))&(v> -1.89+.51*u*u+.09*level)&(v<2.02))
    g.shape(p(0,4.04,6.64),(3.18,2.34,3.18),0,nostrils)
    line([(-.05,2.44,6.61,.21),(.04,3.45,6.48,.18),(.06,3.94,6.07,.096)],EDGE)
    for k in (-1,1):
        blob((k*2.48,4.87,.92),(1.46,1.43,1.57),DARK,turn=k*.31,roll=k*.37)
        blob((k*3.04,4.7,3.23),(1.62,1.17,2.99),0,turn=k*.31,pitch=-.12,
             roll=k*.4,power=2.85)
        blob((k*4.12,2.76,.58),(2.06,.81,1.15),0,turn=k*.13)
        line([(k*1.08,5.66,4.32,.4),(k*2.17,6.12,3.53,.58),
              (k*3.7,6.81,2.32,.64),(k*5.21,7.5,1.82,.144)],BONE,vertical=.78)
        line([(k*1.45,5.32,5.54,.275),(k*1.69,4.02,6.19,.34),
              (k*1.91,3.01,6.45,.32)],BONE)
        # One canine is a splinter, the other hooks clear of the ground.
        fang=[(k*1.93,3.28,5.91,.645),(k*2.42,2.61,6.45,.524)]
        if k>0:
            fang.extend([(2.78,1.65,7.14,.417),(2.95,.94,8.12,.33),
                         (2.98,.69,9.28,.19),(2.83,.86,10.1,.056)])
        line(fang,TOOTH)
        if k<0:
            fracture(g,(*p(*fang[-1][:3]),fang[-1][3]),(*p(-2.71,1.46,7.1),.413),8,TOOTH)
        for j in range(3):
            u=k*(.32+j*.56)
            if j==1 and k<0:continue
            line([(u,2.85,6.89-.11*j,.26),(u+.08*k,2.12-.115*j,7.03-.12*j,.143)],TOOTH)
        for j in range(3):
            line([(.19+k*(.32+j*.54),.86,6.94-.18*j,.24),
                  (.19+k*(.3+j*.62),1.42+.21*cos(j+k),7.11-.13*j,.081)],TOOTH)


def ribcage(g):
    # The neck leaves the occiput behind the cheek. The first four
    # stations turn toward the shoulder and carry no thoracic ribs.
    stations=[
        (-13.28,4.18,-11.04),(-11.34,4.85,-11.92),(-9.18,5.87,-11.41),
        (-7.03,7.11,-9.79),(-5.19,8.32,-7.98),(-3.42,9.29,-7.01),
        (-1.23,9.49,-6.63),(1.17,9.24,-6.44),(3.51,8.84,-6.26),
        (5.85,8.12,-6.31),(7.96,7.37,-6.64),(10.12,6.43,-7.25),
        (12.13,5.43,-8.07),(13.92,4.07,-9.14),(15.5,2.79,-10.02),
        (17.24,1.53,-10.62),(19.13,.68,-10.98),(20.67,.04,-11.32)]
    g.branch([(*p,.69 if i<12 else .55) for i,p in enumerate(stations)],EDGE)
    # The shoulder has heaved up. Opposite ribs end at different depths
    # in the snow and the remaining three at the tail sweep into one bank.
    front_breaks={5:4,7:3,8:4,11:4}
    rear_breaks={4:3,10:3}
    spurs=(.48,.74,.63,1.05,2.48,3.97,3.47,2.41,.91,1.76,1.48,1.02,
           .82,1.11,.85,.68,.58,.41)
    for j,(x,y,z) in enumerate(stations):
        r=1. if j<11 else 1.-(j-10)*.058
        g.lobe((x,y,z),(1.04*r,1.05*r,1.26*r),BONE,-.18*cos(.4*j),2.84,roll=.14*cos(j*.22))
        g.lobe((x-.31,y+.33,z),(.63*r,1.12*r,1.63*r),EDGE,.02,2.8)
        height=spurs[j]
        drift=.5+.47*sin(j*.52+.1)
        g.branch([(x,y+.72*r,z,.64*r),
                  (x+.22,y+(1+.54*height)*r,z-.24,.46*r),
                  (x+.61*drift*height+.46,y+(1+height)*r,z-.39-.25*drift,.125*r)],BONE)
        if 4<=j<=7:
            g.lobe((x-.17,y+1.15,z),(.44,1.18,.82),EDGE,.28,2.69,pitch=-.29,roll=.4)
        if j<4 or j>=14:continue
        width=4.12+2.88*sin((j-2)*.279)
        for sign in (-1,1):
            # One exposed seat at the shoulder corresponds to the fallen rib.
            if sign==1 and j==6:continue
            side=sign*(width+.48*cos(2.34*j+sign*.66))
            wind=.34 if j==4 else .29*(j-6)+.47*sin(j*1.29+sign)
            sag=.58*cos(1.74*j+sign)
            rake=.62*sin(j*.67-.98)
            arm=[(x,y+.01,z+sign*.74,.86*r),
                 (x+.08*wind,y-.38+sag*.27,z+side*.39,.73*r),
                 (x+.32*wind,y*.81+sag*.62,z+side*.76,.64*r),
                 (x+.67*wind,y*.62+sag,z+side*.963,.565*r),
                 (x+wind*.93,y*.35+sag*.58,z+side*1.027+rake,.48*r),
                 (x+wind*1.18,y*.11,z+side*.955+rake,.411*r),
                 (x+wind*1.37,-.77,z+side*.81+rake,.29*r)]
            broken=(front_breaks if sign>0 else rear_breaks).get(j)
            if broken:
                arm=arm[:broken]
                g.branch(arm[:-1],BONE)
                fracture(g,arm[-2],arm[-1],j*sign)
            else:
                g.branch(arm,BONE)
            root=arm[1]
            g.lobe(root[:3],(.72*r,.69*r,.95*r),EDGE,-.1,2.2,sign*-.24)
            if len(arm)>=5:
                # Offset the outer rim of an intact rib from its centreline.
                ridge=[(a-.27*r,b+.12,c+sign*.29,.27*r) for a,b,c,_ in arm[2:5]]
                g.branch(ridge,EDGE)

    # The cast-off bones lie along the direction of collapse. One hollow
    # end points back at the broken rib above it, embedded at the other end.
    fallen=[(7.96,-.51,-.34,.5),(7.74,.62,.89,.55),
            (8.17,1.19,2.09,.57),(9.12,1.34,3.43,.53),(10.64,.78,4.44,.4)]
    g.branch(fallen[:-1],BONE)
    fracture(g,fallen[-2],fallen[-1],6)
    fallen=[(-8.27,-.6,.52,.46),(-7.4,.67,1.38,.44),(-6.53,1.13,1.75,.435),
            (-5.46,1.32,2.27,.37)]
    g.branch(fallen[:-1],EDGE)
    fracture(g,fallen[-2],fallen[-1],1)
    g.lobe((15.43,.35,-3.02),(3.7,.86,2.98),BONE,.71,2.7,pitch=-.28,roll=-.12)
    g.lobe((14.18,.88,-1.63),(3.48,.43,1.08),EDGE,.71,2.21,pitch=-.29,roll=-.082)
