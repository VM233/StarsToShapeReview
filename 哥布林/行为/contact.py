"""Compare posed surface samples with the actual layered camp VOX solids, without the debug figures."""
import sys
from functools import lru_cache
import json

import numpy as np
from rig import ROOT, CAMP
from motion import rotate


@lru_cache(None)
def structure(site):
    sys.path.insert(0,str(ROOT/'Tools/ItemPreview'))
    from structures import read_scene
    data = json.loads((CAMP/'camp-data.js').read_text('utf8').split('=',1)[1].strip('; \r\n'))[site-1]
    layers,_,mm,_ = read_scene(CAMP/'模型'/(data['name']+'.vox'),100000)
    assert mm==100 and {g['name'] for g in layers}==set(data['layers'].values())
    parts = [g for g in data['parts'] if g['key'] in data['layers']]
    base = np.min([g['lo'] for g in parts],axis=0) + [13,-12,0]
    points = {layer['name']:layer['_source'][0][:,[0,2,1]].astype('i4')+base for layer in layers}
    solid = np.zeros((128,128,128),np.uint8)
    for i,group in enumerate(parts,1):
        coords = points[data['layers'][group['key']]]
        solid[tuple((coords+64).T)] = i
    return solid, [None]+[g['key'] for g in parts]


def samples(r):
    """Rasterize the centres of all exposed voxel squares and move halfway inside the owning voxel."""
    per = {}
    triangles = r.points[r.ix].reshape(-1,3,3)
    for tri,j in zip(triangles,r.joints[r.ix[::3]]):
        a,b,c = tri
        n = np.cross(b-a,c-a)
        axis = np.argmax(abs(n))
        u,v = (axis+1)%3,(axis+2)%3
        p,q = tri.min(0),tri.max(0)
        for x in np.arange(p[u]+.5,q[u]):
            for y in np.arange(p[v]+.5,q[v]):
                w = a.copy()
                w[u],w[v] = x,y
                if all(((end[u]-start[u])*(y-start[v])-(end[v]-start[v])*(x-start[u]))*n[axis]>=0
                       for start,end in [(a,b),(b,c),(c,a)]):
                    w[axis] -= .5*np.sign(n[axis])
                    per.setdefault(j,set()).add(tuple(w))
    return {j:np.array(list(pts)) for j,pts in per.items()}


def world(r, local, at, yaw):
    m = r.world(local) @ r.inv
    rot = rotate(0,0,yaw)
    if rot.ndim==3:
        rot = rot[:,None]
    m[:,:,:3] = rot @ m[:,:,:3] * .5
    m[:,:,:3,3] += np.broadcast_to(at,(len(m),3))[:,None]
    return m


def collision(site, r, local, at, yaw, per=None):
    solid, names = structure(site)
    m = world(r,local,at,yaw)
    result = {}
    for j, pts in (per or samples(r)).items():
        p = pts @ m[:,j,:3,:3].transpose(0,2,1) + m[:,j,:3,3,None].transpose(0,2,1)
        ijk = np.floor(p+1e-6).astype('i4')
        valid = np.all((ijk>=-64)&(ijk<64),axis=-1)
        hit = solid[tuple(((ijk+64)%128).transpose(2,0,1))]*valid
        for idx in np.unique(hit):
            if not idx:
                continue
            frame,point = np.where(hit==idx)
            q = ijk[frame,point]
            result[(r.names[j],names[idx])] = (frame, q)
    return result


def brief(collisions):
    return {k[0]+'/'+k[1]:(int(t.min()),int(t.max()),len(t),q.min(0).tolist(),q.max(0).tolist())
            for k,(t,q) in collisions.items()}
