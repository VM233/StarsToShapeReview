"""以项目地形采样器里的 VoxelCell 编译围石，预览复用正式原石的 WUF1。"""
from base64 import b64decode
from pathlib import Path
import json
import os
import subprocess
import sys

import numpy as np

here=Path(__file__).resolve().parent
root=here.parents[2]
sys.path[:0]=[str(root/'Tools/ItemPreview'),str(root/'Tools/TerrainPreview')]
from geometry import Geometry
from Config.build import build
from catalogue import material_names

FILE='围石.地形.bytes'
LAYER='地形 · 安山岩'
SIZE=(12,3,12)
FIRST=(-6,0,-6)


class Ring(Geometry):
    binary_name='StoneRing.dll'

    def __init__(self,cache):
        super().__init__(cache)
        self.inputs=(here/'地形围石.cs',cache/'Sampler.dll')

    def invoke(self,args,text):
        return super().invoke([*args[:-1], '/r:'+str(self.cache/'Sampler.dll'), args[-1]],text)

    def source(self):
        return self.inputs[0].read_text('utf-8-sig')+"""
internal static class Preview
{
    public static void Main(string[] args)
    {
        System.Runtime.Loader.AssemblyLoadContext.Default.Resolving += (context, name) =>
            name.Name.StartsWith("UnityEngine.") ?
            context.LoadFromAssemblyPath(System.IO.Path.Combine(args[0], name.Name + ".dll")) : null;
        Export();
    }

    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
    static void Export()
    {
        const int w = CampfireStoneRing.Width, h = CampfireStoneRing.Height;
        for (int turns = 0; turns < 4; turns++)
        {
            var words = new uint[w*h*w];
            CampfireStoneRing.Visit(turns, (x, y, z, cell) =>
            {
                int index = x+w/2+w*(y+h*(z+w/2));
                if (x < -w/2 || x >= w/2 || z < -w/2 || z >= w/2 || y < 0 || y >= h ||
                    words[index] != 0 || !cell.IsValid || !cell.IsSolid || cell.IsMossCovered ||
                    cell.Amount != 255 || cell.Material != VoxelMaterial.Stone)
                    throw new InvalidOperationException("Terrain cell mismatch");
                words[index] = cell.Packed;
            });
            var bytes = new byte[4*words.Length];
            Buffer.BlockCopy(words, 0, bytes, 0, bytes.Length);
            Console.WriteLine(Convert.ToBase64String(bytes));
        }
    }
}
"""

    def grids(self):
        self.compile()
        args=[self.dotnet,'exec','--runtimeconfig',self.runtime,self.binary,self.modules]
        return [np.frombuffer(b64decode(line,validate=True),'<u4').reshape(SIZE,order='F')
                for line in Geometry.invoke(args,'').splitlines()]


def generate(work):
    work=Path(work).resolve(strict=True)
    if work.parent!=root/'Logs/Verification' or not (work/'.verification-run').is_file():
        raise ValueError('请输入本次核对目录')
    cache=work/'terrain'
    build(cache,None,describe=False,environment=dict(os.environ,TEMP=str(work),TMP=str(work)),
          flags=subprocess.CREATE_NO_WINDOW)
    grids=Ring(cache).grids()
    assert len(grids)==4
    base=grids[0]
    for turns,grid in enumerate(grids):
        np.testing.assert_array_equal(grid,np.rot90(base,-turns,axes=(0,2)))
    return base.tobytes(order='F')


def read_cells(raw):
    field=np.frombuffer(raw,'<u4').reshape(SIZE,order='F')
    values=np.unique(field[field!=0])
    assert len(values)==1
    word=int(values[0])
    assert word&255==material_names().index('Stone') and (word>>8)&255==255
    assert not np.any((field[:,1:,:]!=0)&(field[:,:-1,:]==0))
    return [tuple(map(int,p)) for p in np.argwhere(field!=0)+FIRST]


def rock_tones(cells):
    from catalogue import Project, placement
    from rock_families import HOSTS
    project=Project()
    request,info,_,_=project.request()
    mat=material_names().index('Stone')
    row=info[HOSTS['Stone'][0]]
    assert row[1]['material']==mat
    desc=placement(root,dict(kind='Rock',material='Stone'),row[5],mat,{})
    script="""
import {decodeFacePack,surfaceSampler} from './surfaces.js';
import fs from 'node:fs';
const {surface,cells,pack} = JSON.parse(fs.readFileSync(0,'utf8'));
const tiles=decodeFacePack(pack).get(surface.faceId);
if (!tiles?.volume) throw new Error('Stone volume not assigned');
const sample = surfaceSampler(surface,null,null,tiles);
process.stdout.write(JSON.stringify(cells.map(([x,y,z])=>{
    const color=sample(x,y,z,1,1);
    for(let i=0;i<3;i++)for(const d of [-1,1])
        if (sample(x,y,z,i,d)!==color) throw new Error('Per-face terrain source changed');
    return color.toString(16).padStart(6,'0');
})));
"""
    payload=json.dumps(dict(surface=desc,cells=cells,pack=request['faceTextures'])).encode()
    raw=subprocess.run(['node','--input-type=module','-e',script],input=payload,
                       cwd=root/'Tools/ItemPreview',stdout=subprocess.PIPE,check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    return dict(zip(cells,json.loads(raw.stdout),strict=True))


def bake(work):
    raw=generate(work)
    coords=read_cells(raw)
    assert np.array_equal(np.min(coords,0),FIRST)
    assert np.array_equal(np.max(coords,0)+1,np.add(FIRST,SIZE))
    colors=rock_tones(coords)
    (here/FILE).write_bytes(raw)
    assert read_cells((here/FILE).read_bytes())==coords
    print('地形围石',len(coords),'格，4 个朝向一致，正式原岩纹理',len(set(colors.values())),'色')
    return colors
