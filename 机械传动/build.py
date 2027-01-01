"""Rebuild only this staged proposal with the project's own voxel readers and writers."""
from base64 import b64decode, b64encode
from pathlib import Path
import json
import math
import struct
import sys

import numpy as np
from models import HERE, PARTS, NAMES, WHEELS, WOOD, Model, carry, installation

ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT/'Tools'/d) for d in ('ItemPreview','TerrainPreview','')]
from harvest_drive import Installed
from catalogue import Project
from voxel_source import freeze, write_vox, ROUGH
from structures import read_scene
from CompileVoxelArt import grid_part, write_parts
from VoxelArchive import decode

FACE = [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]


def acquire(cache):
    if not (cache/'.verification-run').is_file() or not cache.is_relative_to(ROOT/'Logs/Verification'):
        raise ValueError('Use the current client Small verification directory')
    project=Project()
    request,info,issues,languages=project.request()
    targets={w+'_'+k for w in WOOD for k in NAMES}
    request['items']=[r for r in request['items'] if r['kind']=='MechanicalItemConfig']
    assert targets=={r['id'] for r in request['items']} and len(request['items'])==24
    assert all(not any(uid in issue for uid in targets) for issue in issues)
    assert info['rope'][1]['stackLimit']==64
    labels={}
    for row in request['items']:
        uid=row['id']
        wood,kind=uid.split('_',1)
        cfg=row['config']
        assert cfg['part']==NAMES.index(kind)
        assert cfg['storage']['hinge']['y']==.8
        labels[uid]={lang:info[uid][2][lang]['name'] for lang in languages}
    src={w:{} for w in WOOD}
    for row in Installed(cache).render(request):
        if 'error' in row:
            raise ValueError(row)
        w,kind=row['id'].split('_',1)
        x0,y0,z0=row['corner']
        assert row['mm']==100
        name=kind if row['index']==1 else kind+'_body'
        cells={(x+x0,y+y0-8,z+z0):(r,g,b,0 if tag==128 else tag)
               for x,y,z,r,g,b,tag in struct.iter_unpack('7B', b64decode(row['cells'],validate=True))}
        assert cells and all(c[3] in (0,2,8) for c in cells.values())
        src[w][name]=cells
    assert all(len(parts)==24 for parts in src.values())
    labels['spruce_rope_pulley']={'zh-CN':'云杉绳轮','en':'Spruce Pulley','ja':'トウヒの滑車'}
    labels['birch_rope_pulley']={'zh-CN':'白桦绳轮','en':'Birch Pulley','ja':'シラカバの滑車'}
    return src,labels


def neighbors(p):
    x,y,z=p
    for a,b,c in FACE:
        yield x+a,y+b,z+c


def dimensions(cells):
    low=[min(v) for v in zip(*cells)]
    end=[max(v)+1 for v in zip(*cells)]
    return low,[b-a for a,b in zip(low,end)]


def evaluate(uid,m,mm):
    cells={}
    for group,vs in m.groups.items():
        if cells.keys() & vs.keys():
            raise ValueError((uid,group,'intersecting layers',cells.keys()&vs.keys()))
        cells.update(vs)
        count=sum(q not in vs for p in vs for q in neighbors(p))
        if count>4096:
            raise ValueError((uid,group,'mesh budget',count))
    # A released caliper and a spinning drum must have independent clearance.
    islands=[set(cells)]
    if '制动鼓' in m.groups:
        drum=set(m.groups['制动鼓'])
        islands=[drum,set(cells)-drum]
        assert not any(q in drum for p in islands[1] for q in neighbors(p))
    for unseen in islands:
        todo=[unseen.pop()]
        while todo:
            for q in neighbors(todo.pop()):
                if q in unseen:
                    todo.append(q)
                    unseen.remove(q)
        if unseen:
            raise ValueError((uid,mm,'disconnected',len(unseen),min(unseen)))
    low,size=dimensions(cells)
    kind=uid.split('_',1)[1]
    if mm==50:
        assert max(size)<=16 and m.anchor in cells and len(m.groups)==1
    elif kind in WHEELS:
        assert size==[36,36,WHEELS[kind]+4]
        assert low[:2]==[-18,-18]
        assert all(j['motion']=='roll' for j in m.joints.values())
    else:
        assert max(size)<=16
    if kind not in ('piston_pump','water_wheel','wide_water_wheel') and mm==100:
        assert low[1]>=-6
    assert set(m.groups)==set(m.joints)
    assert all(c[3] in (0,1,2,8) for c in cells.values())
    return low,size


def compact(cells):
    return b64encode(b''.join(struct.pack('3b4B',*p,*ink) for p,ink in sorted(cells.items()))).decode()


