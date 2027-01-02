"""Rebuild the independent throw, the item and the sandbox's read-only draw data.
Run from a checkout beside Tools/ItemPreview. The terminal never runs this file.
"""
import base64
import gzip
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "Tools/ItemPreview"))
import structures
import voxel_source
import FrostBreach
import FrostActor
from FrostClod import clod, SOURCE_Z

GAME = json.loads((HERE/'Gameplay.json').read_bytes())
RULE = GAME['combat']['frostBomb']
PLAYER = GAME['playerFrostBomb']
FPS = 24
DETACH = round(RULE['terrain']['detachS']*FPS)
SOCKET = (SOURCE_Z+.5)*RULE['terrain']['cellMm']*.001
RELEASE = round(RULE['releaseS'] * FPS)
CONTACT = RELEASE + round(RULE['flightS'] * FPS)
END = RELEASE + round(RULE['recoveryS'] * FPS)
FRAMES = CONTACT + FPS * RULE['durationS'] + 12
RIG = 'Models/Frostback_Rig.glb'
TAKE = 'Animations/FrostBomb.glb'
IDLE = 'Animations/Idle.glb'
C = np.array([[1.,0,0],[0,0,1],[0,-1,0]])


def read_glb(path):
    raw = (HERE/path).read_bytes()
    magic, version, size, length, tag = struct.unpack_from('<4sIII4s', raw)
    assert (magic, version, size, tag) == (b'glTF', 2, len(raw), b'JSON')
    return json.loads(raw[20:20+length]), bytearray(raw[28+length:])


