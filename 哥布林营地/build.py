"""从一份配方生成四套本地工程、VOX 和预览。必须指定本次 VerificationStorage 的 Client 目录。"""
import argparse
from base64 import b64encode
from collections import defaultdict
import gzip
import json
from pathlib import Path
import sys
import numpy as np

import check
import logic
from sources import OUT, guards, project_sources, freeze, write_vox, traveler
from sites import BUILDERS
from craft import STAGE
from blender_batch import run_blender


def faces(xyz,inks):
    # 预览按图层分别封口。AO 是光照输入，与不插值的源格底色分量分开传递。
    low=xyz.min(0)
    shape=xyz.max(0)-low+5
    solid=np.zeros(tuple(shape),dtype='u1')
    indices=np.ravel_multi_index((xyz-low+2).T,shape)
    solid=solid.ravel()
    solid[indices]=1
    assert solid.sum()==len(xyz)
    step=(shape[1]*shape[2],shape[2],1)
    chunks=[]
    for d in range(6):
        axis=d//2
        near=indices+(1 if d%2 else -1)*step[axis]
        mask=solid[near]==0
        off=near[mask]
        block=np.empty((len(off),12),'u1')
        start=xyz[mask]+(128,128,16)
        assert start.min()>=0 and start.max()<256
        block[:,:3]=start
        block[:,3]=d
        block[:,4:8]=inks[mask]
        for k in range(4):
            du=(1 if k&1 else -1)*step[(axis+1)%3]
            dv=(1 if k&2 else -1)*step[(axis+2)%3]
            a,b=solid[off+du],solid[off+dv]
            value=np.where((a&b)>0,3,a+b+solid[off+du+dv])
            block[:,8+k]=255-34*value
        chunks.append(block.tobytes())
    return b''.join(chunks)


def scene_groups(c):
    # 绘制层控制显隐和运动，摆放编号控制整选。多层可共用编号，同层也能摆多件。
    grouped=defaultdict(lambda:defaultdict(list))
    for pos,(layer,ink) in c.units.items():
        grouped[layer][c.owners.get(pos)].append((*pos,*ink))
    return grouped


def batches(c,grouped,order):
    for key in order:
        for instance,rows in grouped[key].items():
            unit={} if instance is None else dict(unit=c.placements[instance])
            yield key,rows,unit


