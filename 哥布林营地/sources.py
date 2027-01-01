"""棘帽营地 · 项目源数据。编译产物只写入参数指定的本次验证目录。"""
from base64 import b64decode
import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
sys.path.insert(0, str(ROOT/'Tools/ItemPreview'))
import catalogue
from geometry import CORE, Geometry, adapt
from structures import read_scene
from voxel_source import MATERIALS, freeze, write_vox
import world_models as wm

# 输入一律转换成整数格 (横向, 纵深, 高), 颜色 (r, g, b, 项目金属序号)
# 同色不同金属依然独立。树和散布物不经过调色板映射。
def rgba(c, metal=0):
    return (*map(int,c[:3]), metal)


def named(s):
    return rgba(bytes.fromhex(s))


def palette(name, ids=None, stock=0):
    with Image.open(ROOT/'ArtSource/Palettes'/(name+'.png')) as file:
        colors = [rgba(c,stock) for c in np.array(file.convert('RGBA')).reshape(-1,4) if c[3]==255]
    return [colors[n-1] for n in ids] if ids else colors


# 取自角色原色和正式物品的实格。构件沿用材料，物品外形只用于核对，绝不缩放。
SAMPLES = {
    'leather': '8c5e41 936344 a16d4b a07751 b68d62 c6986a d3a36a dfad70',
    'raw_hide': '806152 94705f 9c796b ac8270 b98b79 c49480',
    'hay': '7f441f 8f4e23 aa6128 b67c37 c58d3c d29740 d8a94f e1b052 e8c167 f7ce6e f9dd95',
    'rope': '80633c a17d4b b68d55 d8a764 e4b16a',
    'spruce_log': '3c2513 51311a 5d381d 643f27 6e462b bb9031 d4ab55',
    'wool': 'a4906f cbb795 e2d4c9 f5ece3',
}
STOCK = {key:tuple(map(named,s.split())) for key,s in SAMPLES.items()}


def clan_inks():
    import csv
    with (OUT.parent/'哥布林/全队/Palette.csv').open(encoding='utf-8-sig') as src:
        return {int(row['Index']):named(row['sRGB'][1:]) for row in csv.DictReader(src)}


def audit_stock(cache,request):
    subset=[r for r in request['items'] if r['id'] in STOCK]
    seen=set()
    for part in Geometry(cache).render(dict(request,items=subset)):
        key=part['id']
        cells=np.frombuffer(b64decode(part['cells']),dtype='u1').reshape(-1,7)
        rgb={rgba(p[3:6]) for p in cells}
        if not rgb.issuperset(STOCK[key]):
            raise ValueError((key,'颜色已改变，请复核原始物品',set(STOCK[key])-rgb))
        seen.add(key)
    assert seen==STOCK.keys()


class Extraction(Geometry):
    """编译注册的放置态家具以及旧锻坊 Fallow 的原始篱笆分支。"""
    binary_name = 'CampSources.dll'
    wayside = CORE/'Voxels/Ruins/Geometry/RuinWayside.cs'
    inputs = (*Geometry.inputs, wayside, Path(__file__))

    @staticmethod
    def source():
        text = adapt()
        old = Extraction.wayside.read_text('utf-8-sig')
        fence = old[old.index('static bool Fence('):old.index('const int LastCrop')]
        fence += old[old.index('internal static M Fallow'):old.index('// Carry the gate opening')]
        fence = fence.replace('static M ', 'static VoxelMaterial ').replace('M.', 'VoxelMaterial.')
        reject = 'return VoxelMaterial.Air;\n}\n'
        needle = '    public static void Main('
        if needle not in text or 'VoxelHash.At(' not in fence:
            raise ValueError('复核项目家具或旧锻坊断篱入口')
        text = text.replace(needle, fence+reject+needle, 1)
        # 不使用 BuildPreview 手持态。分别执行 Body 和 Lid，保留安装原点和轴。
        a = text.index('        long remaining = 2_000_000;')
        b = text.index('    // Sample the same palette',a)
        return text[:a]+r"""
        foreach(var row in root.GetProperty("items").EnumerateArray())
        {
            string id = row.GetProperty("id").GetString();
            if (id != "spruce_antique_chest") continue;
            var cfg = row.GetProperty("config").Deserialize<FurnishingConfig>(options);
            cfg.id = id;
            foreach(var part in new[]{Part.Body,Part.Lid}) {
                var data = FurnishingModels.Build(cfg,part,VoxelGrid.CellMeters,out var size,out var corner);
                Console.WriteLine(JsonSerializer.Serialize(new { id, part=part.ToString(), pitch=VoxelGrid.CellMeters,
                    dims=new[]{size.x,size.y,size.z}, origin=new[]{corner.x,corner.y,corner.z}, data }));
            }
        }
        for (uint seed=0;seed<48;seed++) {
            var cells = new List<int[]>();
            for(int z=0;z<=45;z++)
            for(int y=0;y<16;y++) {
                var m = Fallow(new int3(29,y,z-23),seed);
                if(m!=VoxelMaterial.Air)cells.Add(new[]{z,y,(int)m});
            }
            Console.WriteLine(JsonSerializer.Serialize(new { id="Fallow", seed, cells }));
        }
    }
""" + text[b:]


