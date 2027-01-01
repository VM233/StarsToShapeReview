"""为「方案自检.mjs --sources」只读提取巢和骨架，数据经内存返回，不保存工程或渲染。"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if '--nest-source' not in sys.argv:
    sys.path.insert(0, str(HERE.parents[2] / 'Tools' / 'ItemPreview'))
    from blender_batch import run_blender

    output = run_blender(Path(__file__), None, '--nest-source')
    rows = [row[5:] for row in output.splitlines() if row.startswith(b'NEST ')]
    if len(rows) != 1:
        raise RuntimeError('未收到唯一的鸟巢数据')
    sys.stdout.buffer.write(rows[0])
    sys.exit(0)

import base64
import json
from collections import Counter
import bpy
import numpy as np


def check(condition, detail):
    if not condition:
        raise ValueError(f'{Path(bpy.data.filepath).name} / {detail}')


def open_source(name):
    bpy.ops.wm.open_mainfile(filepath=str(HERE / (name + '.blend')), load_ui=False)
    return bpy.context.scene


def lattice(point, pitch):
    result = tuple(round(x / pitch) for x in point)
    check(all(abs(n * pitch - v) < 1e-6 for n, v in zip(result, point)), f'离格 {point}')
    return result


def srgb(channel):
    x = channel * 12.92 if channel <= .0031308 else 1.055 * channel ** (1 / 2.4) - .055
    return round(x * 255)


def read_nest(name):
    scene = open_source(name)
    check(scene['source_vox'] == name + '.vox' and abs(scene['voxel_cell_meters'] - .1) < 1e-6, '源造型')
    origin = tuple(scene['standing_origin_m'])
    check(lattice(origin, .1) == (0, 0, 1), '站立原点')
    found = Counter()
    for obj in scene.objects:
        if obj.type != 'MESH':
            continue
        check(abs(obj['voxel_cell_meters'] - .1) < 1e-6, obj.name)
        mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        points = [lattice(obj.matrix_world @ v.co, .1) for v in mesh.vertices]
        colors = [tuple(map(srgb, mat.diffuse_color[:3])) for mat in mesh.materials]
        for face in mesh.polygons:
            corners = [points[i] for i in face.vertices]
            check(len(corners) == 4 and not face.use_smooth, f'{obj.name} 面 {face.index}')
            lo = tuple(map(min, zip(*corners)))
            hi = tuple(map(max, zip(*corners)))
            check(sorted(b-a for a, b in zip(lo, hi)) == [0, 1, 1], '非整格面')
            normal = obj.matrix_world.to_3x3() @ face.normal
            axis = max(range(3), key=lambda k: abs(normal[k]))
            sign = 1 if normal[axis] > 0 else -1
            cell = list(lo)
            if sign > 0:
                cell[axis] -= 1
            cell[2] -= 1
            found[(*cell, *colors[face.material_index], axis, sign)] += 1
    cells = set(key[:6] for key in found)
    check(len(cells) == scene['occupied'] and len(found) == len(cells)*6 and
          all(count == 1 for count in found.values()), '缺面、重复格或同格材色不一致')
    return sorted(cells)


def read_bird(file, expected):
    scene = open_source('Bird-Nest' + file)
    rig = scene.objects['Rig']
    skin = scene.objects['Geometry']
    check(scene.render.fps == 24 and scene.render.fps_base == 1, '动作帧率')
    check(abs(rig['voxel_cell_meters'] - .05) < 1e-6, '鸟格尺寸')
    check({a.name for a in bpy.data.actions if a.name.startswith('Nest')} == set(expected), '动作清单')
    check(any(m.type == 'ARMATURE' and m.object == rig for m in skin.modifiers), '未绑定动画骨架')
    names = [g.name for g in skin.vertex_groups]
    vertices = []
    for v in skin.data.vertices:
        check(len(v.groups) == 1 and v.groups[0].weight == 1, f'非刚性绑定 {v.index}')
        vertices.append((v.groups[0].group, lattice(v.co, .05)))
    surfaces = []
    for p in skin.data.polygons:
        corners = [vertices[i] for i in p.vertices]
        check(len({g for g, _ in corners}) == 1 and not p.use_smooth, f'鸟身面 {p.index}')
        surfaces.append([corners[0][0], [pt for _, pt in corners]])
    if file == 'Rest':
        rig_data['groups'] = names
        rig_data['surfaces'] = surfaces
    else:
        check(names == rig_data['groups'] and surfaces == rig_data['surfaces'], '三份鸟身或分组不一致')
    rig.animation_data.use_nla = False
    bones = [(rig.pose.bones[n], rig.data.bones[n].matrix_local.inverted()) for n in names]
    for name in expected:
        action = bpy.data.actions[name]
        start, end = action.frame_range
        check(start == 1 and end.is_integer() and 1 < end <= 73, name + ' 帧域')
        rig.animation_data.action = action
        rig.animation_data.action_slot = action.slots[0]
        # 120 Hz 整数时标。两组采样都包含首尾，重合的时刻只求值一次。
        stop = int(end - start) * 5
        ticks = sorted(set(range(0, stop+1, 5)) | set(range(0, stop+1, 4)))
        poses = np.empty((len(ticks), len(bones), 3, 4), dtype='<f4')
        for i, tick in enumerate(ticks):
            scene.frame_set(1 + tick // 5, subframe=(tick % 5) / 5)
            for g, (bone, inv) in enumerate(bones):
                m = bone.matrix @ inv
                if name == 'NestReturn':
                    m = rig.matrix_world @ m
                poses[i, g] = m[:3]
        rig_data['motions'][name] = [ticks, base64.b64encode(poses).decode('ascii')]


plans = json.loads((HERE / '巢内适配.json').read_text('utf-8'))['variants']
rig_data = {'nests': [read_nest(v['model']) for v in plans], 'motions': {}}
read_bird('Rest', ['NestReturn', 'NestRest', 'NestWatch'])
read_bird('Sleep', ['NestSettle', 'NestSleep'])
read_bird('Actions', ['NestDoze', 'NestWake', 'NestRise', 'NestWeave', 'NestLaunch',
                      'NestPick', 'NestPreen', 'NestTend', 'NestAlert'])
print('NEST ' + json.dumps(rig_data, separators=(',', ':')), flush=True)
