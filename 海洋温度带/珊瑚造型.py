"""海洋温度带的珊瑚原格。默认核对本机数据，--emit 输出供 PowerShell 发布的 JSON。"""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path

from PIL import Image

HOME = Path(__file__).resolve().parent
PALETTES = HOME.parents[1] / 'Palettes'
BUNDLE = '珊瑚群落.txt'
NEIGHBOURS = ((-1, 0, 0), (1, 0, 0), (0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1))
SIDES = ((-1, 0), (1, 0), (0, -1), (0, 1))


def ramp(name, *indices):
    with Image.open(PALETTES / (name + '.png')) as image:
        assert image.height == 1
        row = image.convert('RGBA')
        colors = [row.getpixel((i - 1, 0)) for i in indices]
    assert all(a == 255 for r, g, b, a in colors)
    return [r << 16 | g << 8 | b for r, g, b, a in colors]


# 从附着面到生长缘。端头、脊和凹沟由结构决定，不向单格撒颜色。
apricot = ramp('蜂蜜', 2, 4, 5, 6, 8)
vermillion = ramp('通用红', 3, 7, 12, 16, 17)
rose = ramp('通用红', 2, 6, 14) + ramp('通用粉', 17) + ramp('皮肤', 5)
orchid = ramp('通用紫', 1, 6, 10, 14, 17)
mauve = ramp('通用紫', 1, 6) + ramp('通用粉', 9, 16, 17)
honey = ramp('蜂蜜', 3, 5, 6, 7) + ramp('皮肤', 7)
chalk = ramp('皮肤', 1, 2, 3, 5, 7)
lagoon = ramp('草绿', 2) + ramp('通用青绿', 1, 4, 10) + ramp('通用浅蓝', 17)
ice = ramp('通用浅蓝', 2, 4, 10, 14, 17)
cornflower = ramp('通用紫', 2, 8) + ramp('通用蓝', 11, 16, 17)
ochre = ramp('蜂蜜', 2, 3) + ramp('通用黄', 4, 11, 17)
amber = ramp('蜂蜜', 1, 3, 4, 5) + ramp('通用红', 16)


def footprint(*lobes):
    """Union of closed integer ellipses in the XZ plane."""
    assert 1 <= len(lobes) <= 6
    mask = set()
    for cx, cz, a, b in lobes:
        assert 1 <= a <= 11 and 1 <= b <= 11
        for x in range(-a, a + 1):
            for z in range(-b, b + 1):
                if (x * b)**2 + (z * a)**2 <= (a * b)**2:
                    mask.add((x + cx, z + cz))
    return mask


