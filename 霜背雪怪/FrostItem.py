"""Build the inventory form and its scale study from the game's own item grids."""
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT/'Tools'), str(ROOT/'Tools/ItemPreview')]
from CompileVoxelArt import grid_part
from VoxelArchive import encode, decode
import structures
import voxel_source

ITEM = HERE/'Models/FrostBombItem.vox'
ARCHIVE = HERE/'Models/frost_bomb.bytes'
STUDY = HERE/'Preview/FrostBombItem.svg'
SHADER = HERE/'FrostIce.js'
CONFIG = ROOT/'Assets/GameResources/Configurations'
PITCH = 50

# X runs left to right, rows advance in +Z, slices go from the base to the wick.
# The broad dark seam borders the white fracture even in a small portrait.
SLICES = (
    '...... ..10.. .0110. .1111. ..10.. ......',
    '..10.. .6101. 212112 111223 .1221. ..12..',
    '.2702. 320612 631213 222124 131142 .1232.',
    '..47.. .4163. 352324 743533 .3446. ..42..',
    '...... .5572. .6443. .7554. .3465. ......',
    '...... .....f ..DD.. ..ED.. ...... ......',
    '...... ....cb ...ab. ...... ...... ......',
)
# Housing of solid blue ice, dry twisted fibre and a frozen tip. No metal or spark.
# Ice comes from the thrown orb and the registered ice block. The collar uses
# 通用浅蓝 and the three fibre shades come from the project's dry grass ramp.
INK = dict(zip('01234567DEabcf', (
    '407da9','5a91c7','70b1cf','8bc4de','94d6f2','b3e5f3','dcf2f7','f5faf8',
    '234997','2e7cca','bd8139','f1c96b','d49840','dcf2f7'), strict=True))


def shader():
    # The sandbox cannot import files from the client. Publish exactly the
    # terminal's material, including its view-dependent reflection.
    source = (ROOT/'Tools/ItemPreview/scene.js').read_text('utf-8')
    start = source.index('const iceSurface=`')
    end = source.index('`;',start+len('const iceSurface=`'))+2
    return ('// Exported by FrostItem.py from ItemPreview/scene.js.\n'+source[start:end]+'\n').encode()


def item(opacity):
    parts = {'蓝冰球身':{}, '冰封口与霜尖':{}, '纤维引线':{}}
    for y,level in enumerate(SLICES):
        for z,line in enumerate(level.split()):
            for x,key in enumerate(line):
                if key!='.':
                    part = '蓝冰球身' if key.isdigit() else '纤维引线' if key in 'abc' else '冰封口与霜尖'
                    parts[part][x-3,y-3,z-3] = bytes.fromhex(INK[key])
    layers,solid = [],{}
    for name,cells in parts.items():
        xyz = np.array(list(cells))
        rgb = np.array([list(c) for c in cells.values()],dtype='u1')
        layer = dict(name=name,visible=True,_source=(xyz,rgb))
        if name!='纤维引线':
            layer['iceOpacity'] = opacity
        layers.append(layer)
        assert solid.keys().isdisjoint(cells)
        solid.update(cells)
    # VXM supplies occupancy and pigment. The matching VOX layers carry
    # optical properties, which the packed Plain byte cannot represent.
    words = {pos:int.from_bytes(rgb+b'\x80','little') for pos,rgb in solid.items()}
    part = grid_part(words,(0,0,0))
    archive = encode([part])
    assert decode(archive)==[part] and part[:2]==((6,7,6),(-3,-3,-3))
    vox,_ = voxel_source.write_vox(voxel_source.freeze(dict(id='frost_bomb',mm=PITCH,layers=layers)))
    return solid,vox,archive


def read_item(path):
    (size,origin,words), = decode(path.read_bytes())
    points = np.array(words,dtype='<u4').reshape(size,order='F')
    return {tuple(p+origin):int(points[tuple(p)]).to_bytes(4,'little')[:3] for p in np.argwhere(points)}


