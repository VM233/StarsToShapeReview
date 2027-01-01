"""在项目根目录运行 python -B -X utf8 ArtSource/待接入/沙漠/生成.py。"""
from base64 import b64decode, b64encode
from hashlib import sha256
import gzip, json, struct
from 纹理 import HERE, MATERIALS, STYLE, NAME, BLOCKS, ART, FORMS, item_key, build
from rock_families import preview_files
from 地貌 import generate, plants
from 岩带 import publish_beds

def dump(path,data):
    (HERE/path).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf-8')

def dry_sand(textures):
    # The world map reads one WUV1 record without opening the heightfield.
    # Use the exact same bytes and palette entry as the study's first layer.
    assert BLOCKS[0]['id']=='dune_sand' and textures[:4]==b'WUV1'
    size=304+(1<<(sum(textures[4:7])-1))
    assert size<=len(textures) and size<=1024**2
    body=b64encode(gzip.compress(textures[:size],compresslevel=6,mtime=0))
    name='风积沙.txt'
    (HERE/name).write_bytes(body)
    return dict(material=1,file=name,bytes=size,digest=sha256(body).hexdigest())

def dry_rocks(textures):
    # Raw volumes, masonry, brick, then the exposed earth in dry paths.
    # The world does not need to decompress the land survey or load models.
    rocks=[i for i,b in enumerate(BLOCKS) if b['kind']=='rock']
    assert [BLOCKS[i]['id'] for i in rocks]==['sandstone','red_sandstone']
    payload=bytearray()
    offset=0
    earth=next(i for i,b in enumerate(BLOCKS) if b['id']=='cracked_earth')
    for i in range(max(*rocks,earth)+1):
        assert textures[offset:offset+4]==b'WUV1'
        end=offset+304+(1<<(sum(textures[offset+4:offset+7])-1))
        assert end<=len(textures)
        if i in rocks:payload.extend(textures[offset:end])
        if i==earth:soil=textures[offset:end]
        offset=end
    cuts=[]
    for form in ['masonry','brick']:
        for i in rocks:
            key=item_key(BLOCKS[i]['id'],form)
            tile=json.loads((HERE/'纹理'/STYLE/(key+'.json')).read_bytes())
            face=tile['all']
            w,h=face['width'],face['height']
            rgba=b64decode(face['rgba'],validate=True)
            assert tile['form']==form and len(rgba)==w*h*4 and w*h%4==0
            payload.extend(struct.pack('<4I',w,h,0,0))
            payload.extend(rgba)
            colors=tile['colors']
            cuts.append(dict(name=MATERIALS[i]+FORMS[form],base=colors[len(colors)//2]))
    payload.extend(soil)
    assert len(payload)<=3*1024**2
    body=b64encode(gzip.compress(payload,compresslevel=6,mtime=0))
    name='砂岩.txt'
    (HERE/name).write_bytes(body)
    return dict(materials=[i+1 for i in rocks],earth=earth+1,cuts=cuts,file=name,bytes=len(payload),digest=sha256(body).hexdigest())

def survey(textures):
    top,soil,biome,mask,box,openings=generate()
    field=top.tobytes()+soil.tobytes()+biome.tobytes()+mask.tobytes()+openings+textures+plants()
    assert len(field)<20*1024**2
    body=b64encode(gzip.compress(field,compresslevel=6,mtime=0))
    assert len(body)<8*1024**2
    sites=[('bank','绿洲岸带',[-36,15.4,36],[-7.8,.88,4.25],38),
           ('edge','岸边近看',[8.5,5.45,15.1],[4.1,2.0,10.8],50),
           ('shore','沿岸侧看',[14.4,5.4,10.3],[11.2,2.1,4.5],49),
           ('valley','沙海远望',[-36,15.4,36],[1,6,-7],53),
           ('arch','残缺砂岩拱',[-7.6,5.7,-8.1],[5,10,-27.5],60),
           ('soffit','拱下穿行',[1.8,4.5,-21.6],[9,10,-32],81),
           ('windrock','半埋孤岩',[-24.5,6.4,26],[-39.8,5,22.6],54),
           ('dune','新月沙脊',[-14,14.5,42],[-52,4.5,-7],52),
           ('wind','风纹近看',[-8,5.35,27.8],[-8.65,2.7,23.85],60),
           ('spring','棕榈绿洲',[-12,3.3,16],[-4,2.1,2],61),
           ('bluff','赤岩台地',[-1,5.9,-12],[33,12,-33],63),
           ('beds','岩层近看',[10.4,6.6,-23.6],[15.5,6.2,-24.4],65),
           ('pass','砾漠干沟',[39,5.1,20],[30,3.2,-5],61),
           ('salt','干盐湖',[52,6.6,50],[42,1,30],59),
           ('rim','盐壳近看',[48,2.2,43],[47,.62,40],62),
           ('atlas','全境俯瞰',[16,142,65],[0,0,0],65)]
    shots=[]
    for id,name,eye,target,fov in sites:
        h=top[int(900+eye[2]*10),int(900+eye[0]*10)]/10
        eye[1]=max(eye[1],round(float(h)+1.7,2))
        shot=dict(id=id,name=name,eye=eye,target=target,fov=fov)
        if id in ('bank','edge'):shot['frameWidth']=44 if id=='bank' else 9
        shots.append(shot)
    shots.extend([{'id':'basin','name':'层岩全境','eye':[-19.6652,92.3791,60.0739],'target':[12.5,0,-9],'fov':63,'frameWidth':190},
           {'id':'wall','name':'山口遥望','eye':[-67,19.5,-68],'target':[-3,22,-151],'fov':74,'frameWidth':145},
           {'id':'cuts','name':'断层穿行','eye':[-74,15.5,-139],'target':[-18,16,-148],'fov':81,'frameWidth':118},
           {'id':'ranges','name':'赤沙千岭','eye':[-160,249,244],'target':[25,12,-160],'fov':70,'frameWidth':986}])
    return body,len(field),shots,box

def publish():
    look,textures=build()
    body,size,shots,box=survey(textures)
    (HERE/'样区.txt').write_bytes(body)
    zones=[('新月沙海','e6b455'),('赤岩台地','d55c40'),('砾漠干沟','896f85'),('干盐湖','fdf3d7'),('棕榈绿洲','37b09a')]
    def base(item):
        return item['colors'][len(item['colors'])//2]
    bases=[base(it) for it in look['items']]
    assert len(bases)==len(MATERIALS) and BLOCKS[look['bank']]['kind']=='surface'
    existing=[3,4,10]
    title=NAME+' · 01 '+look['finish']
    land=dict(file='样区.txt',studio='方块选型.html',digest=sha256(body).hexdigest(),bytes=size,edge=1800,openings=box,
              biome='core:arid',zones=zones,materials=MATERIALS,existing=existing,
              looks=[dict(id=STYLE,name=title,bases=bases)],
              planting=[
                dict(name='棕榈',model='tree',forms=[6,7,8],zone=5,step=49,rate=.72,min=1,max=16),
                dict(name='仙人掌',model='local',forms=[0,1,2,3],zone=3,step=35,rate=.46,min=9,max=62),
                dict(name='枯草',model='ground',forms=[24,25,26,54,55,56],zone=3,step=13,rate=.41,min=7,max=65),
                dict(name='芦苇与野草',model='ground',forms=[0,1,2,6,7,8,30,31,32,36,37,38],zone=5,step=6,rate=.77,min=1,max=21)])
    url='/terrain/relief.html?site=redrift-basin&region=1&seed=42&shot=valley&look='+STYLE
    # The terrain payload does not include crafted stone or moss. Check
    # them too before displaying old comparison plates with the new art.
    land['uplift']=publish_beds(HERE)
    relief=dict(version=1,land=land,shots=shots)
    signature=sha256(json.dumps([relief,look],sort_keys=True).encode()).hexdigest()
    land['drySand']=dry_sand(textures)
    land['dryRocks']=dry_rocks(textures)
    photos=['岸带01全景.jpg','岸带01近景.jpg']
    photos+=[STYLE+scene+'.jpg' for scene in ('实景','沙纹','岩层','砾沟','盐壳')]+['沙丘外沿.jpg','原地形.jpg']
    if signature!='2e6cddec937b4db1116a23c4afb644413bb28e52a2ba555ab399653f566cfdab' or not all((HERE/f).is_file() for f in photos):
        photos=[]
    plates=[f for f in ('绿洲对照.jpg','方块对照.jpg','砂岩变种.jpg') if photos and (HERE/f).is_file()]
    entry=STYLE+'.terrain.json'
    summary='砂岩长岭沿沙丘错开，山口干沟分汊汇入盐湖。先看「沙海远望」，再切到「赤沙千岭」俯瞰整片砂岩带。方块对照保留 12 张美术原稿和两种砂岩变种。'
    guide='从「层岩全境」看穿绿洲、残拱和远处的断崖，再去「断层穿行」近看砂岩。右击可查材质，用「复制本机机位链接」保存当前视角。'
    spec=dict(title=title,description=guide,world='赤沙峡谷',terrain=url,relief=relief)
    if photos:spec['image']=STYLE+'实景.jpg'
    dump(entry,spec)
    mt=land['studio']
    notes='接入说明.md'
    labels={'美术原稿/'+a['name']+'.png':a['name']+' · 美术原稿' for a in ART.values()}
    sources=[land['file'],land['drySand']['file'],land['dryRocks']['file'],land['uplift']['file']]
    # Show the selected bank first and keep each rock next to its own forms.
    # Terrain addresses still follow the original order in MATERIALS.
    fixed=[look['items'][look['bank']]]
    fixed.extend(v for i,v in enumerate(look['items']) if i!=look['bank'] and BLOCKS[i]['kind']=='surface')
    for group in look['rocks']:
        fixed.append(look['items'][group['index']])
        fixed.extend(group['forms'])
    for it in fixed:
        stem=STYLE+'/'+it['key']
        labels['物品/'+stem+'.vox']=it['name']
        sources.extend(['物品/'+stem+'.bytes','纹理/'+stem+'.json'])
    included=labels.keys()|set(sources)
    for files in preview_files(BLOCKS,[STYLE]).values():
        for path in files:
            if path not in included or not (HERE/path).stat().st_size:
                raise ValueError('缺少岩石样本 · '+path)
    files=[entry,mt]+plates+photos+[notes]+list(labels)
    labels[mt]='地表与砂岩 · 可旋转样块'
    if photos:
        shot_titles={p['id']:p['name'] for p in shots}
        for path,shot in zip(photos[:-2],('bank','edge','valley','wind','beds','pass','rim'),strict=True):
            labels[path]=shot_titles[shot]
        labels[photos[-2]]='沙丘外沿 · 散石与原地表'
        labels[photos[-1]]='原地形 · 沙海远望同机位'
    item=dict(title='沙漠 · 赤沙峡谷',category='世界',profile='terrain',kind='群系与地形',mode='series',
              summary=summary,variants=[],files=files,sources=sources,
              labels=labels,blockMaterials=BLOCKS,
              evidence=dict(design=[notes],preview=[mt]+plates,contrast=photos or [entry],impact=[notes],acceptance=[notes]))
    if photos:item['cover']=spec['image']
    template=(HERE/'展台模板.html.in').read_text('utf-8')
    page=template.replace('/*DATA*/',json.dumps(look,ensure_ascii=False,separators=(',',':')))
    page=page.replace('/*PHOTOS*/',json.dumps(bool(photos)))
    assert len(page.encode())<2*1024**2
    (HERE/mt).write_text(page,'utf-8')
    dump('staged.json',dict(version=1,items=[item]))
    print('样区与材质',len(body),'页面',len(page),'摘要',land['digest'],'取景',signature)
    print('机位',[(p['id'],p['eye']) for p in shots])

if __name__=='__main__':publish()