def registered(cache):
    if cache.parent != ROOT/'Logs/Verification' or not cache.is_dir() or not cache.name.startswith('run-'):
        raise ValueError('指定本轮 VerificationStorage 的 Client 目录')
    req, info, _, _ = catalogue.Project(cache=cache).request()
    need = {'spruce_antique_chest','wool_blue','plant_fiber',*STOCK}
    audit_stock(cache,req)
    if need-set(info):
        raise ValueError(need-set(info))
    req['items'] = [r for r in req['items'] if r['id']=='spruce_antique_chest']
    chests, fences = {}, {}
    for row in Extraction(cache).render(req):
        if row['id']=='Fallow':
            rails = [x for x,h,m in row['cells'] if m==47]
            if len(rails)>=42 and len(set(rails))==28:
                fences[row['seed']]=row['cells']
        else:
            assert row['pitch']==.1 and row['dims']==[12,9,10]
            x,y,z = (round(v/.1) for v in row['origin'])
            assert (x,y,z)==(-6,0,-5)
            xyz = {}
            data = np.asarray(row['data'],dtype='<u4').reshape(10,9,12)
            for dz,dy,dx in zip(*np.nonzero(data)):
                c = int(data[dz,dy,dx])
                metal = c>>24 if c>>24<128 else 0
                assert metal in (0, MATERIALS.index('Iron'))
                xyz[x+int(dx),z+int(dz),y+int(dy)] = rgba(c.to_bytes(4,'little'),metal)
            chests[row['part']] = xyz
    assert chests.keys()=={'Body','Lid'} and not set(chests['Body'])&set(chests['Lid'])
    assert len(fences)>=3
    cfg=info['spruce_antique_chest'][1]['storage']
    assert cfg['hinge']==dict(x=0,y=.6,z=.5) and cfg['openDegrees']==94
    return chests, fences


def tree_rows():
    """与 Tools/TerrainPreview/tree-check.mjs 同格式，保留格中心、地下根及原种类。"""
    with (wm.RESOURCES/'ForestGeometry/TreeCells.bytes').open('rb') as file:
        def take(fmt):
            return struct.unpack('<'+fmt,file.read(struct.calcsize('<'+fmt)))
        def byte():
            return take('B')[0]
        def word():
            return take('i')[0]
        assert take('4i') == (0x46475453,6,127,15)
        for i in range(15):
            assert byte()==i
            n=byte()
            file.seek((n&127)+128*byte() if n>127 else n,1)
            rows, runs, count = take('3i')
            cells = {}
            for _ in range(rows):
                key, size=take('HB')
                for _ in range(size):
                    code = word()
                    runs-=1
                    for x in range(code&63, ((code>>6)&63)+1):
                        cells[x-32,(key>>8)-32,(key&255)-8] = (code>>12)&127
            assert runs==0 and len(cells)==count and word()==60600
            file.seek(12,1)
            for _ in range(27):
                if word():
                    file.seek(72,1)
            file.seek(32+word(),1)
            yield i,cells


