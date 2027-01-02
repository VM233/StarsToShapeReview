"""Read the bound Lumi parts and registered items with the terminal's own readers."""
from base64 import b64decode
from pathlib import Path
import json
import struct
import sys

import numpy as np

import catalogue
import player_model
import voxel_source
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'Tools'))
from VoxelArchive import decode


def sources(cache):
    path,height,crouch = player_model.bindings()
    player = player_model.PlayerGeometry(cache)
    sample = next(player.render(dict(model=player_model.b64encode(path.read_bytes()).decode(),
                                     frames=[[height,0,0],[crouch,1,0]],looks=[dict(open=True,chest=True)])))
    project = catalogue.Project(cache=cache)
    request,info,*_ = project.request()
    assert info['sickle'][1]['grip']==0
    # The registered leather shells use the body segment's native pivot.
    # Merge one layer here so a covered face cannot show through the shell.
    for i,slot in [(1,'chest'),(2,'legs'),(5,'feet'),(6,'feet')]:
        part = sample['visible'][i]
        dims,origin,cells = decode(info['leather_'+slot][3].read_bytes())[0]
        coat = np.asarray(cells,'<u4').reshape(dims,order='F')
        start = np.asarray(part['origin'])-origin
        section = tuple(slice(a,a+n) for a,n in zip(start,part['size']))
        under = np.frombuffer(b64decode(part['cells']),'<u4').reshape(part['size'],order='F')
        coat[section] = np.where(under!=0,under,coat[section])
        part.update(size=dims,origin=origin,cells=player_model.b64encode(coat.tobytes(order='F')).decode())
    request['items'] = [row for row in request['items'] if row['id'] in ('sickle','egg')]
    items = {row['id']:row for row in project.geometry.render(request)}
    assert set(items)=={'sickle','egg'} and not any(i.get('faceInks') for i in items.values())
    return sample,items


def transform(position,rotation=None):
    m = np.eye(4)
    if rotation is not None:
        m[:3,:3] = rotation
    m[:3,3] = position
    return m


def mesh(part):
    words = np.frombuffer(b64decode(part['cells']),'<u4').reshape(part['size'],order='F')
    occupied = words!=0
    xyz = np.argwhere(occupied)+part['origin']
    colors = words[occupied].view('u1').reshape(-1,4)[:,:3]
    return np.column_stack((xyz+.5,colors))


def gear(item):
    data = np.frombuffer(b64decode(item['cells']),'u1').reshape(-1,7)
    assert item['mm'] in (25,50)
    cells = data[:,:6].astype(float)
    cells[:,:3] -= (cells[:,:3].min(0)+cells[:,:3].max(0))*.5
    return dict(pitch=item['mm']*.001,cells=cells.tolist())


# frame, crouch, body pitch, gaze pitch, reach angle, forward travel, twist
# Hold an already equipped bomb, sink under the load, rock back onto one
# foot, then reverse the arc with the forward step and follow through.
STEPS = np.array([
    [0,.02,-4,-3,5,0,-4], [10,.0,-5,-3,4,0,-4],
    [17,.47,7,4,12,-.04,-10], [22,.7,12,5,15,-.08,-13],
    [28,.48,-9,-7,-9,-.14,-12], [34,.85,-29,-12,-32,-.20,-7],
    [36,.91,-31,-11,-35,-.18,-5], [38,.49,-18,-6,-19,-.04,-3],
    [40,0,-2,2,0,.19,1], [42,0,20,12,32,.42,6],
    [45,.15,43,26,69,.71,10], [48,1,52,27,106,.86,12],
    [51,1,48,18,108,.86,10], [55,.78,31,9,99,.78,8],
    [61,.22,9,1,84,.62,3], [68,.03,-2,-1,80,.53,0], [72,0,0,0,80,.52,0]
],float)