def check(solid,opacity):
    decoded = read_item(ARCHIVE)
    assert decoded==solid
    layers,count,pitch,_ = structures.read_scene(ITEM,6*7*6)
    assert (pitch,count)==(PITCH,len(solid))
    assert {l['name']:(len(l['_source'][0]),l.get('iceOpacity')) for l in layers}=={
        '蓝冰球身':(108,opacity),'冰封口与霜尖':(5,opacity),'纤维引线':(4,None)}
    # The terminal normalises the assembled VOX to its occupied lower corner.
    origin = np.min(list(solid),axis=0)
    assert {tuple(p+origin):bytes(c[:3]) for layer in layers for p,c in zip(*layer['_source'])}==solid
    ice = {tuple(p+origin):layer['iceOpacity'] for layer in layers if 'iceOpacity' in layer
           for p in layer['_source'][0]}
    assert set(solid)-ice.keys()=={p for p,rgb in solid.items() if rgb.hex() in {INK[k] for k in 'abc'}}
    # No floating tip, loose snow, decorative motes or hidden second body.
    remaining = set(solid)
    walk = [remaining.pop()]
    while walk:
        x,y,z = walk.pop()
        for p in ((x-1,y,z),(x+1,y,z),(x,y-1,z),(x,y+1,z),(x,y,z-1),(x,y,z+1)):
            if p in remaining:
                remaining.remove(p)
                walk.append(p)
    assert not remaining
    return decoded,ice


def check_registration():
    spec, = json.loads((HERE/'staged.json').read_bytes())['items']
    game = json.loads((HERE/'Gameplay.json').read_bytes())
    name = ITEM.relative_to(HERE).as_posix()
    form, = (f for f in spec['modelForms'] if f['id']=='frost_bomb')
    assert form['item']==name and form['placed'] is None
    assert name in spec['files'] and name!=game['playerFrostBomb']['model']
    assert form['id']+'.name' in game['localization']
    units = json.loads((HERE/'model-units.json').read_bytes())['models']
    unit, = (m for m in units if m['file']==name)
    archive = ARCHIVE.relative_to(HERE).as_posix()
    assert archive in spec['sources'] and unit['sources'][archive]==sha256(ARCHIVE.read_bytes()).hexdigest()
    assert unit['sha256']==sha256(ITEM.read_bytes()).hexdigest()


def studio():
    # ItemIconRenderer.Record and ItemIcon.shader, plain materials only.
    settings = (CONFIG/'GeneralSettings/ItemPresentationGeneralSetting.asset').read_text('utf-8')
    def number(name):
        return float(re.search(r'^  '+name+r': ([-.0-9]+)',settings,re.M)[1])
    yaw = math.radians(number('iconYaw'))
    tilt = math.radians(number('iconElevation'))
    c,s = math.cos(yaw),math.sin(yaw)
    v,w = math.cos(tilt),math.sin(tilt)
    view = np.array([[c,0,s],[s*w,-v,-c*w],[s*v,w,-c*v]])
    light = re.search(r'iconLight: \{x: (.*?), y: (.*?), z: (.*?)\}',settings)
    sun = np.array(light.groups(),float)
    sun /= np.linalg.norm(sun)
    return view, np.array([[c,0,-s],[0,1,0],[s,0,c]])@sun, number('iconAmbient'), number('iconMargin')


def ice_face(base,light,normal,eye,opacity):
    # Orthographic sample of iceFace in the icon studio. Reflect once at
    # the front interface, irrespective of the number of voxels behind it.
    def smooth(low,high,x):
        u = np.clip((x-low)/(high-low),0.,1.)
        return u*u*(3-2*u)
    r = 2*(normal@eye)*normal-eye
    sky = smooth(-.12,.32,r[1])
    key = np.array([-.49,1.,.36])
    glint = max(0.,r@key/np.linalg.norm(key))**18
    env = (1-sky)*np.array([.16,.24,.31])+sky*np.array([.69,.85,1.])+2.4*glint
    fresnel = .024+.045*(1-np.clip(normal@eye,0.,1.))**5
    alpha = opacity+(max(opacity,.85)-opacity)*smooth(.66,.88,base[0])
    return np.minimum(1.,light*(1-fresnel)+env*fresnel),alpha


