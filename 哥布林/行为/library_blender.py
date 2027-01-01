"""Blender 5.3 batch import, assemble and verify the six editable performance sets. Never render."""
import bpy
import json
from pathlib import Path
import sys

from mathutils import Vector
import numpy as np

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[3]/'Tools/ItemPreview')]
from blender_source import Package,viewer
from rig import CLAN,Rig,FPS
from build_actions import NAMES
from duty import job

LIB=HERE/'棘帽营务.blend'


def flat(mesh):
    n=len(mesh.polygons)
    normals=np.empty((n,3),'f4')
    split=np.empty((len(mesh.loops),3),'f4')
    smooth=np.empty(n,'?')
    mesh.polygons.foreach_get('normal',normals.ravel())
    mesh.polygons.foreach_get('use_smooth',smooth)
    mesh.corner_normals.foreach_get('vector',split.ravel())
    assert len(split)==n*3 and not smooth.any()
    assert np.allclose(normals[:,None,:],split.reshape(n,3,3),atol=.0001),mesh.name


def import_one(r,slot,marks):
    path=HERE/(r.name+'_Camp.glb')
    scene=bpy.context.scene
    before=set(scene.objects)
    previous=set(bpy.data.actions)
    assert bpy.ops.import_scene.gltf(filepath=str(path))=={'FINISHED'}
    objects=set(scene.objects)-before
    rig,=(o for o in objects if o.type=='ARMATURE')
    mesh,=(o for o in objects if o.type=='MESH' and o.find_armature()==rig)
    assert mesh.parent==rig,(mesh.parent,rig)
    rig.name=rig.data.name=r.name
    mesh.name=mesh.data.name=r.info['zh']+' · 5 cm'
    mesh.data.shade_flat()
    if mesh.data.has_custom_normals:
        bpy.context.view_layer.objects.active=mesh
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    mesh.data.update()
    flat(mesh.data)
    rig['cell_mm']=mesh['cell_mm']=50
    rig['source']=path.name
    rig.location.x=(slot-2.5)*3.4
    rig.data.display_type='STICK'
    for bone in rig.pose.bones:
        bone.custom_shape=None
    collection=bpy.data.collections.new(f'{slot+1:02d} · '+r.info['zh'])
    scene.collection.children.link(collection)
    for obj in objects:
        for parent in tuple(obj.users_collection):
            parent.objects.unlink(obj)
        if obj in (rig,mesh):
            collection.objects.link(obj)
    # Importer stashes tracks. The library owns independent actions, with frame one at the first sample.
    anim=rig.animation_data
    for track in list(anim.nla_tracks):
        anim.nla_tracks.remove(track)
    choice=job(r)[0]
    for act in set(bpy.data.actions)-previous:
        key=act.name
        act.name=r.name+' · '+key
        act.use_fake_user=True
        act['performer']=r.name
        act['take']=key
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        points=fc.keyframe_points
                        pairs=np.empty((len(points),2),'f4')
                        points.foreach_get('co',pairs.ravel())
                        pairs[:,0]+=1
                        pairs[:,0]=np.rint(pairs[:,0])
                        points.foreach_set('co',pairs.ravel())
                        if key=='HighShot' and fc.data_path.startswith('pose.bones["Arrow"].'):
                            for pt in points:
                                pt.interpolation='CONSTANT' if pt.co.x==22 else 'LINEAR'
                        fc.update()
        for c in marks[key]:
            act.pose_markers.new(c['label']).frame=c['frame']
        if key==choice:
            anim.action=act
            anim.action_slot=act.slots[0]
    assert anim.action['take']==choice
    return rig