def player_cast(source, api):
    turn, sample, ease = api.turn, api.sample, api.ease
    raw,items = source
    bones = np.frombuffer(b64decode(raw['matrices']),'<f4').reshape(2,-1,4,4).transpose(0,1,3,2)
    names = [part['name'] for part in raw['visible']]
    assert raw['cell']==.05 and names==['TuckedHead','Torso','Pelvis','RightPalm','LeftPalm','RightFoot','LeftFoot']
    parts = [mesh(part) for part in raw['visible']]
    tool,other = gear(items['sickle']),gear(items['egg'])
    handle = np.asarray(tool['cells'])[:,:3]
    grip = handle[handle[:,1]==handle[:,1].min()+6].mean(0)*tool['pitch']
    thickness = (np.ptp(handle[:,2])+1)*tool['pitch']
    frames,grips,draw_hand = [],[],[]
    def arc(k):
        bend,pitch,gaze,angle,z,yaw = sample(STEPS,k)
        flight = max(0,(k-38)*(47-k))*4.905/api.FPS**2
        hip = np.array([0,.4-.125*bend+flight,z])
        body = turn(1,yaw)@turn(0,pitch)
        head = hip+body@[0,.85-.125*bend,0]
        hand = turn(0,angle)
        ball = head+hand@[0,1.36,0]
        return hip,body,head,hand,ball
    release = api.RELEASE
    goal = np.array([0,.825,8])
    tip = arc(release)[-1]
    v = (goal-tip)/api.RULE['flightS']
    v[1] += 4.905*api.RULE['flightS']
    for k in range(api.END+1):
        bend,pitch,gaze,angle,z,yaw = sample(STEPS,k)
        hip,body,head,hand,ball = arc(k)
        if 38<k<release:
            a = arc(38)[-1]
            t = (k-38)/(release-38)
            ball = a+(tip-a)*t*t*(3-2*t)+(release-38)*t*(1-t)*((1-t)*(a-arc(37)[-1])-t*v/api.FPS)
            ball[1] += .08*16*(t*(1-t))**2
        grips.append(transform(ball,hand))
        torso = hip+body@[0,.3-.085*bend,.105*bend]
        frame = [transform(head,turn(1,yaw*.32)@turn(0,gaze)),transform(torso,body),
                 transform(hip,turn(1,yaw*.42)@turn(0,pitch*.33))]
        for side in (1,-1):
            # Both contact planes remain fixed relative to the local ice.
            # Release into a forward sweep, then open up and drop the hands.
            palm = ball+hand@[side*.48,-.765,.02]
            wrist = hand@turn(2,side*36.87)@turn(0,-90)
            if k>release:
                t = ease(release,48,k)
                rest = ease(49,65,k)
                follow = np.array([side*(.43+.19*t),.35+.42*(1-t),z+.89])
                palm = palm*(1-t)+follow*t
                palm = palm*(1-rest)+(hip+bones[0,3 if side==1 else 4,:3,3]-[0,.4,0])*rest
                wrist = hand@turn(2,side*36.87*(1-t))@turn(0,-90) if k<48 else turn(0,(angle-90)*(1-rest))
            frame.append(transform(palm,wrist))
        for side in (1,-1):
            back = side==1
            step = ease(39 if back else 36,48 if back else 46,k)
            brace = ease(12,24,k)*(1-step)
            recover = ease(54 if back else 62,63 if back else 70,k)
            depth = (-.31 if back else .16)*brace+(.47 if back else 1.01)*step
            depth += (.52-(.47 if back else 1.01))*recover
            y = 4*step*(1-step)*(.31 if back else .19)+4*recover*(1-recover)*.085
            y += .06*4*brace*(1-brace) if k<24 else 0
            frame.append(transform([side*(.20+.08*brace),y,depth],turn(1,side*14*brace)))
        # The occupied slot stays the same. Its display is carried across
        # the shoulder, then returns to the left palm on recovery.
        head_cells = parts[0][:,:3]*.05@frame[0][:3,:3].T+head
        depth = max(.45,-((head_cells-hip)@body[:,2]).min()+.045)
        back = hip+body@[0,.28-.085*bend,-depth-thickness*.5]
        left = frame[4][:3,3]
        restore = ease(59,69,k)
        orient = turn(1,yaw*(1-restore))@turn(0,pitch*(1-restore))@turn(2,-32*(1-restore))
        # The cropped avatar is shorter than the tool mount during a deep
        # arch. Slide up the plane of the back rather than through the snow.
        floor = back[1]+np.min(handle@orient[1])*tool['pitch']-.5*tool['pitch']*sum(abs(orient[1]))
        back += body[:,1]*max(0,(.045-floor)/body[1,1])
        place = left+[-.025,0,-.025]-orient@grip
        # Travel around the left shoulder before crossing the body plane.
        sweep = ease(59,62,k)*(1-ease(66,69,k))
        around = ease(62,66,k)
        tool_pos = back*(1-around)+place*around
        tool_pos[0] += (-.76-tool_pos[0])*sweep
        tool_pos[1] += (hip[1]+.32-tool_pos[1])*sweep
        # Only a character who has a back-mounted tool reaches around.
        # Once the handle leaves the back, its path is owned by the palm.
        reach = ease(50,55,k)
        pickup = ease(55,59,k)
        via = hip+np.array([-.76,.14,-.04])
        draw = left*(1-reach)+via*reach
        draw = draw*(1-pickup)+(tool_pos+orient@grip+[.025,0,.025])*pickup
        draw_hand.append(transform(draw,turn(0,(angle-90)*(1-ease(49,55,k))) if k>49 else frame[4][:3,:3]))
        frame.append(transform(tool_pos,orient))
        frame.append(transform(left+[0,.04,.16]))
        frames.append(frame)
    frames,grips = np.asarray(frames),np.asarray(grips)
    assert np.isfinite(frames).all() and np.allclose(np.linalg.det(frames[:,:,:3,:3]),1)
    assert np.allclose(grips[release,:3,3],tip)
    assert np.allclose(tip+v*api.RULE['flightS']-[0,4.905*api.RULE['flightS']**2,0],goal)
    export(api,raw['visible'],frames[:,:7],names)
    return dict(parts=[p.tolist() for p in parts],tool=tool,other=other,restore=69,
                drawHand=api.packed(np.array(draw_hand).transpose(0,2,1),'<f4'),
                frames=api.packed(frames.transpose(0,1,3,2),'<f4'),
                grips=api.packed(grips[:release+1].transpose(0,2,1),'<f4'))


