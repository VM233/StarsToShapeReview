"""Check the browser's actual motion packets and its branch choices against the stored 10 cm solids."""
from base64 import b64decode
from functools import lru_cache
import gzip
import json
import subprocess
from types import SimpleNamespace

import numpy as np
from rig import CAMP, HERE, Rig
from motion import rotate
from contact import samples, structure


def report():
    return json.loads(subprocess.check_output(['node',str(HERE/'review.cjs'),'--contacts']))


def face_solid(encoded):
    faces=np.frombuffer(b64decode(encoded),'u1').reshape(-1,12).astype('i4')
    out=np.zeros((128,128,128),'i1')
    # Reconstruct each row from its entering (-X) and leaving (+X) faces.
    for side in (0,1):
        p=faces[faces[:,3]==side,:3]+[side-64,-64,48]
        inside=np.all((p>=0)&(p<128),axis=1)
        np.add.at(out,tuple(p[inside].T),1 if side==0 else -1)
    row=np.cumsum(out,axis=0,dtype='i2')
    assert row.max()==1 and row.min()==0
    return np.argwhere(row)-64


@lru_cache(None)
def layer_data():
    s=(CAMP/'visitor-data.js').read_text('utf8')
    actor=json.loads(gzip.decompress(b64decode(s.split("'")[1])))
    trunk=face_solid(s.split("'")[3])
    site=json.loads((CAMP/'camp-data.js').read_text('utf8').split('=',1)[1].strip('; \r\n'))[0]
    fence,=[g for g in site['parts'] if g['key']=='fence']
    buf=gzip.decompress(b64decode(site['faces']))
    import base64
    a=fence['first']*12
    border=face_solid(base64.b64encode(buf[a:a+12*fence['n']]))
    return actor,trunk,border


@lru_cache(None)
def actors(name):
    if name=='Lumi':
        a=layer_data()[0]
        g=a['mesh']
        def field(key,dtype):
            return np.frombuffer(b64decode(g[key]),dtype)
        r=SimpleNamespace(points=field('points','<f4').reshape(-1,3)[:,[0,2,1]].astype(float).round(5),
            ix=field('indices','<u2'),joints=field('joints','u1'),names=g['segments'])
    else:
        a=json.loads((HERE/(name+'.poses.json')).read_text('utf8'))
        r=Rig(name)
    c={k:np.frombuffer(b64decode(z['data']),'<f4').reshape(-1,a['mesh']['count'],16)
       for k,z in a['clips'].items()}
    return r.names,c,samples(r)


def matrices(entries):
    name=entries[0][0]
    names,c,per=actors(name)
    row=np.stack([c[key][f] for _,key,f,*_ in entries])
    if name=='Lumi':
        row[:,5:]=np.array([entry[-1] for entry in entries]).reshape(-1,2,16)
    m=row.reshape(len(entries),len(names),4,4).swapaxes(-1,-2).astype(float)
    m=m[:,:,[0,2,1],:][:,:,:,[0,2,1,3]]
    rot=rotate(z=np.array([a[4] for a in entries]))
    m=.5*rot[:,None]@m
    m[:,:,:,3]+=np.array([a[3] for a in entries])[:,None,:]
    return names,per,m


def labels_for(site):
    _,names=structure(site)
    return [*names,'fence','tree']


def prepare(rep):
    # Include the complete structures, even when a blocked example removes part of a layer.
    base,_=structure(rep['site'])
    solid=np.zeros((192,192,192),'u1')
    def add(xyz,n):
        p=xyz+96
        p=p[np.all((p>=0)&(p<192),axis=1)]
        solid[tuple(p.T)]=n
    pts=np.argwhere(base)-64
    add(pts+[-13,12,0],base[tuple((pts+64).T)])
    _,trunk,fence=layer_data()
    labels=labels_for(rep['site'])
    assert len(set(labels))==len(labels)<=256
    if rep['warning']:add(fence,labels.index('fence'))
    if rep.get('trunk'):add(trunk+rep['trunk'],labels.index('tree'))
    return solid,labels


def check(rep,pairs=True,compact=False):
    flags={}
    solid,labels=prepare(rep)
    total=rep['frames']
    # Shared 5 cm samples flag possible contact between two moving characters.
    occupied=np.zeros((320,320,160),'u1') if pairs else None
    people=[]
    for entries in zip(*rep['poses']):
        name=entries[0][0]
        names,per,m=matrices(entries)
        cloud=[]
        parts=[]
        for j,pts in per.items():
            p=pts.astype('f4')@m[:,j,:,:3].transpose(0,2,1).astype('f4')+m[:,j,None,:,3].astype('f4')
            ijk=np.floor(p+96.00001).astype('i4')
            matter=solid[tuple(ijk.transpose(2,0,1))]
            if np.any(matter):
                for what in np.unique(matter[matter>0]):
                    ff,col=np.where(matter==what)
                    for key in set(entries[t][1] for t in ff):
                        ok=np.array([entries[t][1]==key for t in ff])
                        at=ff[ok]
                        k=(name,key,labels[what])
                        if k not in flags:flags[k]=[total,0,0,set()]
                        val=flags[k]
                        val[0]=min(val[0],int(at.min()))
                        val[1]=max(val[1],int(at.max()))
                        val[2]+=len(at)
                        val[3].add(names[j])
            if pairs:
                cloud.append(p)
                parts.extend([names[j]]*len(pts))
        if pairs:people.append((name,entries,np.concatenate(cloud,axis=1),np.array(parts)))
    if pairs:
        for i,(name,entries,p,parts) in enumerate(people):
            for other,_,q,qparts in people[:i]:
                close=np.all((p.min(1)<q.max(1))&(p.max(1)>q.min(1)),axis=-1)
                for t in np.where(close)[0]:
                    a,b=[tuple((np.floor(v[t]*2).astype('i4')+[160,160,32]).T) for v in (p,q)]
                    occupied[b]=1
                    overlap=occupied[a]
                    occupied[b]=0
                    n=int(overlap.sum())
                    if n<2:continue
                    k=(name,entries[t][1],other)
                    if k not in flags:flags[k]=[total,0,0,set()]
                    v=flags[k];v[0]=min(v[0],int(t));v[1]=max(v[1],int(t));v[2]+=n
                    v[3].update(parts[overlap>0].tolist())
    if flags and not compact:
        print(rep['site'],rep['b'],', '.join(f"{a}/{b}×{c} {lo}-{hi} ({count}) {'+'.join(sorted(parts))}" for (a,b,c),(lo,hi,count,parts) in flags.items()))
    return flags


