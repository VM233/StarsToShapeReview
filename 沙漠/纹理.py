"""沙漠地表和物品的唯一配色源。写入同目录，绝不修改正式 VXM1 或 VoxelFaces。"""
from pathlib import Path
import json, sys, struct, subprocess, runpy
from base64 import b64decode, b64encode
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path[:0]=[str(ROOT/'Tools'),str(ROOT/'Tools/ItemPreview')]
import VoxelArchive as archive
from AuthorItemVoxels import color as pigment, finishes, cut_stone_recipe, paint_recipe
from CompileVoxelArt import grid_part, write_parts
from voxel_source import freeze, write_vox
from catalogue import parse_vox, parse_asset, material_names, GAME
from rock_families import CUTS, forms, item_key

BANK_NAME='枯草黄'
MATERIALS=['风积沙','黄砂岩','赤砂岩','戈壁砾层','龟裂土','盐壳','绿洲草土 · '+BANK_NAME]
TYPES=['dune_sand','sandstone','red_sandstone','desert_gravel','cracked_earth','salt_crust','oasis_turf']
CLASSIFICATION=[
    dict(kind='surface'),
    dict(kind='rock',moss=dict(mode='conditional',substrate='胶结牢固的砂粒面',site='背阴的渗水石肩',avoid='干燥掉沙的断面')),
    dict(kind='rock',moss=dict(mode='conditional',substrate='稳定的红色砂岩层面',site='阴湿的层间水缝',avoid='曝晒的台地顶')),
    dict(kind='surface'),dict(kind='surface'),dict(kind='surface'),dict(kind='surface')]
BLOCKS=[dict(id=k,name=n,**kind) for k,n,kind in zip(TYPES,MATERIALS,CLASSIFICATION,strict=True)]
FORMS={'raw':'原石','brick':'石砖','masonry':'砌石','moss':'覆苔'}
STYLE='A'
NAME='蜜金薄层'
BANK=TYPES.index('oasis_turf')
# Source PNGs are unchanged artist exports. The three ground atlases were
# painted from the 8 by 4 delivery sheet. A single rock painting is one
# horizontal section, never a strip of independent thumbnails.
LAYOUT=[((128,16,256),(8,64)),((64,32,256),(16,96)),((256,32,512),(16,256))]+[
    ((32,32,32),(0,0))]*3+[((128,16,256),(8,64))]
assert LAYOUT[BANK]==LAYOUT[0]
PAINTED=[(128,256),(64,256),(196,512),(256,128),(256,128),(256,128)]
FACES={'brick':(64,64),'masonry':(40,42),'moss':(24,14)}

def study(name,dimensions,form='raw'):
    path=HERE/'美术原稿'/(name+'.png')
    with Image.open(path) as im:
        if im.format!='PNG' or im.size!=dimensions:
            raise ValueError(f'{path.name} 需要 {dimensions[0]} × {dimensions[1]} 格')
        rgba=np.asarray(im.convert('RGBA'))
    alpha=rgba[:,:,3]
    if set(np.unique(alpha))!=({0,255} if form=='moss' else {255}):
        raise ValueError(f'{path.name} 的透明格不符合材质')
    pixels=rgba[alpha==255,:3]
    table,idx,counts=np.unique(pixels,axis=0,return_inverse=True,return_counts=True)
    if not 1<len(table)<=16:raise ValueError(f'请核对 {path.name} 的色阶')
    order=np.argsort(table@[.2126,.7152,.0722])
    ranks=np.full(alpha.shape,255,'u1')
    ranks[alpha==255]=order.argsort()[idx.reshape(-1)]
    assert np.array_equal(table[order][ranks[alpha==255]],pixels)
    return dict(name=name,colors=[bytes(rgb).hex() for rgb in table[order]],ranks=ranks,
                fractions=counts[order].cumsum()[:-1]/len(pixels),rgba=rgba)

ART={}
for k,block in enumerate(BLOCKS[:BANK]):
    for form in forms(block) if block['kind']=='rock' else ('raw',):
        name=block['name']+('' if form=='raw' else FORMS[form])
        ART[item_key(block['id'],form)]=study(name,FACES[form] if form!='raw' else PAINTED[k],form)
assert len(ART)==12

