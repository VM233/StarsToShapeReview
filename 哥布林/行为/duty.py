"""Six jobs on the watch and the leather worker's free hand. Art space in 5 cm."""
import numpy as np
from motion import Pose, hold, ramp, curve, rotate, vec


def shield(r,heavy):
    """Watch the gap over the actual shield. A low pavise has its bottom on the ground."""
    p = Pose(r,60)
    t = p.t
    guard = hold(t,1,17,42,60)
    look = hold(t,0,8,47,60)
    drive = hold(t,5,21,39,56)
    nip = hold(t,11,16,17,23)
    search = hold(t,23,30,33,44)
    p.shift('Body',-1.2*guard,(-.5 if heavy else 1.3)*guard,-(3.85 if heavy else 3.4)*guard)
    p.legs(spread=(.08 if heavy else .5)*guard)
    p.turn('Head',-5*look,6*look,9*look+12*search)
    p.turn('Torso',(13 if heavy else 4)*guard,0,(21 if heavy else 7)*guard)
    p.ears(4*look,-6*search,9*guard)
    p.lids(hold(t,14,15,16,18),10*drive)
    p.turn('Tabard',-35*guard)
    # Keep the other weapon clear of the ground, along the outside of the other knee.
    p.turn('ArmLeft',-14*guard,-12*guard)
    p.turn('ForearmLeft',-36*guard)
    p.turn('HandLeft',24*guard)
    name = 'HandRight'
    point = r.pivots[p.j[name]]
    x,y,z = (-10.3,-11.3,13) if heavy else (-8,-10,16)
    goal = point + guard[:,None] * ([x,y,z]-point) + vec(0,-.28*drive,(3.5 if heavy else 1)*nip)
    p.limb(('ArmRight','ForearmRight',name),goal,vec(-1,.18*guard,-.76*guard),
           rotate(0,0,78*guard))
    return p.m


def spear(r):
    p = Pose(r,60)
    t = p.t
    warn = hold(t,0,16,41,60)
    brace = hold(t,5,18,37,57)
    glance = hold(t,15,26,32,47)
    p.settle(2.3*brace,1.6*brace)
    p.turn('Torso',3*brace,0,-9*warn)
    p.turn('Head',-4*brace,3*warn,21*glance)
    p.ears(8*warn,-6*glance)
    p.lids(hold(t,11,13,14,16),9*brace)
    p.turn('ArmLeft',-23*warn,-5*warn)
    p.turn('ForearmLeft',-6*brace)
    p.turn('HandLeft',23*warn,-72*warn,8*warn)
    # Open free hand held up, rather than the forward thrust in Attack.
    p.turn('ArmRight',-37*warn,10*warn)
    p.turn('ForearmRight',-71*warn)
    p.turn('HandRight',-14*warn,0,14*warn)
    return p.m


def peek(r):
    p = Pose(r,54)
    t = p.t
    hide = hold(t,0,9,42,54)
    lean = hold(t,7,19,29,44)
    eye = hold(t,3,13,33,48)
    p.shift('Body',2.4*lean,.6*hide,-2.05*hide+.48*lean)
    p.legs(spread=.36*hide)
    p.turn('Tabard',-16*hide)
    p.turn('Torso',5*hide,15*lean,7*lean)
    p.turn('Head',-8*hide,-4*eye,24*eye)
    p.ears(6*eye,10*lean,17*hide,13*hide)
    p.lids(hold(t,33,35,36,38))
    for side,sign in [('Right',-1),('Left',1)]:
        p.turn('Arm'+side,-31*hide,-sign*14*hide)
        p.turn('Forearm'+side,-23*hide)
        p.turn('Hand'+side,23*hide)
    return p.m


def sight(r):
    p = Pose(r,64)
    t = p.t
    down = hold(t,0,15,40,62)
    side = curve(t,(0,0),(13,24),(23,21),(42,-27),(49,-26),(64,0))
    p.settle(1.2*down,.025*side)
    p.turn('Torso',6*down,0,.32*side)
    p.turn('Head',10*down,-.11*side,side)
    p.turn('ArmLeft',-6*down,-8*down)
    p.turn('HandLeft',-2*down,8*down)
    p.turn('ArmRight',-8*down)
    p.ears(4*down,side*.3)
    p.lids(hold(t,26,28,29,31),5*down)
    return p.m


def job(r):
    return {'Briar':('Peek',peek),'Yewbow':('Sight',sight),'Thorncap':('RaiseShield',lambda r:shield(r,False)),
            'Rootseer':('Tighten',worker),'Ashpike':('BarWay',spear),
            'Oakguard':('PlantShield',lambda r:shield(r,True))}[r.name]


# Position relative to the hide, centre of the right waist knot and the fixed end on the upright.
WRIST = np.array([8.5,-3.5,13.22])
# Turn out around the grip so the right ear also clears the hide during a full Idle.
WORK_AT = WRIST + rotate(z=28) @ np.array([-7.3,-8.2,-WRIST[2]])
WORK_YAW = -117


# Frame numbers are one-based in the viewer and in the sound sheet.
GRIP, PULL_END, WORK_END = 28, 50, 74


def tension(t):
    return hold(t,GRIP+1,40,42,PULL_END-1)


def cord(t):
    tug = tension(t)
    return vec(.93*tug,-1.42*tug,-.48*tug)


def worker(r):
    """Keep both feet behind the loose timber. Reach from below the right waist knot."""
    p = Pose(r,WORK_END-1)
    t = p.t
    see = hold(t,0,13,PULL_END+4,WORK_END-1)
    reach = hold(t,8,GRIP-1,PULL_END-1,WORK_END-8)
    tug = tension(t)
    lean = reach-.72*tug
    p.settle(.38*lean+.48*tug,-1.65*lean,-1.55*lean)
    p.turn('Torso',-5*lean,4*lean,10*see)
    p.turn('Head',3*see-7*tug,7*see,-61*see+5*tug)
    p.ears(4*tug,9*see,11*lean,12*see)
    p.lids(hold(t,36,38,39,42))
    p.turn('ArmLeft',-7*lean,-9*lean)
    p.turn('HandLeft',7*lean,16*lean,8*lean)
    grip = r.pivots[p.j['HandRight']]
    wrist = (WRIST+cord(t)-WORK_AT) @ rotate(z=WORK_YAW)*2
    goal = grip + (wrist-grip)*reach[:,None]
    p.limb(('ArmRight','ForearmRight','HandRight'),goal,vec(-1,.22*reach,-.73*reach),
           rotate(-90*reach,0,(-180-WORK_YAW)*reach))
    return p.m