class Colony:
    def __init__(self, colors):
        self.colors = colors
        self.cells = {}
        self.routes = self.surfaces = 0
        self.put(0, 0, 0, 0)

    def put(self, x, y, z, tone):
        assert -12 <= x <= 11 and -12 <= z <= 11 and 0 <= y < 24, (x, y, z)
        self.cells[x, y, z] = self.colors[tone]

    def stalk(self, x, z, start, end, tone=1):
        for y in range(start, end + 1):
            self.put(x, y, z, tone)

    def arm(self, *points, tip=True):
        """Face-connected centreline. At a diagonal, step through one shared face at a time."""
        self.routes += 1
        assert self.routes <= 32 and 2 <= len(points) <= 13
        p = list(points[0])
        line = [tuple(p)]
        for target in points[1:]:
            steps = []
            for axis, (a, b) in enumerate(zip(p, target)):
                n = abs(b - a)
                steps.extend(((2*i+1)/n, axis, 1 if a < b else -1) for i in range(n))
            assert len(steps) <= 69
            for _, axis, step in sorted(steps):
                p[axis] += step
                line.append(tuple(p))
        for i, point in enumerate(line):
            tone = 1 if point[1] < 3 else 2
            if tip and i >= len(line)-3:
                tone = 4 if i == len(line)-1 else 3
            if i or point not in self.cells:
                self.put(*point, tone)

    def root(self, height, side):
        self.stalk(0, 0, 1, height)
        if height >= 3:
            self.stalk(side, 0, 1, height-1)
            self.put(0, 1, 1, 0)
        if height >= 5:
            self.stalk(0, -1, 1, height-2)
            self.stalk(-side, 0, 0, 2, 0)
            self.put(side, 1, 1, 1)

    def plate(self, y, *lobes, lip=0):
        self.surfaces += 1
        assert self.surfaces <= 16
        mask = footprint(*lobes)
        for x, z in mask:
            rim = any((x+a, z+b) not in mask for a, b in SIDES)
            raised = rim and lip and z*lip+x > 1
            inside = any((x+2*a, z+2*b) not in mask for a, b in SIDES)
            tone = 4 if rim else 3 if inside else 2
            self.put(x, y, z, 3 if raised else tone)
            if raised:
                self.put(x, y+1, z, 4)

    def shoots(self, y, *buds):
        """Short upright offshoots stay on the branches of the supporting plate."""
        assert len(buds) <= 32
        for x, z, height in buds:
            assert (x, y, z) in self.cells and 1 <= height <= 3
            self.stalk(x, z, y+1, y+height-1, 2)
            self.put(x, y+height, z, 3 if height == 1 else 4)

    def head(self, y, h, *lobes, brain=False):
        self.surfaces += 1
        assert self.surfaces <= 16
        mask = footprint(*lobes)
        # Map ridges around the individual lobes. The larger domes have
        # sinuous grooves, the smaller knobs retain a lighter upper edge.
        for x, z in mask:
            distance = min(((x-a)/rx)**2+((z-b)/rz)**2 for a, b, rx, rz in lobes)
            top = y + int((h-1)*(1-distance)**.55)
            # Each lobe shares a continuous course at y+1, even at its narrowest rim.
            base = y + int(distance >= .5)
            top = max(top, base)
            band = (x + (z//2 if z < 1 else 1-z//2) + (2 if x < -1 and z > -2 else 0)) % 4
            if brain and band == 1:
                top += 1
            for level in range(base, top+1):
                tone = 1 if level == base else 2
                if level == top:
                    tone = (2, 4, 3, 3)[band] if brain else 4 if top >= y+h-2 else 3
                if (x, level, z) not in self.cells:
                    self.put(x, level, z, tone)


def branch(colors, height, *arms):
    c = Colony(colors)
    c.root(height, -1)
    for points in arms:
        c.arm(*points)
    return c


def branches():
    yield '短鹿角', branch(honey, 1,
        [(0,1,0),(-1,2,0),(-2,4,0)], [(0,1,0),(1,1,0),(1,3,-1)], [(0,1,0),(0,2,1)])
    yield '侧芽指枝', branch(rose, 2,
        [(0,2,0),(0,5,0)], [(0,1,0),(2,1,0),(2,3,0)], [(0,2,0),(-1,3,1)])
    yield '偏冠鹿角', branch(vermillion, 3,
        [(0,3,0),(-2,4,0),(-3,7,1)], [(-2,4,0),(-4,5,0)],
        [(0,2,0),(2,3,0),(4,5,-1),(4,8,-1)], [(2,3,0),(2,6,1)],
        [(0,3,0),(0,5,-2),(-1,6,-2)], [(0,1,0),(0,2,2),(1,4,3)])
    yield '金色掌枝', branch(apricot, 3,
        [(0,3,0),(0,5,1),(0,9,1)], [(0,4,1),(-2,6,1),(-3,7,1)],
        [(0,2,0),(2,2,-1),(3,5,-1)], [(2,2,-1),(4,3,-2)],
        [(0,2,0),(-2,3,-2),(-2,5,-2)], [(0,2,0),(1,3,2),(2,6,3)])
    yield '分叉烛枝', branch(chalk, 4,
        [(0,4,0),(1,7,0),(1,13,0)], [(1,7,0),(3,9,0),(3,11,0)],
        [(0,3,0),(-3,4,1),(-5,7,1),(-5,11,2)], [(-5,7,1),(-7,9,1)],
        [(-3,4,1),(-3,7,0)], [(0,2,0),(3,3,-1),(5,6,-1),(6,9,-2)],
        [(3,3,-1),(3,6,-3)], [(0,3,0),(-1,5,-3),(-2,9,-4)],
        [(0,2,0),(0,4,3),(1,7,4)], [(0,4,3),(-2,6,4)])
    yield '外伸鹿角', branch(honey, 4,
        [(0,4,0),(-2,6,0),(-5,7,0),(-7,10,0)], [(-5,7,0),(-5,11,-1)],
        [(-2,6,0),(-1,9,1)], [(0,3,0),(2,4,-2),(5,5,-2),(7,8,-3)],
        [(5,5,-2),(4,8,-2)], [(2,4,-2),(2,6,-4),(3,7,-5)],
        [(0,3,0),(-1,4,-3),(-3,8,-4)], [(0,2,0),(2,3,2),(4,6,3),(5,9,3)],
        [(2,3,2),(2,6,4)], [(0,2,0),(-3,4,3),(-4,6,4)])
    yield '高枝鹿角', branch(apricot, 6,
        [(0,6,0),(0,10,-1),(-2,13,-1),(-2,18,-2)], [(-2,13,-1),(-5,15,0)],
        [(0,10,-1),(2,12,-2),(3,15,-2)], [(0,5,0),(-3,6,1),(-5,10,2),(-6,14,3)],
        [(-5,10,2),(-8,11,1),(-8,13,1)], [(-3,6,1),(-2,9,3)],
        [(0,3,0),(3,5,0),(6,8,1),(7,13,2)], [(6,8,1),(9,10,1)],
        [(3,5,0),(3,8,-2),(5,10,-3)], [(0,4,0),(0,5,3),(2,9,5),(2,12,6)],
        [(2,9,5),(-1,11,5)], [(0,3,0),(-3,5,-3),(-4,9,-5),(-6,11,-5)],
        [(-4,9,-5),(-2,10,-6)], [(0,2,0),(3,3,-3),(4,5,-5)])
    yield '花冠鹿角', branch(rose, 5,
        [(0,5,0),(2,7,0),(4,8,1),(6,11,1),(8,15,1)], [(6,11,1),(5,14,2)],
        [(4,8,1),(6,9,-1),(9,11,-1)], [(2,7,0),(1,11,0),(2,14,-1)],
        [(0,4,0),(-4,6,0),(-7,7,-1),(-9,11,-1)], [(-7,7,-1),(-6,11,-2)],
        [(-4,6,0),(-3,8,2),(-4,12,3)], [(-3,8,2),(-1,10,3)],
        [(0,3,0),(-2,5,-3),(-3,9,-5),(-4,10,-6)], [(-2,5,-3),(1,7,-4),(2,10,-5)],
        [(0,3,0),(3,4,3),(4,8,5)], [(3,4,3),(6,6,3)],
        [(0,3,0),(-2,4,4),(-2,8,5),(-4,10,6)], [(-2,8,5),(0,11,6)])

def fans():
    # Front silhouettes stay porous. A second, offset plane folds the
    # edge of each mature fan away from the principal branching plane.
    yield '双叶扇', branch(orchid, 1,
        [(0,1,0),(-2,2,0),(-2,3,0)], [(0,1,0),(1,2,0),(2,2,0),(2,4,0)], [(0,1,0),(0,3,0)])
    yield '斜叶扇', branch(vermillion, 2,
        [(0,2,0),(-2,3,0),(-3,5,0)], [(-2,3,0),(0,4,0)], [(0,1,0),(2,3,0)])
    yield '折扇', branch(mauve, 2,
        [(0,2,0),(-1,4,0),(-3,6,0),(-3,8,0)], [(-1,4,0),(0,7,0)],
        [(0,1,0),(-3,3,0),(-5,6,1)], [(-3,3,0),(-3,6,0)],
        [(0,2,0),(2,3,0),(3,6,-1)], [(2,3,0),(4,4,0)])
    yield '花边扇', branch(vermillion, 3,
        [(0,3,0),(2,4,0),(3,7,0),(4,9,0)], [(2,4,0),(5,5,0),(5,7,0)],
        [(0,3,0),(0,8,0)], [(0,5,0),(3,6,0)],
        [(0,2,0),(-3,3,0),(-4,5,0),(-5,6,1)], [(-3,3,0),(-2,6,0),(-3,8,0)])
    yield '蕾丝海扇', branch(orchid, 3,
        [(0,3,0),(-1,5,0),(-4,8,0),(-5,11,0)], [(-4,8,0),(-2,10,0)],
        [(0,2,0),(-4,3,0),(-6,5,0),(-7,9,1)], [(-6,5,0),(-4,8,0)],
        [(-1,5,0),(0,7,0),(0,12,0)], [(0,7,0),(2,8,0),(4,11,0)],
        [(0,2,0),(3,4,0),(4,8,0),(6,10,-1)], [(3,4,0),(6,6,-1),(7,8,-2)],
        [(4,8,0),(2,8,0)], [(-4,3,0),(-2,6,0)])
    yield '双叠扇', branch(rose, 4,
        [(0,4,0),(-3,5,0),(-5,8,0),(-6,11,0),(-7,12,0)],
        [(-5,8,0),(-7,7,0)], [(-3,5,0),(-2,9,0),(-4,12,0)],
        [(-2,9,0),(0,11,0)], [(0,4,0),(1,6,0),(2,10,0),(2,13,0)],
        [(1,6,0),(4,7,0),(6,10,-1)], [(4,7,0),(4,11,0)],
        [(0,2,0),(2,3,2),(4,5,2),(5,7,2)], [(2,3,2),(1,6,2)],
        [(0,2,0),(-2,3,-2),(-4,6,-2)])
    yield '迎流长扇', branch(vermillion, 5,
        [(0,5,0),(-2,8,0),(-5,11,0),(-6,15,0)], [(-5,11,0),(-3,14,0)],
        [(-2,8,0),(0,11,0),(-1,16,0)], [(0,11,0),(2,14,0)],
        [(0,3,0),(-4,5,0),(-7,8,1),(-9,12,1)], [(-7,8,1),(-5,11,0)],
        [(-4,5,0),(-3,9,0)], [(-7,8,1),(-10,9,2)],
        [(0,4,0),(4,6,0),(6,10,-1),(8,12,-1)], [(4,6,0),(3,10,0),(5,14,0)],
        [(3,10,0),(0,11,0)], [(4,6,0),(7,7,-1),(9,10,-2)],
        [(0,2,0),(3,3,2),(6,5,2)], [(3,3,2),(4,5,2)])
    yield '镂空阔扇', branch(mauve, 5,
        [(0,5,0),(0,8,0),(-2,12,0),(-4,15,0),(-4,18,0)],
        [(-2,12,0),(0,14,0),(1,17,0)], [(0,8,0),(2,10,0),(5,13,0),(6,16,0)],
        [(5,13,0),(2,15,0)], [(0,4,0),(4,6,0),(7,10,0),(10,13,-1)],
        [(7,10,0),(5,13,0)], [(4,6,0),(3,10,0)], [(4,6,0),(8,7,0),(10,10,0)],
        [(0,5,0),(-4,7,0),(-6,12,0),(-8,14,0)], [(-6,12,0),(-4,15,0)],
        [(-4,7,0),(-2,12,0)], [(0,3,0),(-4,4,1),(-7,7,1),(-10,10,2)],
        [(-7,7,1),(-6,12,0)], [(-7,7,1),(-10,6,1)], [(-4,4,1),(-4,7,0)])


def tables():
    c = Colony(lagoon)
    c.root(1, 1)
    c.plate(1, (0,0,2,2), (1,1,1,1), lip=1)
    yield '小浅碟', c
    c = Colony(ochre)
    c.root(3, -1)
    c.plate(1, (-1,0,2,1))
    c.plate(3, (0,0,2,1), (1,1,1,1))
    yield '双片幼盘', c
    c = Colony(ice)
    c.root(4, 1)
    c.plate(4, (0,0,4,3), (2,1,3,2), (-2,-1,2,3), lip=-1)
    c.shoots(4, (-2,-1,1), (-1,-1,2), (1,0,1), (2,1,1))
    yield '偏冠桌珊瑚', c
    c = Colony(amber)
    c.root(5, -1)
    c.plate(2, (2,1,3,2), (2,-1,2,2))
    c.plate(5, (-1,0,4,3), (-2,-1,2,3), lip=1)
    yield '双层耳片', c
    c = Colony(lagoon)
    c.root(5, 1)
    c.arm((0,3,0), (3,4,-2), (5,5,-2), tip=False)
    c.plate(5, (0,0,6,4), (-3,1,4,4), (4,-1,4,3), (2,2,3,3), lip=-1)
    c.shoots(5, (-5,1,1), (-4,1,2), (-2,0,1), (0,0,1), (1,1,2), (2,2,1),
             (2,-1,1), (4,-2,2), (5,-2,1), (-3,3,1))
    yield '宽缘桌珊瑚', c
    c = Colony(vermillion)
    c.root(6, 1)
    c.plate(2, (-3,0,4,3), (-3,2,2,2))
    c.plate(4, (3,-1,4,3), (2,1,3,3), lip=-1)
    c.plate(7, (0,2,4,3), (-2,1,3,3), lip=1)
    yield '层叶珊瑚', c
    c = Colony(ice)
    c.root(7, 1)
    c.arm((0,3,0), (-3,4,1), (-5,6,1), tip=False)
    c.arm((0,3,0), (3,4,-1), (6,6,-2), tip=False)
    c.plate(7, (0,0,9,6), (-5,2,5,5), (6,-2,5,4), (3,3,5,4), (-2,-4,4,4), lip=1)
    c.plate(3, (-4,-2,4,3), (-3,-4,4,2))
    c.shoots(7, (-7,2,1), (-6,2,2), (-5,1,1), (-3,0,2), (-2,0,1),
             (-6,-1,1), (-5,-1,2), (-4,-1,1), (-3,-2,2), (-2,-3,3), (-2,-4,1),
             (-4,4,1), (-3,3,1), (-2,2,2), (0,1,1), (1,0,1),
             (1,3,2), (2,3,1), (3,4,2), (4,4,1), (3,1,1), (5,2,2),
             (1,-3,1), (2,-2,2), (4,-1,1), (5,-1,2), (6,-2,3), (8,-2,1), (7,-3,1))
    yield '双托桌珊瑚', c
    c = Colony(orchid)
    c.root(8, -1)
    c.arm((0,2,0), (-3,3,0), (-5,4,1), tip=False)
    c.arm((0,4,0), (3,4,0), (4,6,1), tip=False)
    c.plate(3, (1,-3,5,4), (4,-2,4,3), lip=-1)
    c.plate(5, (-5,0,5,4), (-4,2,3,4), lip=-1)
    c.plate(7, (5,1,5,4), (4,3,4,3), lip=1)
    c.plate(9, (-1,1,5,4), (-1,-2,4,3), lip=1)
    # The inner leaf winds back in two open, overlapping curls.
    c.plate(10, (-3,1,2,2), (-2,-1,2,1), (0,-2,2,1), lip=-1)
    c.plate(11, (1,-1,1,2), (0,1,2,1), (-1,2,1,1), lip=1)
    yield '蔷薇层盘', c


def mounds():
    c = Colony(orchid)
    c.head(0, 4, (0,0,2,2))
    yield '石榴小丘', c
    c = Colony(apricot)
    c.head(0, 4, (0,0,1,2), (1,0,2,1), (-1,-1,1,1))
    yield '姜黄短簇', c
    c = Colony(cornflower)
    c.head(0, 5, (0,0,4,3), (2,1,2,3), brain=True)
    yield '浅沟脑纹', c
    c = Colony(ochre)
    c.head(0, 4, (0,0,4,3))
    c.head(2, 6, (-2,0,2,2))
    c.head(2, 4, (1,1,2,2))
    c.head(2, 5, (2,-1,1,2))
    yield '蜜色指丘', c
    c = Colony(mauve)
    c.head(0, 6, (0,0,6,4), (-2,2,4,3), (3,0,4,4), brain=True)
    yield '紫脊脑纹', c
    c = Colony(chalk)
    c.head(0, 5, (0,0,4,3), (3,1,3,3), (-3,1,3,2))
    c.head(2, 6, (-4,0,2,2))
    c.head(3, 10, (-1,-1,2,2))
    c.head(2, 7, (2,2,2,2))
    c.head(2, 5, (4,1,2,2))
    yield '高低指柱', c
    c = Colony(ochre)
    c.head(0, 7, (0,0,7,5), (5,-1,4,4), (-5,2,4,4), brain=True)
    yield '折沟大丘', c
    c = Colony(orchid)
    c.head(0, 6, (0,0,6,4), (4,1,4,3), (-4,-1,4,3))
    c.head(3, 6, (-6,-1,3,2))
    c.head(4, 7, (-2,0,3,3))
    c.head(3, 5, (2,-2,3,2))
    c.head(3, 6, (4,1,3,2))
    c.head(2, 4, (7,2,2,2))
    yield '连丘石榴', c

def examine(name, cells):
    assert 0 < len(cells) <= 1024 and (0, 0, 0) in cells, (name, len(cells))
    seen = {(0, 0, 0)}
    stack = list(seen)
    while stack:
        x, y, z = stack.pop()
        for dx, dy, dz in NEIGHBOURS:
            p = (x+dx, y+dy, z+dz)
            if p in cells and p not in seen:
                seen.add(p)
                stack.append(p)
    assert len(seen) == len(cells), (name, sorted(cells.keys()-seen)[:12])
    w, h, d = [max(axis)-min(axis)+1 for axis in zip(*cells)]
    span = max(w, h, d)
    runs = sum((x, y-1, z) not in cells for x, y, z in cells)
    assert runs <= (128 if span <= 11 else 384), (name, runs)
    return w, h, d, len(cells), runs


def serialize():
    models, dimensions = [], {}
    for family, designs in enumerate((branches, fans, tables, mounds)):
        for n, (name, model) in enumerate(designs()):
            counts = examine(name, model.cells)
            assert (3, 7, 12, 17)[n//2] <= max(counts[:3]) <= (6, 11, 16, 24)[n//2], (name, counts)
            dimensions[name] = counts
            models.append(dict(family=family, name=name, cells=[[*p, v] for p, v in sorted(model.cells.items())]))
    assert len(models) == len(dimensions) == 32
    data = json.dumps(dict(cellMm=100, models=models), separators=(',', ':')).encode()
    assert len(data) <= 768*1024
    encoded = base64.b64encode(gzip.compress(data, compresslevel=9, mtime=0)).decode() + '\n'
    ref = dict(file=BUNDLE, bytes=len(data), digest=hashlib.sha256(encoded.encode()).hexdigest())
    return ref, encoded, dimensions


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--emit', action='store_true')
    args = parser.parse_args()
    ref, encoded, dimensions = serialize()
    if args.emit:
        print(json.dumps(dict(ref=ref, text=encoded), ensure_ascii=False))
    else:
        src = json.loads((HOME/'海洋.terrain.json').read_text(encoding='utf-8'))['relief']['marine']
        assert ref == src['colonies'] and (HOME/BUNDLE).read_bytes() == encoded.encode()
        print('名称 · 宽 高 深 · 体素数 · 竖段数')
        for name, sizes in dimensions.items():
            print(name, *sizes)
