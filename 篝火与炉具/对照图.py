"""用实际的可见格面生成等比例矢量对照图。各面保留源色，投影和明暗单独计算。"""
from base64 import b64decode
from pathlib import Path
import sys

import numpy as np

here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Tools/ItemPreview'))
from structures import read_scene


def project(yaw, pitch):
    yaw, pitch = np.radians([yaw,pitch])
    s,c = np.sin(yaw),np.cos(yaw)
    v,u = np.sin(pitch),np.cos(pitch)
    return np.array([[c,s*v,-s*u],[0,-u,-v],[s,-c*v,c*u]])


def cross(u,v):
    return u[0]*v[1]-u[1]*v[0]


def inside(polygon, other):
    # Intersect two convex projections. Depth at their common interior point
    # orders them without hiding an angled end behind a more distant face.
    poly=list(polygon)
    winding=np.sign(cross(other[1]-other[0],other[2]-other[1]))
    for i,a in enumerate(other):
        b=other[i-1]
        out=[]
        prev=poly[-1]
        before=winding*cross(a-b,prev-b)
        for p in poly:
            after=winding*cross(a-b,p-b)
            if (after>0)!=(before>0):
                out.append(prev+(p-prev)*(before/(before-after)))
            if after>0:out.append(p)
            before,prev=after,p
        if len(out)<3:return None
        poly=out
    area=sum(cross(p-poly[0],poly[j-1]-poly[0]) for j,p in enumerate(poly))
    if abs(area)>1e-7:return np.mean(poly,0)


def paint_order(quads):
    xy=quads[:,:,:2]
    lo,hi=xy.min(1),xy.max(1)
    mid=quads.mean(1)
    normals=np.cross(quads[:,1]-quads[:,0],quads[:,2]-quads[:,0])
    grad=-normals[:,:2]/normals[:,2,None]
    needs=[set() for f in quads]
    for i in range(len(quads)):
        nearby=np.all((hi>lo[i]+1e-6)&(hi[i]>lo+1e-6),axis=1)
        for j in np.flatnonzero(nearby[:i]):
            p=inside(xy[i],xy[j])
            if p is None:continue
            zi=mid[i,2]+(p-mid[i,:2])@grad[i]
            zj=mid[j,2]+(p-mid[j,:2])@grad[j]
            if zi<zj:needs[i].add(int(j))
            else:needs[j].add(i)
    done=set()
    def draw(i):
        if i in done:return
        done.add(i)
        for j in sorted(needs[i]):yield from draw(j)
        yield i
    for i in np.argsort(-mid[:,2]):yield from draw(int(i))


def shape(v):
    return 'M'+' '.join(f'{x:.2f},{y:.2f}' for x,y in v)+'Z'


def picture(file,x,y,map_grid=False):
    layers, count,mm,_=read_scene(here/file,4096)
    assert mm in (50,100)
    zoom=(34 if map_grid else 38.5)*mm/100
    view=project(36,36) if map_grid else project(-31 if mm==100 else -36, 27 if mm==100 else 24)
    surfaces,solids,feet=[],[],[]
    for layer in layers:
        matrix=layer.get('_rest',np.eye(4)).astype(float)
        axes,offset=matrix[:3,:3],matrix[3,:3]
        solids.extend((layer['_source'][0]+.5)@axes+offset)
        data=np.frombuffer(b64decode(layer['data']),'u1').reshape(-1,10)
        flat=np.frombuffer(b64decode(layer['samples']),'u1')
        inks=np.asarray(layer['swatches'])[flat] if 'swatches' in layer else flat.reshape(-1,4)
        for f,ink in zip(data,inks):
            pt=f[:6].view('<u2').astype(float)
            side=int(f[6])
            ax,pos=divmod(side,2)
            normal=axes[ax]*(2*pos-1)
            pt[ax]+=pos
            a,b=np.eye(3)[(ax+1)%3],np.eye(3)[(ax+2)%3]
            q=np.array((pt,pt+a,pt+a+b,pt+b))@axes+offset
            if q[:,1].min()<.001:feet.append(q)
            if (normal@view)[2]<-1e-6:
                surfaces.append((q,normal,ink[:3].astype(float)))
    shapes=np.array([q@view for q,_,_ in surfaces])
    center=(shapes[:,:,:2].min((0,1))+shapes[:,:,:2].max((0,1)))*.5
    move=np.array([x,y])-center*zoom
    out=[]
    if map_grid:
        for i in range(13):
            for line in ([[i,0,0],[i,0,12]],[[0,0,i],[12,0,i]]):
                q=(np.array(line)@view)[:,:2]*zoom+move
                ink='#edb677' if i==6 else '#849395'
                out.append(f'<path d="{shape(q)[:-1]}" fill="none" stroke="{ink}" stroke-opacity=".69"/>')
    solids=np.array(solids)
    ground=(solids.mean(0)*[1,0,1]@view)[:2]*zoom+move
    out.append(f'<ellipse cx="{x}" cy="{ground[1]:.1f}" rx="{5.9*zoom:.1f}" ry="{2.7*zoom:.1f}" fill="url(#shade)"/>')
    # Draw a union, never accumulate transparent faces within a shadow.
    def shadow(q):
        if cross(q[1]-q[0],q[2]-q[1])<0:q=q[::-1]
        return shape(q)
    shade=''.join(shadow(((q+q[:,1:2]*[.43,-1,.18])@view)[:,:2]*zoom+move) for q in feet)
    out.append(f'<path d="{shade}" fill="#080d11" opacity=".60"/>')
    for i in paint_order(shapes):
        q,n,rgb=surfaces[i]
        v=n@view
        delta=solids-q.mean(0)
        impact=np.maximum(0.,delta@n)/np.maximum(1.,np.linalg.norm(delta,axis=1))**3.7
        ambient=max(.68,1.-.13*impact.sum())
        light=(.90+.26*(v@[-.54,-.71,-.45])+.12*n[1])*ambient
        color='#'+bytes(np.clip(np.rint(rgb*light+[6,6,8]),0,255).astype('u1')).hex()
        path=shape(shapes[i,:,:2]*zoom+move)
        out.append(f'<path fill="{color}" stroke="{color}" stroke-width=".55" stroke-linejoin="round" d="{path}"/>')
    return '\n'.join(out)


