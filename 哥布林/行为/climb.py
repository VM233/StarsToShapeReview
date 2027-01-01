"""Climb the four existing pockets in the sloping trunk and clear the lip of the deck."""
import numpy as np
from motion import Pose, vec, ramp, hold, rotate

# World cells, local to the perch. XY marks the ankle projection; Z is the sole plane.
BASE = np.array([-9.5,-23.0,0.])
STEPS = np.array([[-11.1,-18.35,4],[-7.9,-16.78,8],[-10,-15.56,12],
                  [-7.2,-13.64,16],[-9.6,-10.7,21],[-5.6,-8.7,21],
                  [-8.3,-5,21],[-3.2,-3.1,21],[-7.2,-3.1,21]])
TOP = STEPS[-2:].mean(axis=0)
MARKS = np.arange(len(STEPS))*17+27


def go(r):
    p = Pose(r,int(MARKS[-1])+12)
    t = p.t
    brace = hold(t,0,12,MARKS[5],MARKS[6]+9)
    climb = hold(t,10,25,MARKS[4],MARKS[5]+10)
    get_high = hold(t,0,9,MARKS[2]+6,MARKS[3]+5)
    # Put the bow on the outside of the log, turn the arrow up alongside the free forearm.
    p.turn('Torso',-12*climb-9*get_high,0,0)
    p.turn('Head',-15*get_high+5*climb,3*brace,6*brace)
    p.ears(0,5*climb,12*brace,20*brace)
    p.lids(hold(t,22,24,25,27)+hold(t,92,94,95,97))
    p.turn('ArmLeft',12*climb,-8*brace)
    p.turn('ForearmLeft',0,0,54*brace)
    p.turn('HandLeft',0,9*brace,0)
    crest = hold(t,66,84,101,119)
    p.turn('ArmRight',-9*climb,9*brace+27*crest,-48*crest)
    p.turn('ForearmRight',-24*climb-84*crest)
    p.turn('HandRight',-10*climb,0,-79*brace)
    p.turn('Tabard',44*climb)
    feet = np.tile(BASE,(2,len(t),1))
    feet[0,:,0] -= 2
    feet[1,:,0] += 2
    for i,(goal,mark) in enumerate(zip(STEPS,MARKS)):
        a = feet[i%2]
        start = a[-1].copy()
        u = (t-(mark-17))/17
        if i<6:
            # Pull the toe back out of the pocket before raising it. Bring it forward above the lip.
            away = hold(u,0,.22,.56,.95)
            offset = (goal-start)*vec(ramp(u,.26,.8),ramp(u,.65,1),ramp(u,.11,.71))
            offset[:,1] -= (1.45 if i else .25)*away
            offset[:,2] += .55*hold(u,.19,.61,.71,1.)
        else:
            offset = (goal-start)*ramp(u,0,1)[:,None]
            offset[:,2] += .89*np.sin(ramp(u,0,1)*np.pi)
        a += offset
    root = feet.mean(0)
    root[:,1] -= .55*climb
    # A short leg can only rise as far as its still-planted ankle allows. Load the new foot
    # after contact. Do not stretch either link to arrive at an authored hip height.
    z = []
    stance = {}
    for i,side in enumerate(('Left','Right')):
        hip = r.pivots[p.j[side+'Upper']]
        ankle = r.pivots[p.j[side+'Foot']]
        delta = (feet[i,:,:2]-root[:,:2])*(-2)-hip[:2]
        radius = sum(np.linalg.norm(r.bind[p.j[side+k],:3,3]) for k in ('Lower','Foot'))
        rise = np.sqrt(np.maximum(.01,(radius-.04)**2-(delta**2).sum(1)))
        z.append(feet[i,:,2]+(np.minimum(9,rise)+ankle[2]-hip[2])*.5)
    root[:,2] = np.minimum(*z)
    for i,side in enumerate(('Left','Right')):
        stance[side] = ((feet[i]-root)*[-2,-2,2]+[0,0,3],np.eye(3))
    p.legs(stance,1.9*climb)
    p.shift('Root',*((root-BASE)*[-2,-2,2]).T)
    return p.m


def high_shot(r):
    """Keep both feet on the 2.1 m deck. Incline around the torso pivot in the aiming plane."""
    v=r.original['Attack'].copy()
    shoulder=r.j['Torso']
    parent=r.world(v)[:,r.p[shoulder],:3,:3]
    pitch=26*hold(np.arange(len(v)),0,10,17,33)
    v[:,shoulder,:3,:3]=parent.swapaxes(-2,-1)@rotate(pitch)@parent@v[:,shoulder,:3,:3]
    # The source returns Arrow to the quiver after F17. Finish the independent flight first.
    w=r.world(v)
    j=r.j['Arrow']
    release=w[16,j]
    direction=(release@r.inv[j])[:3,:3]@np.array([0.,-2.,0.])
    for frame,travel in enumerate((8.,16.,22.7,22.7,22.7),17):
        at=release.copy()
        at[:3,3]+=direction*travel
        v[frame,j]=np.linalg.inv(w[frame,r.p[j]])@at
    return v


def clips(r):
    up = go(r)
    down = up[::-1].copy()
    down[:,0,:3,3] -= up[-1,0,:3,3]
    # Eyes follow the destination when descending. Preserve the same contact solutions.
    t = np.arange(len(down))
    g = hold(t,0,18,77,98)
    down[:,r.j['Head'],:3,:3] = down[:,r.j['Head'],:3,:3] @ rotate(19*g,-3*g,12*g)
    turn = face_road(r)
    back = turn[::-1].copy()
    back[:,0,:3,:3] = rotate(z=180) @ back[:,0,:3,:3]
    return dict(ClimbUp=up,ClimbDown=down,FaceRoad=turn,FaceLadder=back,HighShot=high_shot(r))

TURN_MARKS = np.arange(7)*9+12


def face_road(r):
    """Turn on the boards in seven planted half-steps. The eyes and shoulders lead the feet."""
    p = Pose(r,int(TURN_MARKS[-1])+4)
    t = p.t
    theta = -180*ramp(t,2,TURN_MARKS[-1]+1)
    turn = hold(t,0,14,45,67)
    feet = {}
    sway = np.zeros(len(t))
    for i,side in enumerate(('Left','Right')):
        pivot = r.pivots[p.j[side+'Foot']]
        angle = np.zeros(len(t))
        lift = np.zeros(len(t))
        for mark in TURN_MARKS[i::2]:
            swing = ramp(t,mark-9,mark)
            angle += (theta[min(mark+5,len(t)-1)]-angle[-1])*swing
            lift += 1.4*np.sin(np.pi*swing)
        rot = rotate(z=angle-theta)
        feet[side] = (rot@pivot+vec(0,0,lift),rot)
        sway += lift*(2*i-1)
    p.shift('Body',.38*sway,0,-1.28*turn)
    p.legs(feet)
    p.turn('Root',0,0,theta)
    p.turn('Torso',2*turn,2*sway,-13*turn)
    p.turn('Head',4*turn,-3*sway,-24*turn)
    p.turn('ArmRight',-18*turn)
    p.turn('HandRight',0,0,-12*turn)
    p.turn('ArmLeft',-9*turn)
    p.turn('HandLeft',2*turn,4*turn)
    p.ears(4*turn,5*sway,0,38*hold(t,2,11,23,36))
    p.lids(hold(t,15,17,18,20))
    return p.m