def export(api,parts,frames,names):
    # Rigid independent body segments, matching the live avatar. Keep the
    # item sockets and temporary effects out of the character's geometry.
    buf = bytearray()
    doc = dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=list(range(len(names))))],
               nodes=[],meshes=[],bufferViews=[],accessors=[])
    def add(v,kind,limits=False):
        values = np.ascontiguousarray(v,dtype='<f4')
        index = len(doc['accessors'])
        a = dict(bufferView=index,componentType=5126,count=len(values),type=kind)
        if limits:
            a.update(min=values.reshape(len(values),-1).min(0).tolist(),max=values.reshape(len(values),-1).max(0).tolist())
        doc['accessors'].append(a)
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=values.nbytes))
        buf.extend(values.tobytes())
        return index
    time = add(np.arange(len(frames))/api.FPS,'SCALAR',True)
    channels,samplers = [],[]
    for i,part in enumerate(parts):
        words = np.frombuffer(b64decode(part['cells']),'<u4').reshape(part['size'],order='F')
        palette,indices = np.unique(words,return_inverse=True)
        assert palette[0]==0
        xyz,quads,colors = voxel_source.boundaries(indices.reshape(words.shape),palette[1:].view('u1').reshape(-1,4))
        pos = (xyz[quads.reshape(-1,4)[:,[0,1,2,2,3,0]]]+part['origin'])*.05
        normal = np.cross(pos[:,1]-pos[:,0],pos[:,2]-pos[:,0])/.0025
        c = colors[:,:3]/255.
        linear = np.where(c<.04045,c/12.92,((c+.055)/1.055)**2.4)
        attrs = dict(POSITION=add(pos.reshape(-1,3),'VEC3',True),NORMAL=add(normal.repeat(6,axis=0),'VEC3'),
                     COLOR_0=add(linear.repeat(6,axis=0),'VEC3'))
        doc['meshes'].append(dict(primitives=[dict(attributes=attrs)]))
        doc['nodes'].append(dict(name=names[i],mesh=i))
        quats = [api.quaternion(r) for r in frames[:,i,:3,:3]]
        for j in range(1,len(quats)):
            if quats[j]@quats[j-1]<0:
                quats[j] *= -1
        for name,idx in [('translation',add(frames[:,i,:3,3],'VEC3')),('rotation',add(quats,'VEC4'))]:
            channels.append(dict(sampler=len(samplers),target=dict(node=i,path=name)))
            samplers.append(dict(input=time,output=idx,interpolation='LINEAR'))
    doc.update(animations=[dict(name='PlayerFrostBomb',channels=channels,samplers=samplers)],buffers=[dict(byteLength=len(buf))])
    desc = json.dumps(doc,separators=(',',':')).encode()
    desc += b' '*(-len(desc)%4)
    path = 'Animations/PlayerFrostBomb.glb'
    blob = struct.pack('<4sIIII',b'glTF',2,28+len(desc)+len(buf),len(desc),0x4e4f534a)+desc+struct.pack('<I4s',len(buf),b'BIN\0')+buf
    (api.HERE/path).write_bytes(blob)
    doc,raw = api.read_glb(path)
    for i,s in enumerate(samplers):
        keys = api.array(doc,raw,s['output'])
        expected = frames[:,i//2]
        if i%2:
            assert np.allclose([api.matrix(q) for q in keys],expected[:,:3,:3],atol=1e-6)
        else:
            assert np.allclose(keys,expected[:,:3,3])
