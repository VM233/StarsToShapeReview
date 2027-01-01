"""The same Briar that fits the two doorways. Steps are in the rig's XY plane."""
import numpy as np
from motion import Pose, vec, ramp, hold, curve, rotate

# 8 side steps or 9 short backing steps. Distances are translations of Root in 5 cm cells.
SIDE = ([-4,-25,0],90)
MAT = ([-3,-21.5,0],0)
FOOTFALLS = {'SlipIn':[13,23,33,43,53,63,73,83], 'BackIn':[16,30,44,58,72,86,100,114,128]}


def enter(r,side):
    marks = FOOTFALLS['SlipIn' if side else 'BackIn']
    p = Pose(r,marks[-1]+7)
    t = p.t
    steps = np.zeros((2,len(t)))
    lift = steps.copy()
    for i,frame in enumerate(marks):
        start = frame - (10 if side else 14)
        u = ramp(t,start,frame)
        steps[i%2] += u*(8 if side or 0<i<len(marks)-1 else 4)
        lift[i%2] += (1.6 if side else 2)*np.sin(u*np.pi)
    # The planted foot stays in world space under the moving hips.
    amount = steps.mean(0)
    split = abs(steps[0]-steps[1])/4
    weight = (lift[1]-lift[0])*.34
    low = hold(t,0,9,marks[-1]-3,marks[-1]+7)
    p.shift('Body',0 if side else weight,0,-1.02*low-.41*split)
    feet = {}
    for i,label in enumerate(['Left','Right']):
        dist = steps[i]-amount
        xyz = vec(dist if side else 0,0 if side else dist,lift[i])
        feet[label] = (r.pivots[p.j[label+'Foot']]+xyz,np.eye(3))
    p.legs(feet)
    p.shift('Root',amount if side else 0,0 if side else amount,0)
    p.turn('Torso',(4 if side else 3)*low,2*weight,-2*weight)
    p.turn('Head',(8 if side else 4)*low,-3*weight,(5 if side else 7)*low)
    p.turn('Tabard',-12*low)
    p.ears(0,weight*3,(25 if side else 8)*low,(12 if side else 48)*low)
    p.lids(hold(t,15,17,18,21)+hold(t,52,54,55,57))
    for label,sign in [('Left',1),('Right',-1)]:
        p.turn('Arm'+label,-21*low+sign*weight*4,sign*4*low)
        p.turn('Forearm'+label,-23*low)
        p.turn('Hand'+label,19*low)
    return p.m


def seated(r,kind):
    # The lip of the real straw bed is two 10 cm cells high. Feet are outside on the earth.
    p = Pose(r,{'Settle':46,'Curl':84,'Startle':34}[kind])
    t = p.t
    if kind=='Settle':
        sit = ramp(t,0,27)
        droop = ramp(t,12,43)
        breathe = hold(t,20,25,27,32)*-.4
        wake = 0
        eyes = ramp(t,23,30)
    elif kind=='Startle':
        sit = 1-ramp(t,7,31)
        droop = 1-ramp(t,0,8)
        breathe = 0
        wake = hold(t,0,6,15,34)
        eyes = 1-ramp(t,0,3)
    else:
        sit = droop = eyes = 1.
        breathe = np.sin(t*np.pi/42)**2
        wake = 0
    p.shift('Body',0,5.6*sit,-2*sit)
    roll = rotate(-23*sit)
    heel = np.array([0.,3.,-2.])
    offset = heel-roll@heel
    p.legs({side:(r.pivots[p.j[side+'Foot']]+offset,roll) for side in ('Left','Right')},.22*sit)
    p.turn('Torso',11*droop-3*breathe+3*wake)
    p.turn('Head',18*droop+3*breathe+2*wake,12*droop-5*wake,7*droop+14*wake)
    p.turn('Tabard',-42*sit)
    p.turn('Jaw',5*breathe+8*wake)
    p.ears(4*wake,5*breathe,31*droop+15*wake,19*sit+27*wake)
    p.lids(eyes,6*wake)
    for label,sign in [('Left',1),('Right',-1)]:
        p.turn('Arm'+label,-41*sit-6*wake,-sign*6*sit)
        p.turn('Forearm'+label,-12*sit)
        p.turn('Hand'+label,40*sit,0,sign*8*sit)
    return p.m


def clips(r):
    a = enter(r,True)
    b = enter(r,False)
    result = dict(SlipIn=a,BackIn=b)
    # Keep a separate origin for the return. Reversing the planted steps avoids sliding.
    for k,v in [('SlipOut',a),('StepOut',b)]:
        m = v[::-1].copy()
        m[:,0,:3,3] -= v[-1,0,:3,3]
        result[k] = m
    result.update({k:seated(r,k) for k in ('Settle','Curl','Startle')})
    return result