def plan():
    import 地形
    columns=np.zeros((12,12),int)
    for x,y,z in 地形.read_cells((here/地形.FILE).read_bytes()):
        columns[5-z,x+6]+=1
    sheet=['''<svg xmlns="http://www.w3.org/2000/svg" width="1176" height="600" viewBox="0 0 1176 600">
<title>安山岩围石的地图占格与侧上方视图</title>
<defs>
<radialGradient id="sky" cy="30%" r="74%"><stop stop-color="#354045"/><stop offset="1" stop-color="#192226"/></radialGradient>
<radialGradient id="shade"><stop stop-color="#080b10" stop-opacity=".7"/><stop offset="1" stop-color="#080b10" stop-opacity="0"/></radialGradient>
</defs>
<rect width="1176" height="600" rx="24" fill="url(#sky)"/>
<path stroke="#d8c9aa" stroke-opacity=".2" d="M525 40V560"/>
<g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" text-anchor="middle" fill="#f6e6cc">
<g font-size="23" letter-spacing="3">
<text x="263" y="55">围石俯视</text>
<text x="850" y="55">云杉篝火</text>
</g>
<g font-size="16" fill="#d8d4c9">
<text x="263" y="86">每格 10 厘米，数字表示石层数</text>
<text x="850" y="86">木柴交叉斜搭，石圈与地形共用格线</text>
<text x="263" y="554">正面  −Z</text>
<text x="850" y="554">底心落在格线交点，四个朝向均对齐</text>
</g>''']
    for (j,i),h in np.ndenumerate(columns):
        fill=['#222d31','#7a7770','#b3a999','#e4d5bd'][h]
        x,y=59+34*i,111+34*j
        sheet.append(f'<rect x="{x}" y="{y}" width="33" height="33" fill="{fill}"/>')
        if h:
            ink='#ffffff' if h==1 else '#22211e'
            sheet.append(f'<text x="{x+16}" y="{y+22}" font-size="15" fill="{ink}">{h}</text>')
    sheet.append('<path stroke="#e8ad74" stroke-width="2" d="M250 315H276 M263 302V328"/>')
    sheet.append(picture('云杉篝火 · 放置.vox',850,297,map_grid=True))
    sheet.append('</g></svg>')
    (here/'围石格位.svg').write_text('\n'.join(sheet),'utf-8')


def main():
    plan()
    parts=['''<svg xmlns="http://www.w3.org/2000/svg" width="1176" height="710" viewBox="0 0 1176 710">
<title>篝火 · 云杉与白桦的放置和携带造型</title>
<defs>
<radialGradient id="sky" cy="30%" r="74%"><stop stop-color="#354045"/><stop offset="1" stop-color="#192226"/></radialGradient>
<radialGradient id="shade"><stop stop-color="#080b10" stop-opacity=".7"/><stop offset="1" stop-color="#080b10" stop-opacity="0"/></radialGradient>
</defs>
<rect width="1176" height="710" rx="24" fill="url(#sky)"/>
<g fill="none" stroke="#d8c9aa" stroke-opacity=".2">
<path d="M588 42V670M36 475H523M653 475H1140"/>
</g>
<g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" text-anchor="middle" fill="#f6e6cc">
<text x="294" y="60" font-size="26" letter-spacing="5">云杉篝火</text>
<text x="882" y="60" font-size="26" letter-spacing="5">白桦篝火</text>
<text x="588" y="479" stroke="#283439" stroke-width="11" paint-order="stroke" font-size="16" letter-spacing="2">随身柴捆</text>
</g>''']
    for name,x in [('云杉',294),('白桦',882)]:
        parts.append(picture(name+'篝火 · 放置.vox',x,269))
        parts.append(picture(name+'篝火 · 物品.vox',x,591))
    parts.append('</svg>')
    (here/'篝火对照.svg').write_text('\n'.join(parts),'utf-8')


if __name__=='__main__':main()
