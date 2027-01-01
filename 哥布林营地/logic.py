"""四座建筑的逻辑归属。连接、动作边界和烘焙自同一处读取。"""
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
FLAG=dict(type='cloth',axis='z',pins=[[33,42,26],[39,42,29],[43,42,27]],
          support='风旗吊绳',freeBelow=37)


def part(layer,where,role,effect,*,name=None,**more):
    return dict(name=name or layer,layers=[layer],connection=where,
                detachable=True,function=role,response=effect,**more)


def building(reason,role,effect,*pieces,focus=None):
    return dict(whole=False,reason=reason,function=role,response=effect,
                preview='预览.html',children=pieces,**(dict(focus=focus) if focus else {}))


DESIGNS=(
    building('主杆、斜脊和拉桩按材料格搭建。张紧的棚面、入口皮帘和两件卧具分别处理。',
        '轮哨时让出通道，给换下来的斥候留一处背风位。','承重杆失效时不能继续占用。皮帘和卧具各自核对，无须连同棚体清掉。',
        part('缝皮棚面','偏脊向两侧地桩拉紧','挡雨。补皮、针脚和搭缝随整片皮面。','张紧时保持轮廓。松桩才失去遮蔽，不作自由悬布。'),
        part('挡风皮帘','门侧卷束','遮风，卷起后给背负装备者让路。','当前扎起，束带跟帘。解开须复核入口，未制作开合动作。'),
        part('草席','棚内地面','标记一处可坐卧的位置。','席位被占时等待。搬走后取消这处休息位。'),
        part('皮卷','贴着草席一端','卷起未铺的兽皮。','可独自搬走，卷束随行，不占另一张床位。')),
    building('残干、横担、台板、护板和吊绳按材料格保留。独木梯负责攀登，风旗作为一整片布受风。',
        '从路口登台望风，换岗时按同一条梯退下。','台板失去落脚点或断梯时改在地面守望。取下风旗后绳环留在断枝上，哨位照常使用。',
        part('独木梯','前缘接台板，梯脚落地','四个脚窝组成一条攀登路线。','中段断开就停在地面。行为页可对照完整与断梯。',preview='预览.html'),
        part('风旗布面','上沿穿过三道绳环，靠枝的布边压紧','下摆指示来风。两片浅色补纹和撕开的尾端属于同一面旗。','上沿固定，布面受风摆起，收风后回落。取下就停止模拟，不改变警戒状态。',name='风旗',motion=FLAG),
        focus='风旗'),
    building('斜架与拉绳逐格支承绷皮。兽皮和活动腰绳相连，盾坯可另取。',
        '把湿皮撑开晾晒，萨满可检查松紧。','手能触到完整绳头才拉紧一次。绳头断开便停手，架体不跟着晃。',
        part('张开的兽皮','沿边缘九道绳眼拉住','由绳眼把湿皮拉平。','多点张紧，不随环境风自由摆动。卸皮后取消拉绳目标。',children=[
            part('右侧腰绳','右腰绳眼牵至手边','收紧绳结，提供右手接触点。','拉动只作用于绳头。松手回落，绳断不再播放抓握。',preview='预览.html')]),
        part('盾坯','斜靠左侧支脚','临时摆放待加工的盾坯。','能独自取走，支架与绷皮保持不动。')),
    building('矮桩、编墙、覆草和压杆均按材料格搭建。门侧编篱与卧铺可分别撤走。',
        '让轮休者退入棚内，在卧草前坐下。','入口或铺位被占时留在棚外。遮蔽和能否躺下分别判断。',
        part('迎风编篱','门旁两端的地桩','遮住通道的一侧，让休息处背风。','篱条、短桩和绑绳同拆。移开只重查门侧净空。'),
        part('卧草与枕边','草顶下，编墙内侧','一处睡位，卧草和枕边一起承接躺卧。','占用时后来者在外等。撤掉卧草便不能睡下。',preview='预览.html')))


def pieces(record):
    for child in record.get('children',()):
        yield child
        yield from pieces(child)


def flag_data(parts,origin):
    cloth=next((p for p in parts if p['key']=='banner'),None)
    if not cloth:return
    # The model manifest uses normalized X/up/depth. Single and assembled stage
    # use X/depth/up. Derive both from the same seam, including the support area.
    lo,hi=cloth['lo'],cloth['hi']
    pins=[[x+origin[0],h+origin[2],y+origin[1]] for x,h,y in FLAG['pins']]
    cloth['motion']=dict(FLAG,pins=pins,mm=100,top=FLAG['freeBelow']+origin[2],
                         bounds=[lo[0],lo[2],lo[1],hi[0],hi[2],hi[1]])


def material_names(file):
    # 精确使用配方中的色卡，不取屏幕颜色，也不把相近的木料并在一起。
    import craft
    from structures import read_scene
    by_ink={}
    for name,swatch in (
            ('云杉木',craft.SPRUCE),('云杉原木',craft.TREE),('皮革',craft.SKIN),
            ('生兽皮',craft.PELT),('干草',craft.STRAW),('绳索',craft.CORD),('羊毛',craft.WOOL),
            ('深蓝布',(craft.INK,craft.DENIM)),('云杉树皮',(craft.BARK,)),('云杉切面',(craft.CUT,))):
        for ink in swatch:
            assert ink not in by_ink, (name,ink)
            by_ink[ink]=name
    layers,_,_,_=read_scene(file,1_000_000,include_faces=False)
    table={}
    for layer in layers:
        label=layer['name']
        used={tuple(map(int,ink)) for ink in layer['_source'][1]}
        semantic=by_ink.copy()
        # The rig uses skin swatches for the dark cuts in timber as well.
        # Resolve these within the authored part, not from RGB alone.
        if label=='缝皮棚面':
            semantic[craft.BARK]='皮革'
        elif label=='张开的兽皮':
            for color in (*craft.SKIN,craft.BARK):
                semantic[color]='生兽皮'
        elif label not in ('挡风皮帘','皮卷'):
            for color in craft.SKIN:
                semantic[color]='云杉木' if label in ('劈板台面','盾坯') else '云杉原木'
        textures={'干草':'Hay','云杉木':'SprucePlank','云杉原木':'Wood'}
        colors={}
        for ink in sorted(used):
            name=semantic[ink]
            colors['#%02X%02X%02X'%ink[:3]]=dict(name=name,texture=textures[name]) if name in textures else name
        assert len(used)==len(colors)
        table[label]=colors
    return table