def portrait(tag,model,ice):
    view,sun,ambient,margin = studio()
    xyz = np.array(list(model))
    center = (xyz.min(0)+xyz.max(0))/2
    extent = np.linalg.norm(np.ptp(xyz,axis=0)+1)/2
    faces = []
    for xyz,rgb in model.items():
        pos = xyz-center
        base = np.array(list(rgb))/255.
        albedo = np.where(base<=.04045,base/12.92,((base+.055)/1.055)**2.4)
        for axis in range(3):
            normal = np.eye(3)[axis]*np.sign(view[2,axis])
            if tuple(xyz+normal) in model:
                continue
            light = albedo*(ambient+(1-ambient)*max(0,sun@normal))
            alpha = 1.
            if xyz in ice:
                light,alpha = ice_face(base,light,normal,view[2],ice[xyz])
            color = np.where(light<=.0031308,12.92*light,1.055*light**(1/2.4)-.055)
            ink = bytes(np.rint(color*255).astype('u1')).hex()
            a,b = np.delete(np.eye(3),axis,0)
            quad = pos+(normal+np.array([-a-b,a-b,a+b,b-a]))*.5
            xy = (view[:2]@quad.T).T
            path = ' '.join(f'{x:.3f},{y:.3f}' for x,y in xy)
            faces.append((view[2]@pos,path,ink,round(alpha*255)))
    # Blend the assembled surface only once. A stack of translucent paths
    # would make the interior opaque and darken every shared edge.
    paint,coverage = [],[]
    for _,path,ink,alpha in sorted(faces):
        def face(tone):
            return f'<path fill="#{tone}" stroke="#{tone}" d="M{path}Z"/>'
        paint.append(face(ink))
        if ice:
            coverage.append(face(f'{alpha:02x}'*3))
    style = 'stroke-width=".012" stroke-linejoin="round"'
    mask = f'<mask id="{tag}-opacity" {style}>'+''.join(coverage)+'</mask>' if ice else ''
    clip = f' mask="url(#{tag}-opacity)"' if ice else ''
    group = mask+f'<g id="{tag}" {style}{clip}>'+''.join(paint)+'</g>'
    return group,(1-margin)*38/extent


def study(bomb,mask,opacity):
    terrain = CONFIG/'ItemAppearances/Terrain'
    models = {key:read_item(terrain/(key+'.bytes')) for key in ('soil','ice')}
    assert all(len(m)==119 and (np.ptp(list(m),axis=0)==4).all() for m in models.values())
    models['bomb'] = bomb
    definitions,rows = [],[]
    for i,(tag,label) in enumerate(zip(models,('泥土','冰块','冰球炸弹'))):
        model = models[tag]
        ice = mask if tag=='bomb' else dict.fromkeys(model,opacity) if tag=='ice' else {}
        group,scale = portrait(tag,model,ice)
        definitions.append(group)
        x = 244+200*i
        size = ' × '.join(str(n*PITCH//10) for n in np.ptp(list(model),axis=0)+1)
        rows.append(f'''<g transform="translate({x} 0)" text-anchor="middle">
<use href="#{tag}" transform="translate(0 162) scale(22)"/>
<text y="278" font-size="19" font-weight="600">{label}</text>
<text y="305" fill="#afc9d3">{size} cm</text>
<rect x="-46" y="352" width="92" height="92" rx="23" fill="#fff8eb" fill-opacity=".4"/>
<use href="#{tag}" transform="translate(0 398) scale({scale:.5f})"/>
</g>''')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="784" height="472" viewBox="0 0 784 472">
<title>冰球炸弹与泥土、冰块的源尺寸和物品栏图标对照</title>
<defs><linearGradient id="floor" x2="0" y2="1"><stop stop-color="#5a707b"/><stop offset="1" stop-color="#16232d"/></linearGradient>
{''.join(definitions)}</defs>
<rect width="784" height="472" fill="#16232d"/>
<g font-family="Microsoft YaHei, sans-serif" font-size="15" fill="#eef8fb">
<text x="32" y="41" font-weight="600" font-size="21">冰球炸弹</text>
<text x="752" text-anchor="end" y="40" fill="#afc9d3">物品模型　/　静态取景预览</text>
<path d="M32 61H752 M32 329H752" stroke="#395260"/>
<path d="M144 163H744V257H144Z" fill="url(#floor)"/>
<path d="M144 163H744" stroke="#8b9da2"/>
<text x="32" y="161" font-size="18">同一格距</text>
<text x="32" y="187" fill="#afc9d3">每格 5 cm</text>
<text x="32" y="393" font-size="18">物品栏</text>
<text x="32" y="419" fill="#afc9d3">图标 76 px</text>
{''.join(rows)}
</g></svg>
'''.encode('utf-8')


def build(verify):
    def output(path,raw):
        if not verify and (not path.exists() or path.read_bytes()!=raw):
            path.write_bytes(raw)
        assert path.read_bytes()==raw,path
        print(path.name,len(raw),sha256(raw).hexdigest())
    game = json.loads((HERE/'Gameplay.json').read_bytes())
    layers,_,_,_ = structures.read_scene(HERE/game['playerFrostBomb']['model'],65536)
    source, = layers
    opacity = source['iceOpacity']
    assert 0<opacity<1
    solid,vox,archive = item(opacity)
    output(ITEM,vox)
    output(ARCHIVE,archive)
    output(SHADER,shader())
    output(STUDY,study(*check(solid,opacity),opacity))
    if verify:
        check_registration()
    print('Connected cells',len(solid))


if __name__=='__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Verify the models, material and comparison without writing')
    build(parser.parse_args().check)