def sight(rep):
    solid,_=prepare(rep)
    def points(track,parts):
        names,per,m=matrices(track)
        result=[]
        for part in parts:
            j=names.index(part)
            centre=per[j].mean(axis=0)
            result.append(m[:,j,:,:3]@centre+m[:,j,:,3])
        return np.stack(result,axis=1)
    team=list(zip(*rep['poses']))
    eyes=points(team[0 if rep['site']==2 else 1],('EyeLeft','EyeRight'))
    target=points(team[-1],('Head',))
    samples=np.linspace(0,1,481)[None,None,:,None]
    segments=eyes[:,:,None,:]*(1-samples)+target[:,:,None,:]*samples
    hit=solid[tuple(np.floor(segments+96).astype('i4').transpose(3,0,1,2))]
    return hit.max(axis=-1),eyes,target


def verify_scene(rep):
    flags=check(rep,compact=True)
    if rep['site']==2 and rep['b']=='fight':
        # The outgoing arrow alone lodges in the real fence from frames 20 to 22.
        start=next(i for i,frame in enumerate(rep['poses']) if frame[0][1]=='HighShot')
        arrow=flags.pop(('Yewbow','HighShot','fence'))
        assert arrow[:2]==[start+19,start+21] and arrow[3]=={'Arrow'}
    assert not flags,(rep['site'],rep['b'],flags)
    if rep['warning']:
        t,n=rep['warning']
        hit,_,_=sight(rep)
        assert not np.any(hit[t]),(rep['site'],rep['b'],'initial sight')
        if rep['b']=='lost':
            blocked=(hit[t:]==labels_for(rep['site']).index('tree')).all(axis=1)
            assert not blocked[:n].any() and blocked[n:].all(),(rep['site'],'eye rays')
        else:
            assert not np.any(hit[t:]),(rep['site'],'obstruction')
        if rep['b']=='withdraw':
            y=[p[-1][3][1] for p in rep['poses'][t:]]
            assert y[n-1]>-21.5 and y[n]<=-21.5 and y[-1]==-37
    if rep['site']==4:
        # A clear collision test alone would accept an empty bed. Check the seated
        # body's bottom face against the actual straw for every sleeping pose.
        resting=[pair[0] for pair in rep['poses'] if pair[0][1]=='Curl']
        if resting:
            solid,labels=prepare(rep)
            names,per,m=matrices(resting)
            j=names.index('Body')
            p=per[j]@m[:,j,:,:3].transpose(0,2,1)+m[:,j,None,:,3]
            low=p[:,:,2].min(axis=1,keepdims=True)
            # Samples lie 2.5 cm inside each rigid 5 cm cell. Probe just below that face.
            probe=np.floor(p+[96,96,96-.26]).astype('i4')
            underneath=solid[tuple(probe.transpose(2,0,1))]
            on_bed=(underneath==labels.index('rack')) & np.isclose(p[:,:,2],low)
            assert np.all(on_bed.any(axis=1)),(rep['site'],rep['b'],'straw support')
        elif rep['b']=='daily':
            raise AssertionError('missing sleep pose')
    if rep['b']=='daily' and rep['site']==2:
        from climb import MARKS
        solid,_=prepare(rep)
        entries=list(zip(*rep['poses']))[0]
        names,per,m=matrices(entries)
        for i,t in enumerate(MARKS):
            j=names.index(('LeftFoot','RightFoot')[i%2])
            for f in (t,len(m)-1-t):
                pts=per[j]@m[f,j,:,:3].T+m[f,j,:,3]
                low=pts[abs(pts[:,2]-pts[:,2].min())<.001]-[0,0,.26]
                assert np.any(solid[tuple((np.floor(low)+96).astype('i4').T)]),(f,'foot support')
    if rep['b']=='daily' and rep['site']==3:
        entries=list(zip(*rep['poses']))[0]
        names,per,m=matrices(entries)
        j=names.index('HandRight')
        from duty import cord, GRIP, PULL_END
        for t in range(GRIP-1,PULL_END):
            pts=per[j]@m[t,j,:,:3].T+m[t,j,:,3]
            # Points are in the scene, with the stand translated (-13,12) from the model.
            grasp=np.array([-4.5,11,13.22])+cord(np.array([t]))[0]
            assert abs(pts[:,1].max()+.25-grasp[1])<.01,(t,'palm contact')
            assert np.all(np.min(pts,axis=0)-.251<=grasp) and np.all(np.max(pts,axis=0)+.251>=grasp)


if __name__=='__main__':
    table=report()
    failed=[]
    for rep in table:
        try:verify_scene(rep)
        except (KeyError,AssertionError) as e:
            print(rep['site'],rep['b'],e,flush=True)
            failed.append(rep['b'])
    print(len(table),'branches,',sum(a['frames'] for a in table),'frames,',len(failed),'need inspection')
    assert not failed
