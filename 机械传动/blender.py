"""Make two native, unscaled boards with one object per joint. No rendering."""
import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector
import numpy as np

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parents[2]/'Tools'/d) for d in ('ItemPreview','')]
from blender_source import make_layer
from voxel_source import sparse
from VoxelArchive import decode

spec=json.loads((HERE/'装配.json').read_text('utf8'))['models']


def board(state,mm,output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene['cell_mm']=mm
    mats={}; expected={}
    for i,(uid,record) in enumerate(spec.items()):
        model=record[state]
        name=record['names']['zh-CN']
        bundle=bpy.data.collections.new(name)
        scene.collection.children.link(bundle)
        root=bpy.data.objects.new(uid,None)
        root.empty_display_size=.05
        bundle.objects.link(root)
        # Last row contains both wheel types and the pump. The two woods stay together.
        row,col=divmod(i,8)
        offset=mm/1000
        if mm==50:
            root.location=((col-(2.5 if row==2 else 3.5))*.9,0,(1-row)*.8)
        elif row<2:
            root.location=((col-3.5)*2.3,0,3.3-row*1.95)
        else:
            root.location=((-8,-4,0,4,7,9)[col],0,-2.1)
        root['ports']=json.dumps(model['ports'])
        root['model_id']=uid
        archive=decode((HERE/model['vxm']).read_bytes())
        for layer,((w,h,d),origin,data) in zip(model['layers'],archive,strict=True):
            x0,y0,z0=origin
            pts=[]; colors=[]
            for j,c in enumerate(data):
                if c:
                    pts.append((x0+j%w,z0+j//(w*h),y0+(j//w)%h))
                    colors.append((c&255,(c>>8)&255,(c>>16)&255,0 if c>>24==128 else c>>24))
            low,grid,palette=sparse(np.array(pts,'i4'),np.array(colors,'u1'))
            key=name+' / '+layer['name']
            obj=make_layer(dict(name=key,offset=low,visible=True),grid,palette,dict(mm=mm,media=[]),mats)
            obj.data.shade_flat()
            obj.parent=root
            obj['motion']=layer['motion']
            obj['origin_xyz_cells']=layer['origin']
            obj['pitch_m']=offset
            bundle.objects.link(obj)
            scene.collection.objects.unlink(obj)
            expected[key]=(uid,len(pts),len(obj.data.polygons))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D':
                continue
            space=area.spaces.active
            space.overlay.show_overlays=False
            space.shading.type='SOLID'
            space.shading.color_type='VERTEX'
            space.shading.show_cavity=True
            space.shading.cavity_type='WORLD'
            view=space.region_3d
            view.view_rotation=Vector((-.32,1,-.20)).to_track_quat('-Z','Y')
            view.view_perspective='ORTHO'
            view.view_distance=5.8 if mm==50 else 16
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/output),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(HERE/output),load_ui=False)
    deps=bpy.context.evaluated_depsgraph_get()
    total=0
    for obj in bpy.context.scene.objects:
        assert tuple(obj.scale)==(1.,1.,1.)
        if obj.type!='MESH':
            continue
        assert expected.pop(obj.name)==(obj.parent['model_id'],obj['voxel_count'],len(obj.data.polygons))
        total+=len(obj.data.polygons)
        for mesh in [obj.data,obj.evaluated_get(deps).data]:
            assert all(abs(v/offset-round(v/offset))<.0001 for pt in mesh.vertices for v in pt.co)
            normals=mesh.corner_normals
            ink=mesh.color_attributes['Pigment'].data
            for face in mesh.polygons:
                assert not face.use_smooth and face.loop_total==4
                assert all(normals[n].vector.dot(face.normal)>.99999 for n in face.loop_indices)
                assert len({tuple(ink[n].color_srgb) for n in face.loop_indices})==1
    assert not expected
    print(output,'checked source and evaluated meshes',total,'quads')


board('item',50,'机械物品.blend')
board('placed',100,'机械安装.blend')
