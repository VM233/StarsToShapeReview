"""Blender 5.3 后台源工程写入与重开核验。无渲染、外部链接或内嵌脚本。"""
import bpy
import numpy as np
import json
import sys
from pathlib import Path
from mathutils import Vector

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[2]/'Tools/ItemPreview'))
sys.path.insert(0,str(HERE))
import logic
from blender_source import Package,viewer,make_layer
from voxel_source import boundaries,MATERIALS

def compare(mesh,expected,offset,ident):
    xyz,indices,ink=expected
    v=np.empty_like(xyz)
    loops=np.empty_like(indices)
    assert len(mesh.polygons)==len(ink) and len(mesh.vertices)==len(v) and len(mesh.loops)==len(loops)
    mesh.vertices.foreach_get('co',v.ravel())
    mesh.loops.foreach_get('vertex_index',loops.ravel())
    assert np.array_equal(indices,loops) and np.allclose(v+offset,xyz,atol=2e-6),ident
    normal=np.empty((len(ink),3),'f4')
    mesh.polygons.foreach_get('normal',normal.ravel())
    corner=np.empty((len(loops),3),'f4')
    mesh.corner_normals.foreach_get('vector',corner.ravel())
    smooth=np.empty(len(ink),'?')
    mesh.polygons.foreach_get('use_smooth',smooth)
    if smooth.any() or not np.allclose(normal[:,None,:],corner.reshape(-1,4,3),atol=.0001):
        raise ValueError((ident,'体素折角法线错误'))
    assert np.all(np.max(abs(normal),axis=1)>.9999)
    rgba=np.empty((len(loops),4),'f4')
    mesh.color_attributes['Pigment'].data.foreach_get('color_srgb',rgba.ravel())
    colors=(rgba[:,:3].reshape(-1,4,3)*255).round().astype('u1')
    if not np.all(colors==ink[:,None,:3]):
        raise ValueError((ident,'面色不符'))
    index=np.empty(len(ink),'i4')
    mesh.polygons.foreach_get('material_index',index)
    stock=np.asarray([MATERIALS.index(m.name) for m in mesh.materials])
    if not np.array_equal(stock[index],ink[:,3]):
        raise ValueError((ident,'金属类别错误'))


def make(name,folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    viewer.configure_scene(scene)
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=1
    scene['cell_mm']=100
    stock={}
    expected={}
    design=logic.DESIGNS[int(name[:2])-1]
    units={key:part for part in logic.pieces(design) for key in part['layers']}
    scene['logical_whole']=design['whole']
    scene['role']=design['function']
    with np.load(folder/(name+'.npz'),allow_pickle=False) as data:
        info=json.loads(str(data['info']))
        scene.name=scene['model_id']=info['id']
        for i,layer in enumerate(info['layers']):
            grid,palette=data[f'g{i}'],data[f'p{i}']
            obj=make_layer(layer,grid,palette,info,stock)
            obj['cell_mm']=100
            unit=units.get(layer['name'])
            if unit:
                obj['logical_unit']=unit['name']
                for key in ('function','response','connection','detachable'):
                    obj[key]=unit[key]
            verts,corners,ink=boundaries(grid,palette)
            verts+=layer['offset']
            verts*=.1
            expected[obj.name]=(verts,corners,ink)
            if unit and 'motion' in unit:
                desc=unit['motion']
                obj['motion']=json.dumps(desc,ensure_ascii=False)
                ids=np.nonzero(verts[:,2]>=desc['freeBelow']*.1-1e-6)[0].tolist()
                assert 0<len(ids)<len(verts)
                obj.vertex_groups.new(name='固定布边').add(ids,1.,'REPLACE')
            obj.data.shade_flat()
            obj.data.update()
    bpy.context.view_layer.update()
    # 由实际顶点在观察平面上的范围取景，沿用模型管线的正交镜头换算。
    xyz=np.concatenate([v[0] for v in expected.values()])
    yaw=(-.56 if name.startswith('02') else .5)
    rotation=Vector((yaw,-1.,.39)).to_track_quat('Z','Y')
    axes=np.array(rotation.to_matrix())
    projected=xyz@axes
    low,high=projected.min(0),projected.max(0)
    span=high-low
    for space,region in viewer.viewports():
        view=space.region_3d
        view.view_perspective='ORTHO'
        view.view_rotation=rotation
        view.view_location=(axes@((high+low)*.5)).tolist()
        width,height=max(region.width,1),max(region.height,1)
        view.view_distance=1.08*space.lens/60*max(span[0]/width,span[1]/height)*max(width,height)
        space.overlay.show_overlays=False
    Package.save_scene(HERE/'模型'/(name+'.blend'))
    scene=bpy.context.scene
    assert set(scene.objects.keys())==set(expected) and scene['cell_mm']==100
    assert scene['logical_whole']==design['whole']
    deps=bpy.context.evaluated_depsgraph_get()
    for obj in scene.objects:
        assert tuple(obj.scale)==(1.,1.,1.) and tuple(obj.rotation_euler)==(0.,0.,0.)
        unit=units.get(obj.name)
        if unit:
            assert obj['logical_unit']==unit['name'] and obj['function']==unit['function']
        else:
            assert not any(k in obj for k in ('logical_unit','function','response','connection','detachable','motion'))
        if unit and 'motion' in unit:
            assert json.loads(obj['motion'])==unit['motion']
            assert all(bool(v.groups)==(v.co.z>=unit['motion']['freeBelow']*.1-1e-6) for v in obj.data.vertices)
        pos=np.array(obj.location)
        assert np.allclose(pos,(0.,0.,0.))
        for ob in (obj,obj.evaluated_get(deps)):
            compare(ob.data,expected[obj.name],pos,obj.name)
    print('CHECKED',name,len(expected),sum(len(v[2]) for v in expected.values()),'faces')


if __name__=='__main__':
    assert bpy.app.factory_startup and bpy.app.background and not bpy.data.filepath
    run,spec=sys.argv[sys.argv.index('--')+1:]
    for item in json.loads(spec):
        make(item,Path(run))