def bundle(c,visitor):
    grouped=scene_groups(c)
    for i,x,y,h,rot,grid in c.retinue:
        grouped[f'guard{i}'][None]=[(*p,*col) for p,col in grid.items()]
    player_x=(-43,-44,43,-54)[c.num-1]
    player_y=c.road
    for (u,v,k),color in visitor.items():
        a,b=2*player_x+u,2*player_y+v
        p=(a//2,b//2,k//2)
        assert p not in c.units and p not in c.member
        if k==0:
            assert (p[0],p[1],-1) in c.units and c.land[p[:2]]=='path'
        grouped['player'][None].append((a,b,k,*color))
    layers,groups,raw=[],[],bytearray()
    order=[*c.layers,*STAGE,*(f'guard{r[0]}' for r in c.retinue),'player']
    for key,entries,unit in batches(c,grouped,order):
        rows=np.array(entries,dtype=np.int32)
        points,inks=rows[:,:3],rows[:,3:].astype('u1')
        geom=faces(points,inks)
        step=1 if key in c.layers or key in STAGE else .5
        groups.append(dict(**unit,key=key,scale=step,first=len(raw)//12,n=len(geom)//12,
            lo=(points.min(0)*step).tolist(),hi=((points.max(0)+1)*step).tolist()))
        raw.extend(geom)
        # 棚内视角沿 2.1 米水平面剖开。用截面以下的原格重新封面，避免切口透空。
        # 完整模型、受阻状态、站位检查和导出不使用这段展示网格。
        if c.num in (1,4) and key in c.layers and points[:,2].max()>=21:
            below=points[:,2]<21
            inside=faces(points[below],inks[below]) if below.any() else b''
            groups[-1]['section']=dict(first=len(raw)//12,n=len(inside)//12,height=21)
            raw.extend(inside)
        if key in c.layers:
            layers.append(dict(name=c.layers[key],visible=True,_source=((points-[-13,12,0])[:,[0,2,1]],inks)))
    check.selection(groups)
    assert 0<len(raw)//12<1_200_000
    data=freeze(dict(layers=layers,id=c.title,mm=100))
    packed=b64encode(gzip.compress(raw, compresslevel=6,mtime=0)).decode()
    return data,groups,packed


def directions(points):
    result=[points[0]]
    for p,a,b in zip(points,points[1:],points[2:]):
        if a[0]*2!=p[0]+b[0] or a[1]*2!=p[1]+b[1]:
            result.append(a)
    return result+[points[-1]]


def model(c,run,source,visitor):
    paths=check.ready(c)
    data,groups,packed=bundle(c,visitor)
    vox,n=write_vox(data)
    assert n==len({ink for k,ink in c.units.values() if k in c.layers})<=255
    folder=OUT/'模型'
    folder.mkdir(exist_ok=True)
    name=f'{c.num:02d}-{c.title}'
    dest=folder/(name+'.vox')
    dest.write_bytes(vox)
    check.readback(c,dest)
    if source:
        (run/(name+'.npz')).write_bytes(data)
    near=[p for p,(k,_) in c.units.items() if k in c.layers]
    logic.flag_data(groups,np.min(near,axis=0).tolist())
    size=(np.max(near,axis=0)-np.min(near,axis=0)+1).tolist()
    print(f'{name} · {len(near)} 格 · {n} 色 · {sum(g["n"] for g in groups)} 个独立层格面 · 复核通过')
    return dict(name=name,title=c.title,subtitle=c.subtitle,parts=groups,faces=packed,
        count=len(near),layers=c.layers,size=size,focus=c.focus,paths=[directions(p) for p in paths],
        guards=[r[:5] for r in c.retinue],box=c.treasure,config=c.num,gate=c.gate)


def export_glade(src,camps):
    from craft import Glade
    c=Glade(src,camps)
    check.sweep(c)
    assert len(c.units)<581666
    assert all((x,y,-1) in c.units for (x,y,z),(layer,_) in c.units.items()
               if layer.startswith('camp') and z==0)
    groups=scene_groups(c)
    raw=bytearray()
    layers=[]
    for key,entries,unit in batches(c,groups,groups):
        rows=np.asarray(entries,'i4')
        points,inks=rows[:,:3],rows[:,3:].astype('u1')
        mesh=faces(points,inks)
        layers.append(dict(**unit,key=key,scale=1,first=len(raw)//12,n=len(mesh)//12,
                           lo=points.min(0).tolist(),hi=(points.max(0)+1).tolist()))
        raw.extend(mesh)
    check.selection(layers)
    tower=[g['lo'] for g in layers if g['key'].startswith('camp2.') or g['key']=='banner']
    logic.flag_data(layers,np.min(tower,axis=0).tolist())
    print('林间合景',len(c.units),'格',len(raw)//12,'面')
    return dict(title=c.title,config='glade',box=c.treasure,parts=layers,origins=c.origins,
                faces=b64encode(gzip.compress(raw,compresslevel=6,mtime=0)).decode())


def build(run,source=True):
    from visitor import export_player
    src=project_sources(run)
    reference=guards()
    visitor=traveler(run)
    models=[]
    camps=[]
    for builder in BUILDERS:
        site=builder(src,reference)
        camps.append(site)
        if site.num in (1,4):
            check.scout_clearance(site,reference[1])
        models.append(model(site,run,source,visitor))
    blob=json.dumps(models,ensure_ascii=False,separators=(',',':'))
    (OUT/'camp-data.js').write_text('window.SITES='+blob+';\n','utf-8')
    glade=json.dumps(export_glade(src,camps),ensure_ascii=False,separators=(',',':'))
    (OUT/'glade-data.js').write_text('window.CAMP_GLADE='+glade+';\n','utf8')
    export_player(run)
    if source:
        specs=[v['name'] for v in models]
        proc=run_blender(OUT/'source_blend.py',run,run,json.dumps(specs,ensure_ascii=False))
        print('\n'.join(line for line in proc.decode('utf8','replace').splitlines() if 'CHECKED' in line))
    logic.write(models,run)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('run',type=Path)
    p.add_argument('--web',action='store_true',help='只重建 VOX 与三维展台')
    a=p.parse_args()
    build(a.run.resolve(),not a.web)