def array(doc, buf, index):
    a = doc['accessors'][index]
    v = doc['bufferViews'][a['bufferView']]
    dtype = {5126:'<f4',5123:'<u2',5121:'u1'}[a['componentType']]
    return np.frombuffer(buf, dtype, offset=v.get('byteOffset', 0),
                         count=v['byteLength']//np.dtype(dtype).itemsize).reshape(a['count'], -1)


def turn(axis, angle):
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    return np.roll(np.array([[1,0,0],[0,c,-s],[0,s,c]]), (axis,axis), (0,1))


def quaternion(m):
    # The largest eigenvector is the unit quaternion for a proper rotation.
    x, y, z = m
    k = np.array([[x[0]-y[1]-z[2],0,0,0], [x[1]+y[0],y[1]-x[0]-z[2],0,0],
                  [x[2]+z[0],y[2]+z[1],z[2]-x[0]-y[1],0],
                  [z[1]-y[2],x[2]-z[0],y[0]-x[1],np.trace(m)]])
    return np.linalg.eigh(k)[1][:,-1]


# All times are zero-based. The two fists plant in the snow twice, enclosing
# the same piece of terrain from detachment to release.
DIG, LEAP, LAND = 9, 37, 47
PALM = np.array([0.,-.225,.05])
# Hip height and advance in metres. Chest pitch, gaze and jaw in degrees.
WEIGHT = np.array([
    [ 0, .72, .00,  13,   5,  0],
    [ 4, .70,-.03,   4,   0,  6],
    [ 6, .71,-.03,   9,   9, 12],
    [ 9, .50, .21,  45,  31,  4],
    [12, .47, .18,  51,  37,  1],
    [15, .49, .12,  47,  32,  5],
    [18, .56, .13,  38,  28, 12],
    [22, .68, .06,  18,  17, 19],
    [26, .74,-.03, -10,  -9, 24],
    [30, .69,-.10, -31, -21, 16],
    [34, .56,-.10, -41, -27, 10],
    [35, .55,-.07, -42, -28, 12],
    [37, .73, .10, -33, -17, 20],
    [40, .91, .28, -10,  -1, 27],
    [42, .94, .41,  11,   8, 30],
    [44, .89, .53,  34,  19, 22],
    [47, .73, .72,  48,  29, 11],
    [49, .47, .79,  55,  42,  3],
    [52, .51, .78,  49,  27,  1],
    [56, .59, .71,  37,  12,  6],
    [60, .63, .52,  24,   5,  9],
    [64, .61, .21,  19,   3,  5],
    [68, .68, .04,  10,   1,  1],
    [72, .72, .00,  13,   5,  0]
])
# Shoulder-to-palm swing from down through forward to overhead, radius,
# lateral grip, palm rotation, and elbow pole. Start broad before breaking
# the crust, stay tightly braced through the lift, open after release.
LIFT = np.array([
    [ 0,  11,1.55,1.17,  20, 34],
    [ 4,  43,1.26,1.63,  61, 41],
    [ 6,  58,1.32,1.72,  76, 33],
    [ 9,  33,1.50, .87,   0, 40],
    [13,  32,1.35, .87,   0, 40],
    [16,  47,1.52, .87,  30, 33],
    [20,  77,1.63, .99,  71, 28],
    [23, 111,1.64,1.05, 106, 24],
    [26, 151,1.60,1.05, 151, 28],
    [30, 193,1.48,1.05, 196, 41],
    [34, 216,1.40,1.05, 221, 50],
    [35, 217,1.39,1.05, 221, 51],
    [37, 204,1.49,1.05, 208, 48],
    [39, 178,1.58,1.05, 181, 44],
    [42, 127,1.60,1.05, 131, 36],
    [43, 114,1.62,1.12, 111, 34],
    [45,  69,1.58,1.34,  59, 30],
    [47,  32,1.58,1.16,   0, 41],
    [50,  31,1.36,1.16,   0, 45],
    [54,  38,1.43,1.16,   0, 47],
    [57,  44,1.55,1.24,  27, 42],
    [62,  31,1.44,1.35,  37, 49],
    [67,  10,1.54,1.24,  22, 38],
    [72,  11,1.55,1.17,  20, 34]
])


def sample(keys, k):
    i = min(len(keys)-2, keys[:,0].searchsorted(k, side='right')-1)
    a,b,c,d = keys[[max(0,i-1),i,i+1,min(len(keys)-1,i+2)]]
    width = c[0]-b[0]
    t = (k-b[0])/width
    m = (c-a)/(c[0]-a[0]) if i else 0
    n = (d-b)/(d[0]-b[0]) if i+2<len(keys) else 0
    return (b+(c-b)*t*t*(3-2*t)+width*t*(1-t)*((1-t)*m-t*n))[1:]


def ease(a, b, k):
    t = max(0,min(1,(k-a)/(b-a)))
    return t*t*(3-2*t)


def body(k):
    h,z,pitch,look,jaw = sample(WEIGHT,k)
    if LEAP<=k<=LAND:
        t = (k-LEAP)/FPS
        h = .73+4.905*t*((LAND-LEAP)/FPS-t)
        z = .10+.62*(k-LEAP)/(LAND-LEAP)
    hip = np.array([0,h,z])
    torso = turn(0,pitch*.55)
    chest = turn(0,pitch)
    shoulder = hip+[0,.1,0]+torso@[0,.35,0]+chest@[0,.8,0]
    return hip,torso,chest,shoulder,look,jaw


def sole(k, side):
    sign = 1 if side=='Right' else -1
    x,z,lift = sign*.275,0,0
    if LEAP<k<LAND:
        t = (k-LEAP)/(LAND-LEAP)
        lift = .34*math.sin(math.pi*t)
        z = .72*t-.075*math.sin(math.pi*t)
    elif k>=LAND:
        t = ease(56,63,k) if sign==1 else ease(62,69,k)
        z = .72*(1-t)
        lift = .145*math.sin(math.pi*t)
    return np.array([x,.2+lift,z]), np.eye(3)


def leg(k, side, hip):
    ankle, foot = sole(k,side)
    down = ankle-hip
    length = np.linalg.norm(down)
    down /= length
    a,b = math.hypot(.30,.06),math.hypot(.25,.06)
    assert abs(a-b)<length<=a+b, (k,side,length)
    # A common sagittal plane preserves knee bend and the original shin offsets.
    pole = turn(1,(1 if side=='Right' else -1)*ease(0,14,k)*ease(54,43,k)*23)[:,2]
    right = np.cross(pole,down)
    right /= np.linalg.norm(right)
    plane = np.column_stack([right,-down,np.cross(down,right)])
    thigh = math.acos((length**2+a*a-b*b)/(2*length*a))-math.atan(.06/.30)
    calf = math.acos((length**2+b*b-a*a)/(2*length*b))-math.atan(.06/.25)
    return plane@turn(0,-math.degrees(thigh)),plane@turn(0,math.degrees(calf)),foot


def reach(k):
    _,_,_,shoulder,_,_ = body(k)
    theta,r,width,hand,pole = sample(LIFT,k)
    axis = turn(0,-theta)@[0,-1,0]
    palm = shoulder+r*axis
    # Fixed knuckles during both ground contacts, independent of torso recoil.
    for start,stop,depth in [(DIG,13,1.94),(LAND,54,2.24)]:
        hold = ease(start-2,start,k)*ease(stop+4,stop,k)
        palm = palm*(1-hold)+np.array([0,.225,depth])*hold
        hand *= 1-hold
    # Hook into the exposed sides, then lift straight out of the cut
    # before swinging the loose body clear of the head.
    rise = ease(12,20,k)
    center = palm + axis*.33
    center[1] -= .74*(1-rise)
    center[2] = SOCKET+(center[2]-SOCKET)*ease(19,24,k)
    if k<=DETACH:
        center[:] = [0,-.8,SOCKET]
    return palm,center,width,hand,pole


def arms(k):
    palm,center,width,hand,pole = reach(k)
    shoulder = body(k)[3]
    if 37<k<RELEASE:
        # A two-handed throw. At the break the centre travels on the same
        # tangent as the independent projectile, including gravity.
        a,b = reach(37)[1],reach(RELEASE)[1]
        v = (np.array([0,.8,8])-b)/RULE['flightS']
        v[1] += 4.905*RULE['flightS']
        t = (k-37)/(RELEASE-37)
        first = a-reach(36)[1]
        center = a+(b-a)*t*t*(3-2*t)+(RELEASE-37)*t*(1-t)*((1-t)*first-t*v/FPS)
        # Keep a crown's clearance without changing the release tangent.
        center[1] += .26*16*(t*(1-t))**2
        axis = center-shoulder
        palm = center-.33*axis/np.linalg.norm(axis)
        hand = math.degrees(math.atan2(axis[2],-axis[1]))%360+4
    return palm,center,width,hand,pole


def solve_arm(k,sign,shoulder,palm,width,hand,pole):
    grip = turn(0,-hand)
    span = palm+[sign*(width-1),0,0]-grip@PALM-shoulder
    length = np.linalg.norm(span)
    a,b = math.hypot(.2,.75),.7
    assert abs(a-b)<length<=a+b, (k,length,'wrist')
    axis = span/length
    side = np.array([sign,0,0])-axis*axis[0]*sign
    side /= np.linalg.norm(side)
    angle = math.radians(pole)
    outward = side*math.cos(angle)-sign*np.cross(side,axis)*math.sin(angle)
    m = (a*a+length*length-b*b)/(2*length)
    elbow = axis*m + outward*math.sqrt(a*a-m*m)
    def aim(v,rest):
        swing = math.degrees(math.atan2(v[2],-v[1]))
        tilt = math.degrees(math.asin(v[0]/np.linalg.norm(v)))-rest
        return turn(0,-swing)@turn(2,tilt)
    return aim(elbow,sign*math.degrees(math.atan(.2/.75))),aim(span-elbow,0),grip


def rest():
    doc,buf = read_glb(IDLE)
    take = doc['animations'][0]
    return {(doc['nodes'][c['target']['node']]['name'],c['target']['path']):
            array(doc,buf,take['samplers'][c['sampler']]['output'])[0] for c in take['channels']}


REST = rest()


def pose(k):
    center,torso,chest,shoulder,gaze,jaw = body(k)
    palm,_,width,hand,pole = arms(k)
    rot = dict(Body=np.eye(3), Torso=torso, Chest=torso.T@chest, Head=chest.T@turn(0,gaze), Jaw=turn(0,jaw),
               LeftEar=turn(2,-jaw*.4), RightEar=turn(2,jaw*.4),
               LeftBrow=turn(2,-jaw*.32), RightBrow=turn(2,jaw*.32))
    for side,sign in [('Right',1),('Left',-1)]:
        arm,fore,grip = solve_arm(k,sign,shoulder,palm,width,hand,pole)
        rot[side+'Arm'] = chest.T@arm
        rot[side+'Forearm'] = arm.T@fore
        rot[side+'Hand'] = fore.T@grip
        thigh,calf,foot = leg(k,side,center+[sign*.275,0,0])
        rot[side+'Upper'] = thigh
        rot[side+'Lower'] = thigh.T@calf
        rot[side+'Foot'] = calf.T@foot
    idle = 1-ease(0,4,k)*ease(END,END-5,k)
    quats = {}
    for name,m in rot.items():
        q = quaternion(C.T@m@C)
        src = REST[name,'rotation']
        weight = 0 if 0<k<END and name.endswith(('Upper','Lower','Foot')) else idle
        q = q*(1-weight)+(src if src@q>=0 else -src)*weight
        quats[name] = q/np.linalg.norm(q)
    return (REST['Body','translation'] if k in (0,END) else C.T@center),quats


def animate():
    doc, buf = read_glb(RIG)
    def add(data, kind):
        values = np.array(data,'<f4')
        desc = dict(bufferView=len(doc['bufferViews']),componentType=5126,count=len(values),type=kind)
        if kind=='SCALAR':
            desc.update(min=[0],max=[float(values[-1])])
        doc['accessors'].append(desc)
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=values.nbytes))
        buf.extend(values.tobytes())
        return len(doc['accessors'])-1
    times = add(np.arange(END+1)/FPS, 'SCALAR')
    keys = [pose(i) for i in range(END+1)]
    channels, samplers = [],[]
    for idx,node in enumerate(doc['nodes']):
        name = node['name']
        if name=='Body':
            channels.append(dict(sampler=len(samplers),target=dict(node=idx,path='translation')))
            samplers.append(dict(input=times,output=add([k[0] for k in keys],'VEC3'),interpolation='LINEAR'))
        if name in keys[0][1]:
            quats = [k[1][name] for k in keys]
            for i in range(1,len(quats)):
                if quats[i]@quats[i-1] < 0:
                    quats[i] *= -1
            path, acc = 'rotation',add(quats,'VEC4')
        else:
            continue
        channels.append(dict(sampler=len(samplers),target=dict(node=idx,path=path)))
        samplers.append(dict(input=times,output=acc,interpolation='LINEAR'))
    doc['animations'] = [dict(name='FrostBomb',channels=channels,samplers=samplers)]
    doc['asset']['generator'] = 'World Unset / FrostBomb.py'
    doc['buffers'][0]['byteLength'] = len(buf)
    header = json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode()
    header += b' ' * (-len(header)%4)
    take = (struct.pack('<4sIII4s',b'glTF',2,len(header)+len(buf)+28,len(header),b'JSON')
            + header + struct.pack('<I4s',len(buf),b'BIN\0') + buf)
    if not (HERE/TAKE).exists() or (HERE/TAKE).read_bytes() != take:
        (HERE/TAKE).write_bytes(take)


