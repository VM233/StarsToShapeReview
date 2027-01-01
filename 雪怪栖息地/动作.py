"""把同一套 5 cm 刚性骨架的 GLB 转成试验页原格面与原始帧。"""
import json
import struct
from pathlib import Path
import numpy as np

BEAST = Path(__file__).resolve().parent.parent/'霜背雪怪'
SPEC = json.loads((BEAST/'Gameplay.json').read_text('utf-8'))
CLIPS = [('Nap', '伏睡', 18), ('Idle', '站立', 0), ('Alert', '张臂示警', 25), ('Feed', '捧雪', 31)]


def load(path):
    f = path.read_bytes()
    length = struct.unpack_from('<I', f, 12)[0]
    gltf = json.loads(f[20:20+length])
    assert f[:4] == b'glTF' and len(gltf['skins']) == len(gltf['animations']) == 1

    def read(i):
        a = gltf['accessors'][i]
        b = gltf['bufferViews'][a['bufferView']]
        size = {'VEC3':3,'VEC4':4,'SCALAR':1,'MAT4':16}[a['type']]
        dtype = {5126:'<f4',5123:'<u2',5121:'u1'}[a['componentType']]
        assert not b.get('byteStride') and not a.get('sparse')
        offset = length + 28 + b.get('byteOffset', 0) + a.get('byteOffset', 0)
        return np.frombuffer(f, dtype, a['count']*size, offset).reshape(-1, size)

    primitive, = gltf['meshes'][0]['primitives']
    attrs = {k: read(i) for k, i in primitive['attributes'].items()}
    position, normals = attrs['POSITION'], attrs['NORMAL']
    color = attrs['COLOR_0']
    assert color.dtype == np.uint16 and (color[:, 3] == 65535).all()
    rgb = color[:, :3] / 65535.
    palette, colors = np.unique(np.round(255*np.where(rgb <= .0031308, 12.92*rgb,
        1.055*rgb**(1/2.4)-.055)).astype('uint8'), axis=0, return_inverse=True)
    rgbid = colors.reshape(-1)
    bone = attrs['JOINTS_0'][:,0]
    assert np.all(attrs['WEIGHTS_0'] == [1,0,0,0])
    indices = read(primitive['indices']).reshape(-1,3)
    assert all(not np.ptp(a[indices], axis=1).any() for a in [normals, rgbid, bone])
    cells = np.rint(position*20).astype('i2')
    assert np.allclose(position*20, cells, atol=.00001)
    corners = cells[indices]
    lo, hi = corners.min(axis=1), corners.max(axis=1)
    axis = np.argmax(abs(normals), axis=1)
    side = axis*2 + (normals.sum(axis=1)>0)
    a = indices[:,0]
    # Blender can reorder triangles. A rectangular face has two halves
    # with the same bounds, pigment, outward normal and rigid joint.
    records = np.column_stack([lo, hi, rgbid[a], bone[a]*8+side[a]]).astype('<i2')
    quads, counts = np.unique(records, axis=0, return_counts=True)
    assert np.all(counts==2) and np.all((hi==lo).sum(axis=1)==1)
    assert np.all((hi-lo)[np.arange(len(a)),axis[a]]==0)
    assert np.allclose(abs(normals).sum(axis=1), 1) and len(quads)<=8192

    skin = gltf['skins'][0]
    joints = skin['joints']
    assert len(joints)<=24 and bone.max()<len(joints)
    bind = read(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
    anim = gltf['animations'][0]
    times = read(anim['samplers'][0]['input']).ravel()
    frames = len(times)
    assert 1 < frames <= 120 and np.allclose(times, np.arange(frames)/24)
    tracks = {}
    for chan in anim['channels']:
        sampler = anim['samplers'][chan['sampler']]
        assert np.array_equal(read(sampler['input']).ravel(), times)
        target = chan['target']
        tracks[target['node'],target['path']] = read(sampler['output']).astype('d')
    result = np.zeros((frames,len(joints),4,4))
    pivot = []

    def visit(node,parent):
        n = gltf['nodes'][node]
        assert 'scale' not in n
        t = tracks.get((node,'translation'), n.get('translation',[0,0,0]))
        q = tracks.get((node,'rotation'), n.get('rotation',[0,0,0,1]))
        rot = np.broadcast_to(q, (frames,4))
        x,y,z,w = (rot/np.linalg.norm(rot,axis=1,keepdims=True)).T
        local = np.tile(np.eye(4), (frames,1,1))
        local[:,:3,:3] = np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                                    [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                                    [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]).transpose(2,0,1)
        local[:,:3,3] = t
        world = parent@local
        j = joints.index(node)
        result[:,j] = world@bind[j]
        if n['name']=='Head':
            pivot.extend(world[0,:3,3])
        for child in n.get('children',[]):
            visit(child,world)
    visit(skin['skeleton'],np.eye(4))
    # Test the actual vertex extremes before choosing the sole ground plane.
    assert np.allclose(np.linalg.det(result), 1, atol=.0001)
    low = np.full((frames,3), np.inf)
    high = -low
    for j in np.unique(bone):
        v = position[bone==j]
        poses = v @ result[:,j,:3,:3].transpose(0,2,1) + result[:,j,None,:3,3]
        low = np.minimum(low,poses.min(axis=1))
        high = np.maximum(high,poses.max(axis=1))
    assert np.ptp(low[:,1]) < .09
    result[:,:,1,3] -= low[:,1,None]
    high[:,1] -= low[:,1]
    low[:,1] = 0
    print(path.stem, len(quads), 'head',np.round(pivot,2), 'bounds',low.min(axis=0).round(3), high.max(axis=0).round(3))
    return quads,palette,result.transpose(0,1,3,2).astype('<f4'),low.min(axis=0),high.max(axis=0)


def resident(pack):
    clips, parts = [], []
    lo,hi = np.zeros(3),np.zeros(3)
    for name, label, still in CLIPS:
        faces, palette, matrices, minimum, maximum = load(BEAST/'Animations'/(name+'.glb'))
        if not parts:
            original = faces,palette
            parts.append(faces.tobytes())
        assert np.array_equal(original[0], faces) and np.array_equal(original[1],palette)
        parts.append(matrices.tobytes())
        clips.append(dict(id=name.lower(),name=label,frames=len(matrices),still=still))
        lo,hi = np.minimum(lo,minimum),np.maximum(hi,maximum)
    return dict(**pack('原格动作',b''.join(parts)), name=SPEC['localization']['ui.creature_frostback']['zh-CN'],
                colors=palette.tolist(),joints=matrices.shape[1],faces=len(faces),clips=clips,
                fps=24,cellMm=50,bounds=np.r_[np.floor(lo*100)/100,np.ceil(hi*100)/100].tolist())


if __name__=='__main__':
    print(resident(lambda n,b:{'n':len(b)}))