def blend(a,b,t):
    return bytes(round(x+(y-x)*t) for x,y in zip(bytes.fromhex(a),bytes.fromhex(b))).hex()

# Keep the 01 swatch on the same five wind contours as the selected dune sand.
BANK_BASE=blend('90a357','e6b454',.68)

def wind_tint(base):
    ramp=np.array([list(bytes.fromhex(c)) for c in ART[TYPES[0]]['colors']],dtype=float)
    pigment=np.array(list(bytes.fromhex(base)),dtype=float)
    linear=(ramp+.055*255)/(ramp[2]+.055*255)
    values=(pigment+.055*255)*linear-.055*255
    assert values.min()>=0 and values.max()<=255
    return [bytes(rgb).hex() for rgb in values.round().astype('u1')]

INKS=[ART[key]['colors'] for key in TYPES[:BANK]]+[wind_tint(BANK_BASE)]
BAKE="""
import fs from 'node:fs';
import {bakeVolume,volumeRank} from './Tools/ItemPreview/volume.js';
for (const file of JSON.parse(fs.readFileSync(0,'utf8'))){
  const src=JSON.parse(fs.readFileSync(file)),v=bakeVolume(src);
  const [w,h,d]=v.size
  const base=Buffer.from(src.base,'hex');
  for(const [rank,hex] of src.swatches.entries()){
    const rgb=Buffer.from(hex,'hex');
    for(let c=0;c<3;c++){
      const out=Math.round(((base[c]/255+.055)*v.palette[rank][c]**(1/2.4)-.055)*255);
      if(out!==rgb[c])throw Error(file+' colour '+rank);
    }
  }
  for(let y=0;y<h;y++)for(let z=0;z<d;z++)for(let x=0;x<w;x++){
    let c=volumeRank(v,x,y,z);
    if(c!==parseInt(src.slices[y][z*(w+1)+x],16))throw Error(file);
  }
  process.stdout.write(Buffer.from(v.data));
}
"""

def check_palette():
    for k,colors in enumerate(INKS):
        assert len(colors)==len(set(colors))<=16 and all(len(bytes.fromhex(c))==3 for c in colors)
        luminance=np.array([list(bytes.fromhex(c)) for c in colors])@[.2126,.7152,.0722]
        assert np.all(np.diff(luminance)>0),TYPES[k]
    assert list(map(len,INKS))==[5,9,8,5,6,5,5]

