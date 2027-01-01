"""Authoring curves. No baked actor scaling. IK lengths are measured from each actor's rest pivots."""
import numpy as np
from rig import matrix


def smooth(t):
    t = np.clip(t,0,1)
    return t*t*(3-2*t)


def ramp(t,a,b):
    return smooth((t-a)/(b-a))


def hold(t,a,b,c,d):
    return ramp(t,a,b) - ramp(t,c,d)


def curve(t, *keys):
    result = np.full(np.shape(t),keys[0][1],float)
    for (a,x),(b,y) in zip(keys,keys[1:]):
        result += ramp(t,a,b) * (y-x)
    return result


def vec(x,y,z):
    return np.stack(np.broadcast_arrays(x,y,z),-1)


def unit(v):
    return v / np.maximum(1.e-10, np.linalg.norm(v,axis=-1,keepdims=True))


def rotate(x=0,y=0,z=0):
    x,y,z = (np.deg2rad(v) for v in np.broadcast_arrays(x,y,z))
    a,b,c,d,e,f = np.cos(x),np.sin(x),np.cos(y),np.sin(y),np.cos(z),np.sin(z)
    return np.stack([vec(c*e,b*d*e-a*f,a*d*e+b*f),
                     vec(c*f,b*d*f+a*e,a*d*f-b*e),vec(-d,b*c,a*c)],-2)


def align(start, end):
    a,b = np.broadcast_arrays(unit(start),unit(end))
    axis = np.cross(a,b)
    dot = (a*b).sum(axis=-1,keepdims=True)
    if dot.min() <= -.999999:
        raise ValueError('opposed inverse kinematics axes')
    return matrix(np.concatenate([axis,1+dot],-1))


def approach(r):
    """A short approach with a real stop. The leading and closing half-steps total 1.2 metres."""
    p = Pose(r,56)
    t = p.t
    feet = np.zeros((2,len(t)))
    lift = feet.copy()
    for i,last in enumerate([12,22,32,42,52]):
        u = ramp(t,last-10,last)
        feet[i%2] += u*(6 if i in (0,4) else 12)
        lift[i%2] += 1.86*np.sin(np.pi*u)
    travel = feet.mean(0)
    phase = (feet[0]-feet[1])/6
    sway = (lift[1]-lift[0])*.27
    active = hold(t,0,11,43,56)
    p.shift('Body',sway,0,-.42*active-.47*phase**2)
    stance = {}
    for i,side in enumerate(('Left','Right')):
        anchor = r.pivots[p.j[side+'Foot']]
        stance[side] = (anchor+vec(0,travel-feet[i],lift[i]),np.eye(3))
    p.legs(stance)
    p.shift('Root',0,-travel,0)
    p.turn('Torso',2*active,1.3*sway,4*phase)
    p.turn('Head',-4*active,-2*sway,-5*phase-11*hold(t,3,12,18,32))
    p.turn('Tabard',-7*active+6*phase)
    p.ears(2*active,4*sway)
    p.lids(hold(t,30,32,33,35))
    p.turn('ArmLeft',4*phase-4*active)
    p.turn('ArmRight',-6*phase-5*active)
    p.turn('HandLeft',-4*phase)
    p.turn('HandRight',6*phase)
    return p.m


