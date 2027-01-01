"""在项目根目录运行 python -B -X utf8 ArtSource/待接入/雪怪栖息地/生成.py。"""
from pathlib import Path
import base64
import gzip
import hashlib
import json
import struct
import numpy as np
from 动作 import resident, SPEC
from 雪坡 import BED, N, heightfield, RIDGE
from 立体 import Forms
from 化石 import skeleton

HERE = Path(__file__).resolve().parent
TITLE = '卧兽谷与巨兽遗骸谷'
URL = '/terrain/relief.html?site=frostback-valleys&region=4&seed=42'
# Snow from the resident's established palette. Ivory, weathered and
# recessed tones from 石英、矿石石头、通用灰 and the source's tooth swatch.
FINISHES = [
    ('压实积雪','86abc9','a9cada','86abc9'),
    ('风积雪','d6ecf4','f5faf8','d6ecf4'),
    ('巨兽化石','c1af9c','c8bbaa','b3a597'),
    ('巨兽獠牙','fcf5d8','fff5cf','e8ded3'),
    ('风化骨节','a69e91','b3a597','969289'),
    ('骨腔内层','655a5a','7c7070','5f5353')]
ZONES = [('开阔雪坪','81b9d6'),('岩肩与林缘','b0b6c6'),('背风卧窝','f6b54d'),
         ('绕行雪沟','59c7ad'),('足迹','e27554'),('巨兽遗骸','d4b285')]


def textures():
    # A coherent 32^3 source pattern. No sub-cell colour variation.
    words=[]
    z,y,x=np.indices((32,32,32),dtype='f')
    for i,(_,base,light,dark) in enumerate(FINISHES):
        def rgb(color):
            return np.array(list(bytes.fromhex(color)),dtype='f')
        ref=rgb(base)
        height=np.sin(.3927*(x+z)+i)*.78+np.cos(.58905*z-.3927*y)+np.sin(.19635*(x-y*2+z))
        spots=np.random.default_rng(113+i).normal(size=x.shape)*.79+height
        cells=np.where(spots>1.95,1,np.where(spots< -1.89,2,0)).astype('u1').ravel()
        table=np.zeros((18,4),dtype='<f4')
        table[2:5,:3]=[np.ones(3),rgb(light)/ref,rgb(dark)/ref]
        table[0,:3]=table[2+cells,:3].mean(axis=0)
        table[1,:3]=1
        words.append(struct.pack('<4sIII',b'WUV1',0x50505,0,0)+table.tobytes()+
                     (cells[::2]|(cells[1::2]<<4)).tobytes())
    return b''.join(words)


def pack(stem,raw):
    filename=stem+'.txt'
    binary=base64.b64encode(gzip.compress(raw,compresslevel=6,mtime=0))
    assert len(binary)<8*1024**2
    (HERE/filename).write_bytes(binary)
    return dict(file=filename,bytes=len(raw),digest=hashlib.sha256(binary).hexdigest())


def dump(filename,data):
    raw=json.dumps(data,ensure_ascii=False,indent=2)+'\n'
    assert len(raw.encode('utf-8'))<65536
    (HERE/filename).write_text(raw,'utf-8')


def shots(rare):
    views=[
        ('valley','谷口远望',[5.2,12.1,26.8] if rare else [-4.7,10.7,22.8],
            [-1.5,6.7,-5.5] if rare else [0,5.82,-6.7],45,52.5 if rare else 42),
        ('trail','沿足迹进谷',[2.35,4.1,12.7],[.38,3.38,-4],61,0),
        ('bed','背风卧窝',[-3.05,4.85,1.46],[0,3.54,-5.04],46,8.94),
        ('arch','肋下回望' if rare else '悬檐下',
            [3.12,4.52,-9.13],[0,5.7,-.76] if rare else [-.44,5.42,-.46],78 if rare else 74,0),
        ('feature','角兽头骨' if rare else '卧石群',
            [-1.42,7.53,10.25] if rare else [2.36,5.1,7.32],
            [-12.45,8.94,-6] if rare else [-6.64,5.11,-5.77],53 if rare else 48,24),
        ('crest','仰望断脊' if rare else '雪檐与岩脊',
            [1.2,4.85,19.8] if rare else [4.63,5.15,18.01],
            [-3.4,8.25,-6.2] if rare else [-.65,6.3,-6],47 if rare else 45,49 if rare else 36),
        ('path','侧径绕行',[-15.88,4.96,15.62],[-18.04,4.75,4.22],66,0),
        ('pass','西侧山口',[-17.74,4.88,4.8],[-25.8,5.3,-3.0],62,0),
        ('prints','雪面近看',[3.72,4.13,4.4],[2.16,2.94,1.07],59,0),
        ('hands','窝前掌印',[.58,5.67,-.46],[0,2.64,-3.31],58,6.38),
        ('high','全谷俯瞰',[23,68,46],[0,4.3,0],54,106)]
    return [dict(id=k,name=n,eye=e,target=t,fov=f,frameWidth=w) for k,n,e,t,f,w in views]


