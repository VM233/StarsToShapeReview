"""Read the extracted, single-weight goblin rig. Math here is in 5 cm cells, Z up, -Y forward."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import json
import struct

import numpy as np

HERE = Path(__file__).resolve().parent
CLAN = HERE.parent
CAMP = CLAN.parent / '哥布林营地'
ROOT = CLAN.parents[2]
FPS = 24
# Columns transform GLB Y-up coordinates to authoring coordinates. The terminal looks down +Z.
TO_ART = np.eye(4)
TO_ART[:3, :3] = [[1,0,0], [0,0,-1], [0,1,0]]
TO_VIEW = np.eye(4)[[0,2,1,3]]


def encode(array, t='<f4'):
    return b64encode(np.asarray(array, dtype=t).tobytes()).decode('ascii')


def read_glb(path):
    raw = path.read_bytes()
    magic, ver, total, length, fmt = struct.unpack_from('<4sIII4s', raw)
    assert (magic,ver,total,fmt) == (b'glTF',2,len(raw),b'JSON')
    tree = json.loads(raw[20:20+length])
    chunk = raw[28+length:]
    assert len(chunk) == tree['buffers'][0]['byteLength']
    return tree, chunk


def access(tree, chunk, i):
    a = tree['accessors'][i]
    v = tree['bufferViews'][a['bufferView']]
    t = {5126:'<f4',5121:'u1',5123:'<u2',5125:'<u4'}[a['componentType']]
    n = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
    assert v.get('byteStride', n*np.dtype(t).itemsize) == n*np.dtype(t).itemsize
    return np.frombuffer(chunk, t, a['count']*n, v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,n)


def matrix(q):
    """glTF quaternion in xyzw order."""
    x,y,z,w = np.moveaxis(q/np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    def row(*vals):
        return np.stack(vals, axis=-1)
    return np.stack([row(1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)),
                     row(2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)),
                     row(2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y))], axis=-2)


def xyzw(rot):
    # Select the largest diagonal in 4 q q^T to remain well-conditioned at a half turn.
    a,b,c,d,e,f,g,h,i = np.moveaxis(rot.reshape((-1,9)), 1, 0)
    terms = np.array([[1+a-e-i, b+d, c+g, h-f], [b+d, 1-a+e-i, f+h, c-g],
                      [c+g, f+h, 1-a-e+i, d-b], [h-f, c-g, d-b, 1+a+e+i]]).transpose(2,0,1)
    q = terms[np.arange(len(terms)),np.argmax(np.diagonal(terms,axis1=1,axis2=2),axis=1)]
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    q = q.reshape((*rot.shape[:-2],4))
    # Keep the same hemisphere between adjacent samples, independently per joint.
    flip = np.sum(q[1:]*q[:-1], axis=-1) < 0
    q[1:] *= np.cumprod(np.where(flip, -1, 1),axis=0)[...,None]
    return q


def origin(name):
    return next(CLAN.glob('0*/'+name+'.glb'))


class Rig:
    def __init__(self, name):
        self.name = name
        self.path = origin(name)
        self.info = json.loads(self.path.with_suffix('.json').read_text('utf8'))
        tree, chunk = read_glb(self.path)
        self.skeleton = self.path.with_name(name+'_Rig.glb')
        template, meshbin = read_glb(self.skeleton)
        assert all(template[k]==tree[k] for k in ('skins','nodes','meshes'))
        skin, = tree['skins']
        self.nodes = skin['joints']
        self.names = [tree['nodes'][n]['name'] for n in self.nodes]
        self.n = len(self.names)
        self.j = {key:i for i,key in enumerate(self.names)}
        self.p = np.array([self.j.get(self.info['parents'][key], -1) for key in self.names])
        assert self.p[0] == -1 and np.all((self.p[1:]>=0) & (self.p[1:]<np.arange(1,self.n)))
        self.pivots = np.array([self.info['bindPivotsInCells'][key] for key in self.names],float)
        self.bind = np.tile(np.eye(4), (self.n,1,1))
        self.bind[1:,:3,3] = self.pivots[1:] - self.pivots[self.p[1:]]
        self.inv = np.tile(np.eye(4), (self.n,1,1))
        self.inv[:,:3,3] = -self.pivots
        prim, = tree['meshes'][0]['primitives']
        def read(key):
            idx = prim['indices'] if key=='indices' else prim['attributes'][key]
            a = access(tree, chunk, idx)
            assert np.array_equal(a, access(template, meshbin, idx)), key
            return a
        raw = (read('POSITION')*20) @ TO_ART[:3,:3].T
        assert np.max(abs(raw - np.rint(raw))) < 1e-4
        self.points = np.rint(raw)
        self.joints = read('JOINTS_0')[:,0]
        self.ix = read('indices').ravel()
        assert self.ix.max() < 65536 and np.all(read('WEIGHTS_0') == [1,0,0,0])
        linear = read('COLOR_0') / 65535.
        srgb = np.where(linear <= .0031308, 12.92*linear, 1.055*linear**(1/2.4)-.055)
        self.rgba = np.rint(srgb*255).astype('u1')
        tris = self.rgba[self.ix].reshape(-1,3,4)
        assert np.all(tris == tris[:, :1]) and np.all(self.rgba[:,3] == 255)
        assert np.all(np.ptp(self.joints[self.ix].reshape(-1,3),axis=1)==0)
        # All source triangles are axis aligned, including the equipment.
        assert np.all((np.ptp(self.points[self.ix].reshape(-1,3,3),axis=1)==0).sum(1)==1)
        self.parts = {i:np.unique(self.points[self.joints==i],axis=0)
                      for i in np.unique(self.joints)}
        self.original = self.read_actions(self.path)

    def read_actions(self, path):
        tree, data = read_glb(path)
        assert tree['skins'][0]['joints']==self.nodes
        node = {n:i for i,n in enumerate(self.nodes)}
        clips = {}
        for a in tree['animations']:
            frames = a['extras']['frames']
            assert a['extras']['fps']==FPS
            loc = np.tile(self.bind, (frames,1,1,1))
            loc[:,0] = TO_ART.T @ loc[:,0]
            for channel in a['channels']:
                target = channel['target']
                index = node[target['node']]
                curve = a['samplers'][channel['sampler']]
                if a['name']=='HighShot':
                    assert curve['interpolation']==('STEP' if self.names[index]=='Arrow' else 'LINEAR')
                time = access(tree,data,curve['input']).ravel()
                assert len(time)==frames and np.allclose(time*FPS,np.arange(frames),atol=.0001)
                v = access(tree,data,curve['output']).astype(float)
                if target['path']=='rotation':
                    loc[:,index,:3,:3] = matrix(v)
                elif target['path']=='translation':
                    loc[:,index,:3,3] = 20*v
                else:
                    assert target['path']=='scale' and np.max(abs(v-1))<1e-5
            loc[:,0] = TO_ART @ loc[:,0]
            clips[a['name']] = loc
        return clips

    def world(self, local):
        m = local.copy()
        for j in range(1,self.n):
            m[...,j,:,:] = m[...,self.p[j],:,:] @ m[...,j,:,:]
        return m

    def bounds(self, skins):
        lo, hi = [], []
        for j, points in self.parts.items():
            m = skins[:,j]
            v = (m[:,:3,:3] @ points.T + m[:,:3,3:4])
            lo.append(v.min(axis=(0,2)))
            hi.append(v.max(axis=(0,2)))
        return np.stack([np.min(lo,0),np.max(hi,0)])

    def pose_pack(self, clips, sources):
        meta = {s.relative_to(CLAN).as_posix():sha256(s.read_bytes()).hexdigest() for s in sources}
        mesh = dict(count=self.n,points=encode(self.points[:,[0,2,1]]),joints=encode(self.joints,'u1'),
                    indices=encode(self.ix,'<u2'),colors=encode(self.rgba[self.ix],'u1'))
        table = {}
        for name, action in clips.items():
            skins = self.world(action) @ self.inv
            ortho = skins[:,:,:3,:3]
            assert np.max(abs(ortho.swapaxes(-2,-1) @ ortho - np.eye(3))) < 1e-5
            view = TO_VIEW @ skins @ TO_VIEW
            bounds = self.bounds(skins)[:,[0,2,1]].ravel().round(5).tolist()
            table[name] = dict(frames=len(skins),bounds=bounds,data=encode(view.swapaxes(2,3)))
        return dict(version=1,fps=FPS,sources=meta,mesh=mesh,clips=table)

    def write_glb(self, clips, loops, target):
        """Export new takes on the exact extracted skin. No remeshing, rest pose edits, or scaling."""
        tree, binary = read_glb(self.skeleton)
        out = bytearray(binary)
        actions = tree['animations'] = []
        def column(v, t):
            i = len(tree['accessors'])
            data = np.asarray(v,dtype='<f4').tobytes()
            row = dict(bufferView=len(tree['bufferViews']),componentType=5126,count=len(v),type=t)
            if t=='SCALAR':
                row.update(min=[float(v.min())],max=[float(v.max())])
            tree['accessors'].append(row)
            tree['bufferViews'].append(dict(buffer=0,byteOffset=len(out),byteLength=len(data)))
            out.extend(data)
            return i
        for key, local in clips.items():
            anim = dict(name=key, channels=[],samplers=[],extras=dict(fps=FPS,loop=key in loops,frames=len(local)))
            actions.append(anim)
            source = column(np.arange(len(local),dtype='<f4')/FPS,'SCALAR')
            gl = local.copy()
            gl[:,0] = TO_ART.T @ gl[:,0]
            rot = xyzw(gl[:,:,:3,:3])
            for j, node in enumerate(self.nodes):
                for prop, values, kind in [('translation',gl[:,j,:3,3]/20,'VEC3'),('rotation',rot[:,j],'VEC4')]:
                    anim['channels'].append(dict(sampler=len(anim['samplers']),target=dict(node=node,path=prop)))
                    # A glTF sampler has one interpolation mode. Keep the exchanged arrow
                    # on the authored clock, never interpolate the lodged arrow back to the quiver.
                    mode='STEP' if key=='HighShot' and self.names[j]=='Arrow' else 'LINEAR'
                    anim['samplers'].append(dict(input=source,interpolation=mode,output=column(values,kind)))
        tree['buffers'][0]['byteLength'] = len(out)
        head = json.dumps(tree,ensure_ascii=False,separators=(',',':')).encode('utf8')
        head += b' '*(-len(head)%4)
        target.write_bytes(struct.pack('<4sIII4s', b'glTF',2,28+len(head)+len(out),len(head),b'JSON')+
                           head+struct.pack('<I4s',len(out),b'BIN\0')+out)
        saved = self.read_actions(target)
        assert set(saved)==set(clips)
        for k, frames in saved.items():
            assert np.max(abs(clips[k]-frames))<1e-4, (self.name,k)
        return saved