def inspect(name,marks):
    rig=bpy.data.objects[name]
    skin,=(o for o in rig.children if o.type=='MESH')
    r=Rig(name)
    assert len(r.names)==len(rig.pose.bones)
    assert all(tuple(o.scale)==(1.,1.,1.) for o in [skin,rig])
    mesh=skin.data
    flat(mesh)
    xyz=np.empty((len(mesh.vertices),3),'f4')
    mesh.vertices.foreach_get('co',xyz.ravel())
    xyz=xyz.astype(float)*20
    assert np.max(abs(xyz-xyz.round()))<.0001 and len(xyz)==len(r.points)
    assert all(len(v.groups)==1 and v.groups[0].weight==1 for v in mesh.vertices)
    joints=np.array([r.j[skin.vertex_groups[v.groups[0].group].name] for v in mesh.vertices])
    assert sorted(zip(joints,map(tuple,xyz.round())))==sorted(zip(r.joints,map(tuple,r.points)))
    ink=mesh.color_attributes['Color']
    color=np.empty((len(ink.data),4),'f4')
    ink.data.foreach_get('color_srgb',color.ravel())
    index=np.empty(len(mesh.loops),'i4')
    mesh.loops.foreach_get('vertex_index',index)
    if ink.domain=='POINT':
        color=color[index]
    colors=np.rint(color*255).astype('u1').reshape(-1,3,4)
    assert np.all(colors==colors[:,:1])
    assert sorted(map(tuple,colors[:,0]))==sorted(map(tuple,r.rgba[r.ix[::3]]))
    actions={a['take']:a for a in bpy.data.actions if a.get('performer')==name}
    reference=r.read_actions(HERE/(name+'_Camp.glb'))
    assert set(actions)==set(reference)
    scene=bpy.context.scene
    deps=bpy.context.evaluated_depsgraph_get()
    out=np.empty_like(xyz,dtype='f4')
    worst=frames=0
    for k,action in actions.items():
        data=reference[k]
        artist=rig.animation_data
        artist.action=action
        artist.action_slot=action.slots[0]
        assert tuple(np.rint(action.frame_range))==(1,len(data)),(action.name,action.frame_range[:],len(data))
        assert sorted(m.frame for m in action.pose_markers)==sorted(c['frame'] for c in marks[k])
        if k=='HighShot':
            # Verify the discontinuity on the reopened rig, including a sample between display frames.
            pose=[]
            for t,sub in [(22,0.),(22,.5),(23,0.)]:
                scene.frame_set(t,subframe=sub)
                pose.append(np.array(rig.evaluated_get(deps).pose.bones['Arrow'].matrix_basis))
            assert np.max(abs(pose[0]-pose[1]))<1e-5 and np.linalg.norm(pose[2][:3,3]-pose[0][:3,3])>5
        matrices=(r.world(data) @ r.inv)[:,:,:3]
        for f,ms in enumerate(matrices):
            scene.frame_set(f+1)
            evaluated=skin.evaluated_get(deps)
            evaluated.data.vertices.foreach_get('co',out.ravel())
            if f in (0,len(data)//2,len(data)-1):
                flat(evaluated.data)
            posed=np.einsum('nij,nj->ni',ms[joints,:,:3],xyz)+ms[joints,:,3]
            error=float(np.max(abs(out-posed*.05)))
            assert error<.000025,(name,k,f+1,error)
            worst=max(worst,error)
            frames+=1
    print('CHECKED',name,len(actions),frames,round(worst*1000,6),'mm',flush=True)


def main():
    assert bpy.app.background and bpy.app.factory_startup and not bpy.data.filepath
    sheet=json.loads((CLAN/'animation-audio.json').read_text('utf8'))['tracks']
    marks={name:{row['clip']:row['cues'] for row in sheet
                 if row['path']=='行为/'+name+'.poses.json'} for name in NAMES}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.fps=FPS
    scene.frame_start=1
    scene.frame_end=65
    rigs=[import_one(Rig(name),i,marks[name]) for i,name in enumerate(NAMES)]
    scene.frame_set(23)
    scene.unit_settings.system='METRIC'
    for o in scene.objects:
        o.select_set(o==rigs[0])
    bpy.context.view_layer.objects.active=rigs[0]
    for space,region in viewer.viewports():
        space.shading.type='SOLID'
        viewer.style(space.shading)
        space.overlay.show_overlays=False
        view=space.region_3d
        view.view_perspective='ORTHO'
        view.view_rotation=Vector((-.14,-1,.21)).to_track_quat('Z','Y')
        view.view_location=(0.,0.,1.1)
        view.view_distance=21*space.lens/60
    Package.save_scene(LIB)
    scene=bpy.context.scene
    assert len(scene.objects)==12 and scene.render.fps==FPS
    for key in NAMES:
        inspect(key,marks[key])


if __name__=='__main__':
    main()