def ice():
    # ClientEnvironmentProfile's Ice colours, with deeper folds and the
    # Frostback palette's rime. No highlights or effects in the mesh.
    inks = ['407da9','539ac1','70b1cf','7cb7d4','97cce0','9ad3e8','b9dee8','dcf2f7','f5faf8']
    cells = {}
    for i,j,k in np.ndindex(29,33,31):
        x,y,z = i-14,j-16,k-15
        # Rounded glacial cobble. Chipped oblique faces on opposite sides,
        # with the full width retained where the two hands take the load.
        r = (x/14.52)**2+(y/16.35)**2+(z/15.32)**2
        cut = max(2*x+y+z-33, -x+2*y+2*z-43, x-2*y+2*z-44,
                  -2*x-y+z-33, -2*x+y-2*z-42, x+y-2*z-34, y-2*z-31)
        if r>1 or cut>0:
            continue
        # Tilted strata and two broken planes of trapped air. All colours
        # belong to the local lattice, including the new faces on fracture.
        bed = (2*x-y+z)//6
        flow = (z-2*y-x//3)//7
        grain = (x//4*7+y//4*3+z//4*13)%17
        color = 3+(flow+bed*3)%3 if y+z//3>-7 else 2+(bed+flow)%2
        if grain<3:
            color -= 1
        if cut>=-2 or (y>7 and x+z<-4):
            color = 5+int(grain<8)
        seam = x-y//2+z//4+(y+2)//7
        split = z+y//3-(x+1)//3
        if (seam in (0,1) and -9<y<12) or (split==7 and x<-1) or (split==-9 and y+x>1):
            color = 7+int(grain<6)
        elif seam==-1 and -8<y<10:
            color = 1
        elif (3<=seam<=4 and 5<y<10) or (split==5 and x<-6):
            color = 6
        elif (r>.89 and y>3 and cut==-1) or (r>.95 and grain==0):
            color = 7
        cells[x,y,z] = list(bytes.fromhex(inks[color]))
    row = dict(id='FrostBomb',mm=50,layers=[dict(name='霜冻炸弹',visible=True,iceOpacity=.58,
               _source=(np.array(list(cells)),np.array(list(cells.values()),'u1')))])
    raw,_ = voxel_source.write_vox(voxel_source.freeze(row))
    path = HERE/PLAYER['model']
    if not path.exists() or path.read_bytes()!=raw:
        path.write_bytes(raw)
    layers, total, pitch, _ = structures.read_scene(path,33**3)
    xyz,rgba = layers[0]['_source']
    xyz = xyz.astype(int)
    xyz -= (xyz.min(0)+xyz.max(0))//2
    assert pitch==50 and total==len(cells) and layers[0]['iceOpacity']==.58
    assert {tuple(p):rgb[:3].tolist() for p,rgb in zip(xyz,rgba)}==cells
    assert (xyz.max(0)==[14,16,15]).all() and (xyz.min(0)==[-14,-16,-15]).all()
    offsets = ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))
    surface = [[x,y,z,*rgb] for (x,y,z),rgb in cells.items()
               if any((x+dx,y+dy,z+dz) not in cells for dx,dy,dz in offsets)]
    print('VOX',total,'cells,',len(surface),'on surface,',pitch,'mm',xyz.min(0),xyz.max(0))
    # Fracture the very same volume. Keep every newly exposed cut face, not
    # just the outer shell. Store no per-frame copies of the solid.
    points = np.array(list(cells))
    rng = np.random.default_rng(471)
    sites = []
    for x,y,z in np.ndindex(4,4,4):
        s = np.array([x,y,z])*7-10.5+rng.uniform(-2,2,3)
        if np.linalg.norm(s)<15.2:
            sites.append(s)
    region = np.argmin(np.square(points[:,None]-sites).sum(axis=2),axis=1)
    owner = dict(zip(cells,region))
    shards = [[] for _ in sites]
    for (x,y,z),group in owner.items():
        if group in REMAINS or any(owner.get((x+dx,y+dy,z+dz))!=group for dx,dy,dz in offsets):
            shards[group].append([x,y,z,*cells[x,y,z]])
    assert all(shards) and sum(map(len,shards))<=total
    return dict(ice=surface,iceOpacity=layers[0]['iceOpacity'],shards=shards)