class Pose:
    def __init__(self, rig, last):
        self.r = rig
        self.t = np.arange(last+1,dtype=float)
        self.m = np.tile(rig.bind,(last+1,1,1,1))
        self.j = rig.j
        self.reach = {}

    def shift(self, joint, x=0,y=0,z=0):
        self.m[:,self.j[joint],:3,3] += vec(x,y,z)

    def turn(self, joint, x=0,y=0,z=0):
        v = self.m[:,self.j[joint],:3,:3]
        v[:] = v @ rotate(x,y,z)

    def ears(self, up, swivel=0, droop=0, behind=0):
        for side,sign in [('Right',-1),('Left',1)]:
            self.turn('Ear'+side,0,sign*(droop-up)-swivel,sign*behind)

    def lids(self, close, frown=0):
        for side,sign in [('Right',-1),('Left',1)]:
            self.shift('Eye'+side,0,1.26*close,0)
            self.shift('Brow'+side,0,0,-.43*close)
            self.turn('Brow'+side,0,-sign*frown,0)

    def limb(self, chain, target, pole, orientation):
        """Two rigid links, preserve an explicit elbow or knee pole and the world foot/hand frame."""
        r = self.r
        a,b,c = (self.j[k] for k in chain)
        upper, lower = r.bind[b,:3,3],r.bind[c,:3,3]
        h,k = np.linalg.norm(upper),np.linalg.norm(lower)
        w = r.world(self.m)
        start = w[:,a,:3,3]
        axis = unit(target-start)
        requested = np.linalg.norm(target-start,axis=1,keepdims=True)
        distance = np.clip(requested,abs(h-k)+.001,h+k-.001)
        self.reach[chain[-1]] = (requested-distance).ravel()
        elbow = unit(pole - (pole*axis).sum(axis=1,keepdims=True)*axis)
        u = (h*h-k*k+distance*distance)/(2*distance)
        mid = u*axis + np.sqrt(np.maximum(h*h-u*u,0))*elbow
        rotA,rotB = align(upper,mid),align(lower,distance*axis-mid)
        self.m[:,a,:3,:3] = w[:,r.p[a],:3,:3].swapaxes(-1,-2) @ rotA
        self.m[:,b,:3,:3] = rotA.swapaxes(-1,-2) @ rotB
        self.m[:,c,:3,:3] = rotB.swapaxes(-1,-2) @ orientation

    def legs(self, feet=None, spread=0):
        for side,sign in [('Left',1),('Right',-1)]:
            pt = self.r.pivots[self.j[side+'Foot']]
            pos,aim = feet[side] if feet else (pt,np.eye(3))
            self.limb([side+x for x in ('Upper','Lower','Foot')],pos,vec(sign*spread,-1,0),aim)

    def settle(self, down, sway=0, back=0):
        self.shift('Body',sway,back,-down)
        self.legs()


def common(r):
    out = {}
    # Sweep to one side and then the other. Eyes lead the head, the other ear lags.
    p = Pose(r,84)
    t = p.t
    aim = curve(t,(0,0),(15,-31),(28,-34),(47,26),(61,31),(80,0))
    roll = hold(t,27,33,35,42)
    breath = np.sin(t*np.pi/42)**2
    p.settle(.44*breath,aim*.017)
    p.turn('Torso',2.5*breath,-.065*aim,.25*aim)
    p.turn('Head',3.6*breath-7*roll,3*roll,aim)
    p.ears(4*breath,aim*.32)
    p.lids(hold(t,30,32,33,36)+hold(t,70,72,73,76))
    p.turn('Tabard',-5*breath,0,-.33*aim)
    out['Lookout'] = p.m
    out['Approach'] = approach(r)

    p = Pose(r,36)
    t = p.t
    cock = curve(t,(0,0),(5,1.14),(9,.9),(17,1),(23,.83),(36,0))
    turn = hold(t,3,10,24,36)
    lean = hold(t,4,16,22,36)
    p.settle(1.15*lean,-1.42*lean)
    p.turn('Torso',4*lean,-5*lean,-12*turn)
    p.turn('Head',-5*cock,12*turn,-28*cock)
    p.ears(10*cock,18*cock-8*hold(t,13,15,16,20))
    p.lids(hold(t,1,2,3,5),5*turn)
    p.turn('Jaw',6*cock)
    p.turn('ArmRight',9*lean,6*lean,0)
    p.turn('ForearmRight',-17*lean)
    out['Listen'] = p.m

    p = Pose(r,32)
    t = p.t
    # Preserve the original alert silhouette, adding the mouth and ear impulse at the whistle.
    p.m[:] = r.original['Alert']
    toot = hold(t,2,5,13,20)
    p.turn('Jaw',12*toot)
    p.turn('Head',-5*toot)
    p.ears(12*toot,4*hold(t,8,10,12,15))
    p.lids(0,8*toot)
    out['Whistle'] = p.m
    return out
