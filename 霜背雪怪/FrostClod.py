"""Cut one connected body from the habitat's exposed, compacted columns."""
import math
import numpy as np

# Same slot order as the habitat's relief surfaces. Native columns in
# the two samples use the authored snow finish throughout the cut depth.
MATERIALS = {1:(138,166,189),2:(222,235,242),7:(199,207,214),
             8:(92,99,115),9:(130,122,122),10:(143,140,138)}
SOURCE_Z = 26  # centre column in front of the planted feet


def excavation(height, ink, x0, z0, seed, spec):
    # One ragged shear line per column. Uncut columns are never included,
    # and no cap or cavity is filled just to round out the moving shape.
    rng = np.random.default_rng(seed)
    phase,roll = rng.uniform(0,math.tau,2)
    cuts, cells = [], {}
    for x in range(-8,8):
        for z in range(-8,9):
            u = x+.5
            a = math.atan2(z,u)
            r = math.hypot(u,z)
            edge = 7.95+.58*math.sin(3*a+phase)+.73*math.cos(5*a+roll)+.29*math.sin(9*a)
            # The outside follows the split planes left by the knuckles.
            if r>edge or u+z*.65>8 or -u+z*.72>8.6 or u-.56*z>8.2:
                continue
            h = int(height[z0+z,x0+x])
            material = int(ink[z0+z,x0+x])
            toe = min(16,round(17.6-10.2*(r/edge)**2+.23*u-.13*z
                               +1.26*math.sin(.63*u+.45*z+roll)+.73*math.sin(.84*z+phase)))
            if h<=-toe:
                continue
            cuts.append([x,z+SOURCE_Z,h,-toe,material])
            for y in range(-toe,h):
                cells[x,y,z] = material
    if not cells:
        raise ValueError('取料点为空')
    size = np.ptp(np.asarray(list(cells)),axis=0)+1
    if (size.min()<spec['minCells'] or size.max()>spec['maxCells']
            or size.max()/size.min()>spec['maxAspect']):
        raise ValueError(f'取料不完整 {size}')
    seen = set()
    stack = [next(iter(cells))]
    while stack:
        p = stack.pop()
        if p in seen or p not in cells:
            continue
        seen.add(p)
        x,y,z = p
        stack.extend(((x-1,y,z),(x+1,y,z),(x,y+1,z),(x,y-1,z),(x,y,z-1),(x,y,z+1)))
    if len(cells)!=len(seen):
        raise ValueError('取料分散，取消拔取')
    return cuts,cells


def clod(height, ink, x0, z0, seed, spec):
    cuts,cells = excavation(height,ink,x0,z0+SOURCE_Z,seed,spec)
    # Use all cells, including the deep faces that only show on impact.
    # Local origin is eight cells below the middle of the source column.
    voxels,flakes = [],[]
    for (x,y,z),m in cells.items():
        shade = .92+.05*math.cos(.61*x-.34*z+.22*y)+.035*math.sin(.76*z+.43*y)
        tint = np.asarray(MATERIALS[m],float)*shade
        if m in (1,2,7):
            # Compact snow darkens below the wind-scoured cap.
            t = min(1,max(0,(-y-1+.25*x-.17*z)/12))
            tint *= [1-.32*t,1-.20*t,1-.09*t]
        # Peel off the loose windward shoulders along two crossing joints
        # (the habitat's crag profile). These cells also came out of the
        # socket and are released as clods, never duplicated on the core.
        u,v = x+.5,z
        ridge = .65*math.sin(.67*u+.32*v+seed)+.47*math.cos(.29*u-.57*v)
        shoulder = max(abs(u+.11*v),abs(v-.12*u),abs(.7*u+.73*v),abs(.73*u-.61*v))
        ledge = max(.71*u-.36*v-1,.33*u+.74*v-1.8,-.67*u-.37*v-1.5)
        loss = int(max(0,min(7,round(.59*ledge+.8*max(0,shoulder-4.2)+ridge))))
        target = flakes if y>=-loss else voxels
        target.append([x+.5,y+8.5,z,*np.rint(tint).astype(int).tolist()])
    # Farthest occupied seeds prevent empty fragments even on the broken rim.
    points = np.asarray(voxels)[:,:3]
    size = np.ptp(points,axis=0)+1
    assert size.min()>=spec['minCells'] and size.max()/size.min()<=spec['maxAspect']
    core = set(map(tuple,points))
    stack = [next(iter(core))]
    while stack:
        p = stack.pop()
        if p not in core:
            continue
        core.remove(p)
        for axis in range(3):
            for sign in (-1,1):
                adjacent = list(p)
                adjacent[axis] += sign
                stack.append(tuple(adjacent))
    assert not core
    rng = np.random.default_rng(seed)
    sites = [int(rng.integers(len(points)))]
    dist = np.full(len(points),np.inf)
    for _ in range(43):
        dist = np.minimum(dist,np.square(points-points[sites[-1]]).sum(1))
        sites.append(int(np.argmax(dist*rng.uniform(.67,1.33,len(points)))))
    group = np.argmin(np.square(points[:,None]-points[sites]).sum(2),axis=1)
    shards = [[] for _ in sites]
    for voxel,i in zip(voxels,group):
        shards[i].append(voxel)
    assert all(shards) and sum(map(len,shards))+len(flakes)==sum(h-low for _,_,h,low,_ in cuts)
    print('Cut',seed,len(cuts),'columns,',len(voxels),'held,',len(flakes),'loose, extent',size)
    return dict(cuts=cuts,shards=shards,flakes=flakes,pitch=spec['cellMm']*.001,bottom=.8)