def matrix(q):
    x,y,z,w = q
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])


def packed(data, dtype):
    return base64.b64encode(data.astype(dtype).tobytes()).decode()


# These broad fragments survive the first fall. Keep their interiors so the
# next exposed layer still has the original VOX pigment as snow scours it.
REMAINS = (0, 5, 13, 25, 38, 39, 40)


def debris(shards, heights, x0, z0, pitch_m=.05, bottom=.825):
    """Bake rigid trajectories once per patch. Distances in mm, angles in mrad."""
    rng = np.random.default_rng(923)
    tracks = []
    for i,group in enumerate(shards):
        keep = i in REMAINS
        cells = np.asarray(group)[:,:3]*pitch_m
        x,y,z = cells.mean(0)
        p,q,r = (cells-[x,y,z]).T
        y += bottom
        speed = rng.uniform(1.86,2.8) if keep else rng.uniform(3.2,5.75)
        vx,vz = x*speed, z*speed+.35
        vy = rng.uniform(1.4,2.3) if keep else 1.42+(y-bottom)*2.25+rng.uniform(0,2.4)
        spin,turn = rng.uniform(-8,8),rng.uniform(-5,5)
        pitch = yaw = 0.
        contact = None
        frames = []
        for frame in range(60):
            c,s,u,v = math.cos(pitch),math.sin(pitch),math.cos(yaw),math.sin(yaw)
            # Half extent of a rotated 5 cm cube along vertical. The highest
            # support under any occupied cell wins, including a step or print.
            ax = np.floor(10*(x+u*p+v*(s*q+c*r))).astype(int)+x0
            az = np.floor(10*(z-v*p+u*(s*q+c*r))).astype(int)+z0+80
            support = np.max(heights[az,ax]*.1-(c*q-s*r))+.5*pitch_m*(abs(c)+abs(s))
            if frame and y<=support and vy<0:
                if not keep:
                    break
                if contact is None:
                    contact = frame
                    vy *= -.23
                    vx *= .53
                    vz *= .53
                    # Roll to the nearest stable voxel face, with a short skid.
                    angle = pitch
                    rest = round((pitch+spin*.14)/(math.pi*.5))*math.pi*.5
                else:
                    vy = 0.
            y = max(y,support)
            frames.append([x,y,z,pitch,yaw])
            if contact is None:
                pitch += spin/FPS
            else:
                t = (frame-contact+1)/10
                if t>1:
                    assert abs(y-support)<.001
                    break
                pitch = angle+(rest-angle)*(1-(1-t)**2)
                vx *= .81
                vz *= .81
                turn *= .78
            x += vx/FPS
            z += vz/FPS
            y += (vy-4.905/FPS)/FPS
            vy -= 9.81/FPS
            yaw += turn/FPS
        assert frames and (not keep or contact is not None)
        sample = np.rint(np.asarray(frames)*1000)
        assert abs(sample).max()<32767
        tracks.append(packed(sample,'<i2'))
    return tracks