def variant(rare,texture):
    site=SPEC['habitat']['nativeSites']['rare' if rare else 'primary']
    title=site['name']
    field=heightfield(rare)
    groups=Forms(field)
    groups.crags(rare)
    groups.cornice(rare)
    if rare:
        skeleton(groups)
    groups.drift()
    groups.ground()
    groups.room(SPEC["habitat"])
    boxes=groups.boxes()
    data=b''.join(a.tobytes() for a in field)+texture+b'[]'
    return dict(**site,weight=1 if rare else 7,
                bed=BED,field=pack(title+'地表',data),forms=pack(title+'实体',boxes.tobytes()),
                shots=shots(rare),
                cache=dict(x=-30,z=-14,turns=3,profile='core:ruin/winter_castle',chest=2) if rare
                    else dict(x=48,z=-17,turns=1,profile='core:ruin/frost_pillars',chest=0))


def generate():
    texture=textures()
    forms=[variant(rare,texture) for rare in [False,True]]
    land=dict(edge=N,biome='core:alpine',existing=[11,26,24,25],
              materials=[m[0] for m in FINISHES],zones=ZONES,
              looks=[dict(id='A',name='冰雪与化石',bases=[m[1] for m in FINISHES])],
              planting=[dict(model='tree',name='覆雪针叶林',forms=[12,13],zone=RIDGE,
                             step=61,rate=.88,min=24,max=49)],
              habitat=dict(surface=11,occupancy=.8,resident=resident(pack),variants=forms))
    summary='沿脚印辨认卧石间的霜背雪怪，或在罕见的角兽胸腔下寻找卧窝。可换种子、切换谷地、看原地形，也可沿地行走和对照空窝。'
    # Covers are direct exports of the terminal's WebGL canvas. The
    # 3D study remains accessible when opening a newly generated folder.
    captures={'卧兽谷.jpg':'卧兽谷 · 谷口远望','巨兽遗骸谷.jpg':'巨兽遗骸谷 · 谷口远望',
              '山坡原貌.jpg':'俯瞰 · 原生雪坡','卧兽谷俯瞰.jpg':'俯瞰 · 卧兽谷','巨兽遗骸谷俯瞰.jpg':'俯瞰 · 巨兽遗骸谷'}
    photos=all((HERE/f).is_file() for f in captures)
    def view(label,tail):
        result=dict(title=label,world='霜穹高地',description=summary,terrain=URL+tail)
        if photos:result['image']='巨兽遗骸谷.jpg' if 'habitat=relic' in tail else '卧兽谷.jpg'
        return result
    dump('雪怪栖息地.terrain.json',dict(**view('随种子选址','&shot=valley'),relief=dict(version=1,land=land)))
    dump('卧兽谷.terrain.json',view('卧兽谷 · 主要栖息地','&habitat=den&shot=valley'))
    dump('巨兽遗骸谷.terrain.json',view('巨兽遗骸谷 · 稀有变种','&habitat=relic&shot=valley'))
    files=['雪怪栖息地.terrain.json','卧兽谷.terrain.json','巨兽遗骸谷.terrain.json','接入说明.md']
    labels=dict(zip(files,['随种子选址','卧兽谷 · 主要栖息地','巨兽遗骸谷 · 稀有变种','地貌、遭遇和生成规则']))
    sources=['原格动作.txt']
    for v in forms:sources.extend([v['field']['file'],v['forms']['file']])
    keys=['packed_snow','drifted_snow','ancient_bone','ancient_fang','weathered_joint','bone_cavity']
    blocks=[dict(id=i,kind='surface',name=mat[0]) for i,mat in zip(keys,FINISHES,strict=True)]
    item=dict(title=TITLE,category='世界',profile='terrain',kind='群系与地形',mode='series',
              summary=summary,files=files,labels=labels,sources=sources,variants=[],blockMaterials=blocks)
    if photos:
        labels.update(captures)
        files.extend(captures)
        item['cover']='卧兽谷.jpg'
        item['evidence']=dict(preview=list(captures)[:2],contrast=list(captures)[2:],
                              impact=['接入说明.md','卧兽谷俯瞰.jpg','巨兽遗骸谷俯瞰.jpg'],
                              acceptance=['接入说明.md'])
    dump('staged.json',dict(version=1,items=[item]))


if __name__=='__main__':
    generate()