def export(uid,m,mm):
    low,size=evaluate(uid,m,mm)
    state='物品' if mm==50 else '安装'
    base=state+'/'+uid
    vox=HERE/'VOX'/(base+'.vox')
    vfile=HERE/'VXM1'/(base+'.bytes')
    layers=[];parts=[];preview=[]
    for key,cells in m.groups.items():
        points=np.array(list(cells),'i4')
        inks=np.array(list(cells.values()),'u1')
        layers.append(dict(name=key,visible=True,_source=(points,inks)))
        colors={p:r | (g<<8) | (b<<16) | ((slot or 128)<<24) for p,(r,g,b,slot) in cells.items()}
        parts.append(grid_part(colors,m.anchor))
        preview.append(dict(name=key,**m.joints[key],data=compact(cells)))
    data,n=write_vox(freeze(dict(id=uid,mm=mm,layers=layers)))
    assert n<=255
    vox.parent.mkdir(exist_ok=True,parents=True)
    vox.write_bytes(data)
    parsed,total,pitch,glass=read_scene(vox,262144)
    assert pitch==mm and not glass and total==sum(map(len,m.groups.values()))
    assert [q['name'] for q in parsed]==list(m.groups)
    for row in parsed:
        xyz,ink=row['_source']
        assert {tuple(p):tuple(c) for p,c in zip(xyz+low,ink)}==m.groups[row['name']]
    write_parts(parts,vfile)
    assert decode(vfile.read_bytes())==parts
    desc=dict(mm=mm,low=low,size=size,anchor=m.anchor,ports=m.ports,
              layers=[dict(name=k,**m.joints[k]) for k in m.groups],
              vox=vox.relative_to(HERE).as_posix(),vxm=vfile.relative_to(HERE).as_posix())
    if m.hydraulic:
        radius=max(math.hypot(abs(x+.5)+.5,abs(y+.5)+.5) for g in m.groups.values() for x,y,z in g)
        desc.update(water=m.hydraulic,sweepRadiusCells=radius)
    return desc,dict(mm=mm,low=low,size=size,layers=preview)


def pair(a,b):
    assert a.joints==b.joints and a.anchor==b.anchor and a.ports==b.ports
    changed=0
    for layer,cells in a.groups.items():
        other=b.groups[layer]
        assert cells.keys()==other.keys()
        for p,color in cells.items():
            alternate=other[p]
            assert color[3]==alternate[3] and (color[3]==0 or color==alternate)
            changed+=color!=alternate
    assert changed>0


def build(cache):
    src,labels=acquire(cache)
    index={}; gallery={}; examples=[]
    for kind in PARTS:
        for wood in WOOD:
            uid=wood+'_'+kind
            index[uid]=dict(names=labels[uid])
            gallery[uid]=dict(title=labels[uid]['zh-CN'])
        for action,state,mm in [(carry,'item',50),(installation,'placed',100)]:
            variants=[]
            for wood in WOOD:
                uid=wood+'_'+kind
                m=Model(wood,src[wood])
                action(m,kind)
                desc,view=export(uid,m,mm)
                index[uid][state]=desc
                gallery[uid][state]=view
                variants.append(m)
                examples.append((uid,state,desc))
            pair(*variants)
        if kind in WHEELS:
            # Only the wheel itself, from the current installation, for a true scale comparison.
            for wood in WOOD:
                cells=src[wood][kind]
                low,size=dimensions(cells)
                assert size[:2]==[16,16]
                gallery[wood+'_'+kind]['reference']=dict(mm=100,low=low,size=size,
                    layers=[dict(name='现有转子',motion='roll',origin=[0,0,0],data=compact(cells))])
    retire=sorted({w+'_'+k for w in WOOD for k in ('belt_drive','rope_drive')})
    plan=dict(version=1,axes='X right / Y up / Z back',anchorUnits='cells',models=index,
              retire=dict(items=retire,recipes=['make_'+k for k in retire]),
              links=dict(item='rope',grooveRadiusCells=3.8,wraps=dict(open=1,crossed=-1)))
    (HERE/'装配.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n','utf8')
    preview=dict(kinds=PARTS,models=gallery,rough=ROUGH,links=plan['links'])
    (HERE/'models.js').write_text('const KIT='+json.dumps(preview,ensure_ascii=False,separators=(',',':'))+';\n','utf8')
    files=['预览.html','接入方案.md']
    names={}; by_state={'item':[],'placed':[]}
    for uid,state,desc in examples:
        f=desc['vox']
        files.append(f)
        names[f]=index[uid]['names']['zh-CN']+('  物品' if state=='item' else '  安装')
        by_state[state].append(f)
    spec=dict(title='机械传动与现场绕绳',kind='替换模型',category='机械',profile='machine',
              summary='云杉、白桦各 11 种基础件。比较物品和安装造型，查看大水车，亲手装上两只绳轮并选择绕法。',
              cover='VOX/安装/spruce_water_wheel.vox',files=files,labels=names,mode='series',
              variants=[dict(id=uid+'_'+state,title=names[q['vox']],file=q['vox']) for uid,state,q in examples],
              sources=['装配.json','机械安装.blend','机械物品.blend']+[q['vxm'] for _,_,q in examples],
              checks=[dict(id='icon',title='物品造型',detail='核对零件、握点和掉落形态。'),
                      dict(id='rules',title='现场绕绳',detail='分开放置后，用绳选择两端，切换绕法并拆绳。')],
              evidence=dict(model=[q['vxm'] for _,_,q in examples],preview=['预览.html'],
                            placed=by_state['placed']+['装配.json'],drive=['预览.html','装配.json'],
                            identity=['装配.json','接入方案.md'],icon=by_state['item'],rules=files[:2]))
    (HERE/'staged.json').write_text(json.dumps(dict(version=1,items=[spec]),ensure_ascii=False,indent=2)+'\n','utf8')
    print('Verified',len(index),'pairs /',len(examples),'VOX and VXM1 round trips')
    print('Largest swept radius in metres',max(q.get('sweepRadiusCells',0) for _,_,q in examples)*.1)


if __name__=='__main__':
    build(Path(sys.argv[1]).resolve(strict=True))