def scenery_palette():
    # 只关联铺地、树和断篱实际引用的来源，避免跨物件按相似色猜材质。
    from sources import palette_world
    from craft import STONE
    _,inks=palette_world()
    names={'Soil':'土壤','Mud':'泥土','Grass':'草地','Leaves':'树叶',
           'GoldenLeaves':'黄叶','Wood':'木材','SprucePlank':'云杉木板'}
    def table(*keys):
        return {'#%02X%02X%02X'%inks[k][:3]:[names[k],k] for k in keys}
    ground=table('Soil','Mud','Grass','Leaves','GoldenLeaves')
    ground.update({'#%02X%02X%02X'%c[:3]:['石头',''] for c in STONE})
    return {'base':ground,'bank':ground,'fence':table('Wood','SprucePlank'),
            'leaves':table('Leaves','GoldenLeaves'),'tree':table('Wood')}


def offline_textures(rows,tools,run):
    """Bake just this exhibit's unlit samples for opening the HTML from disk."""
    import subprocess
    from base64 import b64decode
    from io import BytesIO
    from PIL import Image
    from catalogue import Project
    ids={v['texture'] for row in rows for table in row['materials'].values()
         for v in table.values() if isinstance(v,dict)}
    ids.update(key for table in scenery_palette().values() for _,key in table.values() if key)
    packet={'surfaces':[]}
    def receive(**frame):
        if 'faceTextures' in frame:packet['pack']=frame['faceTextures']
        surface=frame.get('model',{}).get('surface')
        if not surface or surface['material'] not in ids:return
        if 'turf' in surface:
            with Image.open(BytesIO(b64decode(surface['turf']))) as image:
                packet['turf']=dict(width=image.width,height=image.height,data=list(image.convert('RGBA').tobytes()))
        packet['surfaces'].append(surface)
    result=Project(cache=run).build(receive)
    if result['issues']:raise ValueError(result['issues'])
    script="""
import {decodeFacePack,textureSamples} from './surfaces.js';
import fs from 'node:fs';
const {surfaces,turf,pack}=JSON.parse(fs.readFileSync(0,'utf8'));
const configured=pack?decodeFacePack(pack):new Map();
const book={};
for(const s of surfaces){
  const set=textureSamples(s,s.turf?turf:null,configured.get(s.faceId));
  for(const tile of set.faces)tile.data=Buffer.from(tile.data).toString('base64');
  book[set.id]=set;
}
process.stdout.write(JSON.stringify(book));
"""
    proc=subprocess.run(['node','--input-type=module','-e',script],cwd=tools,
                        input=json.dumps(packet).encode(),capture_output=True,timeout=45,
                        creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode:raise ValueError(proc.stderr.decode('utf8','replace')[-800:])
    return """\nif(parent===window||location.protocol==='file:'){
  const samples="""+proc.stdout.decode('utf8')+""";
  textureViews.use(async id=>{
    const set=samples[id];
    if(!set)return null;
    for(const tile of set.faces)if(typeof tile.data==='string')
      tile.data=Uint8ClampedArray.from(atob(tile.data),c=>c.charCodeAt(0));
    return set;
  });
}\n"""


def write(models,run):
    def digest(path):
        with (HERE/path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
    rows=[]
    for item,record in zip(models,DESIGNS,strict=True):
        prefix='模型/'+item['name']
        vox,source=prefix+'.vox',prefix+'.blend'
        layers=[key for part in pieces(record) for key in part['layers']]
        assert len(layers)==len(set(layers)) and set(layers)<=set(item['layers'].values())
        rows.append(dict(record,file=vox,name=item['title'],materials=material_names(HERE/vox),
                         sha256=digest(vox),sources={source:digest(source)}))
    manifest=json.dumps(dict(version=1,models=rows),ensure_ascii=False,indent=2)
    (HERE/'model-units.json').write_text(manifest+'\n','utf-8')
    tools=HERE.parents[2]/'Tools/ItemPreview'
    generated='// Generated by build.py from ItemPreview.\n'
    for name,output in [('cloth','cloth-preview'),('surface_probe','probe-preview')]:
        raw,marker,_=(tools/(name+'.js')).read_text('utf8').rpartition('\nexport {')
        assert marker
        if name=='surface_probe':
            viewer,marker,_=(tools/'texture_view.js').read_text('utf8').rpartition('\nexport {')
            dependency="import {textureViews} from './texture_view.js';"
            assert marker and raw.startswith(dependency)
            raw=viewer+raw[len(dependency):]+offline_textures(rows,tools,run)
            info=[{k:r[k] for k in ('name','materials','children')} for r in rows]
            raw+='\nconst CAMP_SCENERY='+json.dumps(scenery_palette(),ensure_ascii=False,separators=(',',':'))+';'
            raw+='\nconst CAMP_UNITS='+json.dumps(info,ensure_ascii=False,separators=(',',':'))+';'
        (HERE/(output+'.js')).write_text(generated+raw+'\n','utf8')
    (HERE/'probe-preview.css').write_text((tools/'surface_probe.css').read_text('utf8'),'utf8')