def templates():
    bound=(ROOT/'Assets/GameResources/Configurations/GeneralSettings/ItemPresentationGeneralSetting.asset').read_text('utf-8-sig')
    import re
    result=[]
    for name in ('sand','andesite','granite','soil','clay','hay','turf'):
        path=ROOT/'Assets/GameResources/Configurations/ItemAppearances/Terrain'/(name+'.bytes')
        guid=re.search(r'^guid: (\w+)',Path(str(path)+'.meta').read_text(),re.M)[1]
        assert re.search(r'^  - item: '+name+r'\n(?:(?!^  - item: ).)*?guid: '+guid,bound,re.M|re.S),name
        [(size,pivot,points)]=archive.decode(path.read_bytes())
        mask=np.array(points,dtype='u4').reshape(5,5,5)!=0
        assert size==(5,5,5) and pivot==(-2,-2,-2) and mask.sum()==119
        result.append(mask)
        if name=='hay':
            assert {'bd8139','d49840','e6b454','f1c96b'}<={int(w).to_bytes(4,'little')[:3].hex() for w in points if w}
    assert all(np.array_equal(result[0],m) for m in result)
    # Recolour the actual turf icon. Its top and irregular soil boundary
    # are already hand authored, including the six missing corners.
    ranks={color:i for i,color in enumerate(('564331','63523f','79644a','596e36','6b803f','789047','90a357'))}
    turf={ (i%5,i//5%5,i//25):ranks[int(w).to_bytes(4,'little')[:3].hex()]
           for i,w in enumerate(points) if w}
    assert set(turf.values())==set(ranks.values())
    return result[0],turf

def apply_study(k,deposit):
    # Heights keep their original strata. The painted rectangle pins the lowest
    # level. The unpainted part of the red bed connects to the next X block
    # at its staggered height, without stretching or resampling the painting.
    source=ART[TYPES[k]]
    colors,layer=source['colors'],source['ranks']
    cuts=np.quantile(deposit,source['fractions'])
    (w,h,d),(u,v)=LAYOUT[k]
    field=np.interp(deposit,cuts,np.arange(len(cuts))+.5,left=0,right=len(cuts)).astype('f')
    delta=np.zeros_like(field)
    width=layer.shape[1]
    delta[0,:,:width]=layer-field[0,:,:width]
    if width<w:
        # Lift the two ends of the existing 3D bedding field onto the last
        # authored column and the first column of the next staggered tile.
        q=np.arange(1,w-width+1)/(w+1-width)
        t=q*q*(3-2*q)
        a=delta[0,:,width-1:width]
        b=field[u,:,:1]-field[0,:,-1:]
        delta[0,:,width:]=a*(1-t)+b*t
    def across(x,dy):
        y=np.arange(h)[:,None]+dy
        z=np.arange(d)[None,:]+(y//h)*v
        return delta[y%h,z%d,x]
    for _ in range(h//2):
        vertical=np.roll(delta,1,0)+np.roll(delta,-1,0)
        vertical[-1]+=np.roll(delta[0],-v,0)-delta[0]
        sides=np.roll(delta,1,2)+np.roll(delta,-1,2)
        sides[:,:,0]+=across(-1,-u)-delta[:,:,-1]
        sides[:,:,-1]+=across(0,u)-delta[:,:,0]
        sides+=np.roll(delta,1,1)+np.roll(delta,-1,1)
        delta[1:]=.25*vertical[1:]+.125*sides[1:]
    ranks=np.rint(field+delta).clip(0,len(colors)-1).astype('u1')
    assert np.array_equal(ranks[0,:,:width],layer)
    assert len({a.tobytes() for a in ranks})==h
    return ranks

def deposits(k,rng):
    (w,h,d),(u,v)=LAYOUT[k]
    y,z,x=np.ogrid[:h,:d,:w]
    # Quantise frequencies in the same slanted lattice as WUV1. At the
    # X edge each wave advances u Y cells, at the Y edge v Z cells.
    # Warping by another such field preserves the same seam identities.
    def field(count,centre,spread,bend=0):
        out=np.zeros((h,d,w),dtype='f')
        for _ in range(count):
            fx,fy,fz=rng.normal(centre,spread)
            fz=round(fz*d)/d
            fy=(round(fy*h-v*fz)+v*fz)/h
            fx=(round(fx*w-u*fy)+u*fy)/w
            phase=2*np.pi*(fx*x+fy*y+fz*z+rng.random())
            out+=np.cos(phase+bend)
        return (out-out.mean())/out.std()
    drift=field(9,(0,0,0),(.009,.013,.011))
    edge=field(7,(0,0,0),(.045,.047,.053))
    if k==0:
        wind=(.009,.004,.029)
        wave=field(12,wind,(.006,.009,.006),.58*drift+.11*edge)
        deposit=.83*wave+.40*drift+.13*edge
    else:
        # Bedding follows height. Local erosion interrupts each layer,
        # with the ochre beds and red beds dipping in different directions.
        tilt=1 if k==1 else -1
        pitch=.047
        bed=field(14,(tilt*.004,pitch,.003),(.006,.009,.006),.56*drift+.09*edge)
        lens=field(8,(0,0,0),(.014,.022,.016))
        deposit=.81*bed+.49*lens+.22*drift+.11*edge
    return apply_study(k,deposit)

def pattern(k):
    if k<3:return deposits(k,np.random.default_rng(4881+k))
    # A sheet runs across X, then down Z. Restore Y in reading order.
    src=ART[TYPES[k]]['ranks']
    (w,h,d),_=LAYOUT[k]
    layers=src.reshape(h//8,d,8,w).transpose(0,2,1,3).reshape(h,d,w)
    assert all(np.array_equal(layer,src[i//8*d:(i//8+1)*d,i%8*w:(i%8+1)*w])
               for i,layer in enumerate(layers))
    return layers

def volume(k,r,colors):
    # Use the exact artist sRGB values on the WUV1 palette.
    rgb=(np.array([list(bytes.fromhex(c)) for c in colors])/255+.055)**2.4
    gain=rgb/rgb[len(colors)//2]
    assert gain.max()<=8
    tile=np.array(list('0123456789abcdef'))[r]
    (w,h,d),stagger=LAYOUT[k]
    assert r.shape==(h,d,w)
    return dict(format='WUV1',size=[w,h,d],stagger=stagger,
                palette=[list(row)+[0] for row in gain],
                far=np.average(gain,axis=0,weights=np.bincount(r.ravel(),minlength=len(colors))).tolist(),
                slices=['/'.join(''.join(z) for z in layer) for layer in tile])

def icon(k,r,mask,colors):
    # Compress the reading of a bed, seam or crack to 25 cm, without
    # changing the world-space period or a single occupied source point.
    z,y,x=np.indices((5,5,5))
    if k==0:
        p=(z*2+x+(y+x//2)//2+(x>2))%16
        rank=np.select([p<2,p<4,p<6,p<8,p<10,p<12,p<14],[1,2,3,4,3,2,1],0)
    elif k in (1,2):
        slope=x if k%2 else 4-x
        p=3*y+(2*slope+z)//3+(k-1)
        rank=np.select([p<3,p<5,p<6,p<8,p<10,p<12,p<14,p<16],[2,4,6,5,3,1,4,6],5)
        rank=np.where((p==14)&(z<3),7,rank)
    elif k==3:
        rank=r[y+5,z*2+5,x*2+1]
    else:
        crack=(x==(z//2)%4)|((z==2)&(x>=2))
        mid=len(colors)//2
        rank=np.where(crack,0 if k==4 else len(colors)-1,np.where((x+y+2*z)%5==1,mid+1,mid))
        rank=np.where((y==1)&(x%3==1),mid-1,rank)
    values={}
    finish=finishes['Ground' if k in (0,4) else 'Rock']
    for (z,y,x),occupied in np.ndenumerate(mask):
        if not occupied:continue
        color=colors[int(rank[z,y,x])]
        values[x,y,z]=(pigment(color)&0xffffff)|(finish<<24)
    return write_icon(TYPES[k],STYLE,values,119,finish)

def bank_icon(name,turf,colors):
    finish=finishes['Ground']
    # Keep the seven material regions of the small inventory model.
    inks=[colors[0],blend(*colors[:2],.5),colors[1],colors[2],colors[3],
          blend(*colors[-2:],.5),colors[4]]
    assert len(set(inks))==7
    values={p:(pigment(inks[r])&0xffffff)|(finish<<24) for p,r in turf.items()}
    return write_icon(name,STYLE,values,len(turf),finish)

def write_icon(name,style,values,count,finish):
    out=b''.join(bytes(p)+value.to_bytes(4,'little')[:3]+b'\0' for p,value in values.items())
    folder=HERE/'物品'/style
    folder.mkdir(parents=True,exist_ok=True)
    data=dict(id=name,mm=50,cells=b64encode(out).decode())
    vox,_=write_vox(freeze(data))
    (folder/(name+'.vox')).write_bytes(vox)
    binary=folder/(name+'.bytes')
    write_parts([grid_part(values,(2,2,2))],binary)
    [(size,pivot,words)]=archive.decode(binary.read_bytes())
    assert size==(5,5,5) and pivot==(-2,-2,-2)
    [(readback,glass,pitch)]=parse_vox((folder/(name+'.vox')).read_bytes())
    assert not glass and pitch==50 and sorted(struct.iter_unpack('7B',b64decode(readback)))==sorted(struct.iter_unpack('7B',out))
    assert sum(bool(w) for w in words)==len(values)==count
    for x,y,z,r,g,b,_ in struct.iter_unpack('7B',b64decode(readback)):
        assert words[x+5*(y+5*z)].to_bytes(4,'little')==bytes((r,g,b,finish))
    return data['cells']

# Check the hand-painted faces with the same encoder and sampler as registered
# stone. The ID below is private to an in-memory round trip.
WALL_CHECK="""
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {encodeFacePack,decodeFacePack,surfaceSampler} from './Tools/ItemPreview/surfaces.js';
for(const {width,height,rgba} of JSON.parse(fs.readFileSync(0,'utf8'))){
  const data=new Uint8ClampedArray(Buffer.from(rgba,'base64'));
  const all={width,height,data};
  const bank=decodeFacePack(encodeFacePack(new Map([[0,{all}]]))).get(0);
  assert.deepEqual(bank.all,all);
  const sample=surfaceSampler({rgb:0},null,null,bank);
  for(const start of [0,-11,1013])for(let v=start;v<start+height;v++)for(let u=start;u<start+width;u++){
    const i=4*((height-1-(v&1023)%height)*width+(u&1023)%width);
    const rgb=data[i]<<16|data[i+1]<<8|data[i+2];
    for(const sign of [-1,1]){
      assert.equal(sample(9,v,u,0,sign),rgb);
      assert.equal(sample(u,9,v,1,sign),rgb);
      assert.equal(sample(u,v,9,2,sign),rgb);
    }
  }
}
"""

def moss(source,green,flip):
    # Original coverage depths and pickup stamp are independent of surface
    # ink. The darkest shade occurs below the visible cap only.
    palette=[green['colors'][0],*source['colors']]
    if len(palette)!=4:raise ValueError('请核对覆苔的三种表层颜色')
    codes='1234abcdABCDwxyz'
    pattern=[]
    for j,row in enumerate(source['ranks']):
        old=green['swatch'][j] if j<11 else '.'*24
        if flip:old=old[::-1]
        line=''
        for ink,index in zip(old,row,strict=True):
            if (ink=='.')!=(index==255):raise ValueError('覆苔面积改变，请同步提供覆盖深度')
            line+='.' if ink=='.' else codes[4*(codes.index(ink)//4)+1+int(index)]
        pattern.append(line)
    for z,line in enumerate(pattern):
        for x,ink in enumerate(line):
            rgba=source['rgba'][z,x]
            if ink=='.':assert rgba[3]==0
            else:assert rgba[3]==255 and bytes(rgba[:3]).hex()==palette[codes.index(ink)%4]
    return palette,pattern,green['item'][int(flip)].split()

def rock_studies(look):
    # Reuse the chosen green coating and its per-column depth, including
    # the two unaffected bottom layers. No change to the dry land volume.
    moss_dir=HERE.parent/'苔石'
    green=json.loads((moss_dir/'苔色.json').read_bytes())['styles']['B']
    painter=runpy.run_path(str(moss_dir/'生成.py'))
    palette=parse_asset((ROOT/GAME/'GeneralSettings/ClientEnvironmentProfile.asset').read_bytes())
    surface=next(r for r in palette['materialColors'] if r['material']==material_names().index('Stone'))
    weight=surface['appearanceWeights']['z']
    walls=[]
    style=look['key']
    look['rocks']=[]
    for k,block in enumerate(BLOCKS):
        if block['kind']!='rock':continue
        original=look['items'][k]
        rock=block['id']
        raw=painter['decode'](original['cells'])
        group=dict(index=k,forms=[])
        look['rocks'].append(group)
        for form in forms(block):
            if form=='raw':continue
            key=item_key(rock,form)
            art=ART[key]
            item=dict(key=key,name=block['name']+' · '+FORMS[form],form=form,art=art['name'])
            group['forms'].append(item)
            if form in CUTS:
                colors=art['colors']
                # The 5 cm pickup still uses the registered five-region form.
                inks=[colors[round((len(colors)-1)*i/4)] for i in range(5)]
                recipe=cut_stone_recipe(form,inks)
                grid=paint_recipe(key,raw,recipe)
                count=125 if form=='brick' else 119
                cells=write_icon(key,style,grid,count,finishes['Plain'])
                height,width,_=art['rgba'].shape
                tile=dict(width=width,height=height,rgba=b64encode(art['rgba'].tobytes()).decode())
                path=HERE/'纹理'/style/(key+'.json')
                row=dict(form=form,colors=colors,itemColors=inks,all=tile)
                path.write_text(json.dumps(row,indent=2)+'\n','utf-8')
                item.update(colors=colors,cells=cells,tile=json.loads(path.read_bytes())['all'])
                walls.append(item['tile'])
                continue
            colors,swatch,stamp=moss(art,green,rock=='red_sandstone')
            tones=painter['coating'](surface,dict(colors=colors))
            covered=painter['paint'](raw,stamp,tones,weight)
            assert 0<sum(covered[p]!=v for p,v in raw.items())<len(raw)//2
            grid={p:int.from_bytes(bytes((*rgb[:3],finishes['Rock'])),'little') for p,rgb in covered.items()}
            cells=write_icon(key,style,grid,119,finishes['Rock'])
            sample=b64decode(original['ranks'])
            world={}
            for z in range(14):
                for y in range(10 if z<6 else 7 if z<10 else 5):
                    for x in range(24):
                        j=x+24*(y+10*z)
                        rank=(sample[j//2]>>(4*(j%2)))&15
                        world[x,y,z]=(*bytes.fromhex(original['colors'][rank]),0)
            tinted=painter['paint'](world,swatch,tones,weight)
            assert any(tinted[p]!=v for p,v in world.items())
            changed={p:v for p,v in tinted.items() if world[p]!=v}
            item.update(colors=colors,cells=cells,ranks=original['ranks'],
                        base=original['colors'],cover=painter['encoded'](changed))
            source=dict(host=rock,form=form,condition=block['moss'],colors=colors,
                        mask=swatch,stamp=stamp,weight=weight,sampleOnly=True)
            (HERE/'纹理'/style/(key+'.json')).write_text(json.dumps(source,indent=2,ensure_ascii=False)+'\n','utf-8')
    subprocess.run(['node','--input-type=module','-e',WALL_CHECK],input=json.dumps(walls).encode(),
                   check=True,cwd=ROOT,timeout=30)

def build():
    check_palette()
    mask,turf=templates()
    look=dict(key=STYLE,name=NAME,items=[],bank=BANK,finish=BANK_NAME)
    recipes=[]
    wind=pattern(0)
    for k,(key,colors) in enumerate(zip(TYPES,INKS,strict=True)):
        r=wind if k in (0,BANK) else pattern(k)
        assert len(np.unique(r))==len(colors)
        file=HERE/'纹理'/STYLE/(key+'.json')
        file.parent.mkdir(parents=True,exist_ok=True)
        # Each fixed material has its own WUV1 record. Keep the exact wind
        # gains and the chosen turf pigment, including the stagger offsets.
        tile=volume(k,r,INKS[0] if k==BANK else colors)
        tile=dict(base=colors[len(colors)//2],swatches=colors,**tile)
        source=json.dumps(tile,indent=1)+'\n'
        assert len(source.encode())<=5*1024**2
        file.write_text(source,'utf-8')
        recipes.append(str(file))
        cells=bank_icon(key,turf,colors) if k==BANK else icon(k,r,mask,colors)
        item=dict(name=MATERIALS[k],key=key,colors=colors,cells=cells)
        if k!=BANK:item['art']=ART[key]['name']
        look['items'].append(item)
    binary=subprocess.run(['node','--input-type=module','-e',BAKE],input=json.dumps(recipes).encode(),
                          stdout=subprocess.PIPE,check=True,cwd=ROOT,timeout=45).stdout
    offset=0
    # The comparison page uses an actual section of the encoded material.
    # Select the patch closest to the full volume's rank distribution.
    def distribution(a):
        hist=np.bincount((a>>4).flatten(),minlength=16)+np.bincount((a&15).flatten(),minlength=16)
        return hist/hist.sum()
    for i,item in enumerate(look['items']):
        (w,h,d),_=LAYOUT[i]
        raw=np.frombuffer(binary,dtype='u1',count=w*h*d//2,offset=offset+304).reshape(d,h,w//2)
        if i<BANK:
            # Recover the source painting from the packed nibbles consumed
            # by the preview, including the real multi-layer contact sheets.
            brush=ART[item['key']]['ranks']
            sample=raw[:,0] if i<3 else raw.transpose(1,0,2)
            readback=np.stack((sample&15,sample>>4),axis=-1).reshape(-1,d,w)
            if i<3:readback=readback[0,:,:brush.shape[1]]
            else:readback=np.vstack([np.hstack(row) for row in np.split(readback,h//8)])
            assert np.array_equal(readback,brush),item['name']
        target=distribution(raw)
        cuts=(raw[z:z+14,:10,x:x+12] for z in range(0,d-13,29) for x in range(0,w//2-11,12))
        patch=min(cuts,key=lambda a:np.linalg.norm(distribution(a)-target))
        item['ranks']=b64encode(patch.tobytes()).decode()
        offset+=304+w*h*d//2
    assert offset==len(binary) and offset<=3*1024**2
    rock_studies(look)
    return look,binary

if __name__=='__main__':
    print(len(build()[1]))