def palette_world():
    sample=SimpleNamespace(catalogue=SimpleNamespace(environment=wm.parse_asset(wm.ENVIRONMENT.read_bytes())))
    world=wm.WorldModels(sample)
    return world,{name:rgba(c) for name,c in zip(wm.material_names(),world.colors)}


def project_sources(cache):
    world,colors=palette_world()
    scatter={}
    for m,groups in world.scatter():
        if m['id'].count('/')!=2:
            continue
        _,key,num=m['id'].split('/')
        if key not in ('loose_stone_form_0','fern_splayed','hollow_windfall'):
            continue
        (xyz,rgb), = next(iter(groups.values()))
        xyz=xyz[:,[0,2,1]].astype(int)
        half=(xyz.max(0)+1)//2
        half[2]=0
        scatter[key,int(num)] = {tuple(map(int,p)):rgba(c) for p,c in zip(xyz-half,rgb)}
    for family in (0,8):
        for num,form in enumerate(world.environment['groundCover'][family]['forms']):
            data = wm.stamp_cells(form['stamps'],str(family),256)
            scatter[f'cover{family}',num] = {(x,z,y):named(f'{c:06x}') for (z,y,x),c in data.items()}
    trees = {i:{p:rgba(world.colors[m]) for p,m in cells.items()} for i,cells in tree_rows() if i in (0,1,9)}
    chest,fences=registered(cache)
    return SimpleNamespace(colors=colors, scatter=scatter, trees=trees, chest=chest, fences=fences)


def guards():
    # 原件是 5 cm 局部角色格。读出来作独立参照，不混入建筑占格或导出物。
    result={}
    for i in range(1,7):
        path,=(OUT.parent/'哥布林').glob(f'{i:02d}-*/*.vox')
        layers,count,mm,_=read_scene(path,100_000)
        assert mm in (50,None) and [r['name'] for r in layers]==['Goblin','Wood kit']
        body=layers[0]['_source'][0][:,[0,2,1]]
        center=np.rint(np.median(body[body[:,2]<=1],axis=0)).astype(int)
        center[2]=0
        parts=[]
        for layer in layers:
            points,c=layer['_source']
            parts.append({tuple(map(int,p)):tuple(map(int,v)) for p,v in zip(points[:,[0,2,1]]-center,c)})
        assert sum(map(len,parts))==count
        result[i]=parts
    return result


def traveler(cache):
    """工作终端同一玩家绑定、默认外观与站姿。只接受无旋转且正好对齐 5 cm 格的姿态。"""
    from base64 import b64encode
    import player_model as pm
    path,h,_=pm.bindings()
    record,=pm.PlayerGeometry(cache).render(dict(model=b64encode(path.read_bytes()).decode(),
                                                   frames=[[h,0,0]],looks=[{}]))
    cell=record['cell']
    assert cell==.05
    bones=np.frombuffer(b64decode(record['matrices']),'<f4').reshape(-1,4,4).transpose(0,2,1)
    assembly={}
    for segment,m in zip(record['visible'],bones,strict=True):
        grid=np.frombuffer(b64decode(segment['cells']),'<u4').reshape(segment['size'],order='F')
        corner=segment['origin']+m[:3,3]/cell
        assert np.array_equal(m[:3,:3],np.eye(3)) and np.allclose(corner,np.rint(corner),atol=1e-5)
        ijk=np.column_stack(np.nonzero(grid))
        for (x,y,z),value in zip(ijk+np.rint(corner).astype(int),grid[tuple(ijk.T)]):
            p=int(x),-int(z)-1,int(y)
            assembly[p]=rgba(int(value).to_bytes(4,'little'))
    # 以工作终端同一份站姿网格对照全部轴向包围盒，不按角色控制胶囊拉伸美术。
    front=pm.player_mesh(record,dict(Stand=1))['actions'][0]['bounds']
    p=np.array(list(assembly))[:,[0,2,1]]
    assert np.allclose(np.r_[p.min(0),p.max(0)+1]*cell,front) and p[:,1].min()==0
    return assembly