def valley(shards):
    # Read the same public 10 cm field and grounded runs as the terrain review.
    # No absolute paths, external fetches or terrain scripts in the sandbox.
    home = HERE.parent/'雪怪栖息地'
    land = json.loads((home/'雪怪栖息地.terrain.json').read_bytes())['relief']['land']
    site = next(v for v in land['habitat']['variants'] if v['field']['file']=='卧兽谷地表.txt')
    def read(key):
        item = site[key]
        raw = (home/item['file']).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==item['digest']
        buf = gzip.decompress(base64.b64decode(raw))
        assert len(buf)==item['bytes']
        return buf
    n = land['edge']
    field = read('field')
    snow = np.frombuffer(field,'<i2',n*n).reshape(n,n)
    soil = np.frombuffer(field,'u1',n*n,n*n*2).reshape(n,n)
    top,material = snow.copy(),soil.copy()
    runs = np.frombuffer(read('forms'),'<i2').reshape(-1,8).astype(int)
    # Open cutaway: exclude suspended roofs and join only runs which touch
    # the ground. The casts take place on the apron, outside the shelter.
    for x,y,z,end,high,_,ink,_ in runs[np.argsort(runs[:,1])]:
        if abs(z)>225 or x>225 or end<-225:
            continue
        row = (z+n//2,slice(x+n//2,end+n//2))
        surface = top[row]
        joined = (surface>=y)&(surface<high)
        material[row][joined] = ink
        surface[joined] = high

    def patch(rotation, x, z, elevations, pigments):
        # Both throwers stand on level snow. The centre of each impact is
        # at the original projectile elevation, eight metres downrange.
        x0,z0 = 110,98
        window = (slice(n//2+z-z0,n//2+z+178),slice(n//2+x-x0,n//2+x+x0))
        height = np.rot90(elevations,rotation)[window]-24
        ink = np.rot90(pigments,rotation)[window]
        assert (height[z0-6:z0+30,x0-16:x0+16]==0).all()
        assert (height[z0+76:z0+84,x0-4:x0+4]==0).all()
        assert height.min()>=-128 and height.max()<=127
        assert set(np.unique(ink))<={1,2,7,8,9,10}
        # Compact runs are only a storage layout. All rendered faces still
        # address the source voxel grid, including shallow toe impressions.
        codes = height.ravel()*16+ink.ravel()
        starts = np.flatnonzero(np.r_[True,np.diff(codes)!=0])
        spans = np.diff(np.r_[starts,len(codes)])
        assert spans.max()<=65535
        rows = np.column_stack((spans,codes[starts]+2048))
        print('Valley patch',rotation,x,z,'runs',len(spans),'height range',height.min(),height.max())
        chunk = clod(height,ink,x0,z0,913+rotation,RULE['terrain'])
        chunk['tracks'] = debris(chunk['shards'],height,x0,z0,chunk['pitch'],chunk['bottom'])
        return dict(width=height.shape[1],depth=height.shape[0],x0=x0,z0=z0,chunk=chunk,
                    runs=packed(rows,'<u2'),tracks=debris(shards,height,x0,z0))
    # The tracking shot uses the unbroken snowfield. The second view
    # includes the rocky outcrop where the ice runs into the bank.
    return [patch(2,9,-62,snow,soil),patch(1,84,2,top,material)]


def idle_poses(ids, parents, bind):
    doc,buf = read_glb(IDLE)
    assert doc['skins'][0]['joints']==ids
    anim = doc['animations'][0]
    tracks = {(c['target']['node'],c['target']['path']):array(doc,buf,anim['samplers'][c['sampler']]['output'])
              for c in anim['channels']}
    idle = []
    for k in range(72):
        world = {25:np.eye(4)}
        for i in ids:
            transform = np.eye(4)
            transform[:3,3] = tracks[i,'translation'][k]
            transform[:3,:3] = matrix(tracks[i,'rotation'][k])
            world[i] = world[parents[i]]@transform
        idle.append(np.array([world[i] for i in ids]) @ bind)
    return idle


def extract():
    # Read the submitted GLB back. Mesh, skin, pose and socket must agree.
    doc,buf = read_glb(TAKE)
    source,raw = read_glb(RIG)
    assert buf[:len(raw)] == raw and source['nodes']==doc['nodes']
    def values(i):
        return array(doc,buf,i)
    skin = doc['skins'][0]
    ids = skin['joints']
    assert len(ids)==24 and len(values(0))==4009 and len(values(5))==6516
    bind = values(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
    vertices = np.column_stack([values(0),np.ones(4009)])
    normals = values(1)
    joint = values(3)[:,0]
    indices = values(5).reshape(-1,3)
    for attr in [values(2),normals,joint]:
        assert (attr[indices]==attr[indices[:,0:1]]).all()
    assert np.allclose(np.abs(normals).max(axis=1), 1)
    assert np.allclose(values(4)[:,0],1)
    parents = {child:i for i,n in enumerate(doc['nodes']) for child in n.get('children',[])}
    names = [doc['nodes'][i]['name'] for i in ids]
    anim = doc['animations'][0]
    tracks = {(ch['target']['node'],ch['target']['path']):values(anim['samplers'][ch['sampler']]['output'])
              for ch in anim['channels']}
    assert np.allclose(values(7)[:,0]*FPS,np.arange(END+1))
    poses, grips, bounds = [], [], []
    for k in range(END+1):
        world = {25:np.eye(4)}
        for i in ids:
            n = doc['nodes'][i]
            transform = np.eye(4)
            transform[:3,3] = tracks[i,'translation'][k] if n['name']=='Body' else n.get('translation',[0,0,0])
            transform[:3,:3] = matrix(tracks[i,'rotation'][k] if (i,'rotation') in tracks
                                      else n.get('rotation',[0,0,0,1]))
            world[i] = world[parents[i]]@transform
        pose_data = np.array([world[i] for i in ids]) @ bind
        assert np.allclose(np.linalg.det(pose_data[:,:3,:3]),1,atol=1e-5)
        p = (pose_data[joint]@vertices[:,:,None])[:,:3,0]
        for side in ['Left','Right']:
            idx = names.index(side+'Foot')
            ankle,foot = sole(k,side)
            assert np.allclose(world[ids[idx]][:3,3],ankle,atol=1e-5)
            assert np.allclose(pose_data[idx,:3,:3],foot,atol=1e-5)
            if ankle[1]<.20001:
                assert abs(p[joint==idx,1].min())<1e-5, (k,side,p[joint==idx,1].min())
        assert p[:,1].min()>-1e-5, (k,p[:,1].min())
        bounds.extend((p.min(0),p.max(0)))
        grip = np.eye(4)
        # The newly detached clod tilts with the wrists. Only rotate once
        # completely above its cut. Return to the fracture pose on impact.
        grip[:3,:3] = turn(0,-106*ease(19,34,k)*ease(RELEASE,35,k))
        palm,center,width,_,_ = arms(k)
        grip[:3,3] = center
        for name,sign in [('LeftHand',-1),('RightHand',1)]:
            idx = names.index(name)
            hand = world[ids[idx]] @ np.r_[C.T@PALM,1]
            if DIG<=k<=LAND+7:
                assert np.allclose(hand[:3],palm+[sign*width,0,0],atol=1e-5)
            if DIG<=k<=13 or LAND<=k<=54:
                assert abs(p[joint==idx,1].min())<1e-5
        if DIG<=k<=RELEASE:
            bounds.extend((center+[-.75,-min(.825,center[1]),-.8],center+[.75,.825,.8]))
        grips.append(grip)
        poses.append(pose_data)
    lo, hi = np.min(bounds,0), np.max(bounds,0)
    print('Action envelope',lo,hi,'release',grips[RELEASE][:3,3])
    assert hi[1]<RULE['clearHeightM']
    assert max(-lo[0],hi[0])*2<=RULE['clearWidthM'] and -lo[2]<=RULE['clearDepthM'][0] and hi[2]<=RULE['clearDepthM'][1]
    rgb = values(2)[:,:3]/65535
    srgb = np.rint(255*np.where(rgb<=.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055))
    velocity = (np.array([0,.8,8])-grips[RELEASE][:3,3])/RULE['flightS']
    velocity[1]+=4.905*RULE['flightS']
    # Derivative of the incoming quartic at release. There is no pause or
    # change of direction between carrying and the independent projectile.
    a,b,c,d,e = np.array(grips)[RELEASE-4:RELEASE+1,:3,3]
    incoming = (25*e-48*d+36*c-16*b+3*a)*FPS/12
    print('Both hands',incoming,'flight',velocity)
    assert np.linalg.norm(incoming-velocity)<.001
    idle = idle_poses(ids,parents,bind)
    assert np.allclose(poses[0],idle[0],atol=1e-5) and np.allclose(poses[-1],idle[0],atol=1e-5)
    return dict(positions=packed(np.rint(values(0)*20),'i1'),normals=packed(np.rint(normals),'i1'),
                colors=packed(srgb,'u1'),joints=packed(joint,'u1'),indices=packed(indices,'<u2'),
                idle=len(idle),poses=packed(np.array(poses+idle).transpose(0,1,3,2),'<f4'),
                grips=packed(np.array(grips).transpose(0,2,1),'<f4'))


def check_lift(data):
    """Test the baked rig against both actual snow masses, not a sphere."""
    def matrices(name):
        raw = np.frombuffer(base64.b64decode(data[name]),'<f4')
        return raw.reshape(-1,4,4).transpose(0,2,1)
    rig,_ = read_glb(RIG)
    names = [rig['nodes'][i]['name'] for i in rig['skins'][0]['joints']]
    joints = np.frombuffer(base64.b64decode(data['joints']),'u1')
    points = np.frombuffer(base64.b64decode(data['positions']),'i1').reshape(-1,3)*.05
    points = np.column_stack((points,np.ones(len(points))))
    poses = matrices('poses').reshape(-1,len(names),4,4)
    grips = matrices('grips')
    hands = [names.index(side+'Hand') for side in ('Left','Right')]
    for ground in data['ground']:
        chunk = ground['chunk']
        cells = np.array([p[:3] for group in chunk['shards'] for p in group])
        origin = cells.min(0)
        occupied = np.zeros((np.ptp(cells,axis=0).astype(int)+3),bool)
        occupied[tuple((cells-origin+1).astype(int).T)] = True
        for k in range(DETACH,RELEASE+1):
            world = (poses[k,joints]@points[:,:,None])[:,:3,0]
            local = (world-grips[k,:3,3])@grips[k,:3,:3]/chunk['pitch']
            index = np.floor(local-origin+1.5).astype(int).clip(0,np.array(occupied.shape)-1)
            touching = set(joints[occupied[tuple(index.T)]])
            assert not touching.difference(hands), (k,'body intersects lifted terrain',touching)
            # Initially the fists press on the still attached loose shoulder.
            if k>=17:
                assert touching==set(hands), (k,'one hand lost its grip')


def generate(cache):
    animate()
    data = extract()
    data.update(**ice(),fps=FPS,frames=FRAMES,dig=DIG,leap=LEAP,land=LAND,release=RELEASE,contact=CONTACT,end=END,
                radius=RULE['radiusM'],duration=RULE['durationS'],pulse=RULE['pulseS'])
    data.update(ground=valley(data['shards']),remains=REMAINS,detach=DETACH,
                breach=FrostBreach.sample(FPS*RULE['durationS']))
    check_lift(data)
    data['player'] = FrostActor.player_cast(FrostActor.sources(cache),sys.modules[__name__])
    sheet = json.loads((HERE/'animation-audio.json').read_bytes())
    for actor,take in [(data,'FrostBomb'),(data['player'],PLAYER['take'])]:
        actor['video'] = f'Animations/{take}.mp4'
        track = next(t for t in sheet['tracks'] if t['path']==actor['video'])
        actor['cues'] = [[c['frame'],c['end'],c['label']] for c in track['cues']]
    data['sources'] = {p:hashlib.sha256((HERE/p).read_bytes()).hexdigest()
                       for p in [TAKE,IDLE,'Animations/PlayerFrostBomb.glb',PLAYER['model'],'Gameplay.json','animation-audio.json']}
    (HERE/'FrostBombData.js').write_text('// From FrostBomb.py for sandbox playback.\nconst frostData='
        +json.dumps(data,separators=(',',':'))+';\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    generate(Path(sys.argv[1]).resolve())
