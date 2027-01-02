"""从已回读的放置造型排版。用整格四边形保留近看边缘，图中各件独立取景。"""
from base64 import b64decode


def scene(view, content=None):
    parts = [(view,(0,0,0))]
    if content:
        load = view['loads']['bale']
        parts.append((content,load['offset']))
    cells = {}
    for obj,origin in parts:
        for layer in obj['layers']:
            swatches = [v[:6] for v in layer['colors']]
            paints = {(int(rule[0]),rule[2:8]):rule[9:] for rule in layer['paint'].split()}
            dx = load['travel'] if content and layer['name']==view['motion']['slide'] else 0
            data = b64decode(layer['cells'])
            for x,y,z,index in zip(*[data[i::4] for i in range(4)]):
                point = (x+origin[0]+dx,y+origin[1],z+origin[2])
                assert point not in cells
                cells[point] = (swatches[index],paints)
    assert len(cells)<=4096
    return cells


def project(cells,cx,cy,width,height,turn=1):
    """等轴格面按前后排序。投影坐标全为整数，相邻面共享相同顶点。"""
    def xy(x,y,z):
        return (12*x+turn*6*z,turn*3*x-12*y-6*z)
    def key(p):
        x,y,z = p
        return x*turn+y-z
    def shade(color,amount):
        return '#'+bytes(min(255,round(c*amount)) for c in bytes.fromhex(color)).hex()
    def move(p,i,v):
        a=list(p)
        a[i]+=v
        return tuple(a)
    faces=[]
    shadow=[]
    ends=[]
    for p in sorted(cells,key=key):
        src,inks=cells[p]
        # 朝地面及背光侧的外露格面投到同一平面，阴影内部没有镂空断边。
        x,y,z = p
        for axis in (0,1,2):
            if move(p,axis,1 if axis!=1 else -1) in cells:
                continue
            a,b,c = (x+(axis==0),y,z+(axis==2))
            u,v = xy(a+.5*b,0,c+.25*b)
            ux,uy = xy(1,0,0) if axis!=0 else xy(.5,0,.25)
            vx,vy = xy(0,0,1) if axis!=2 else xy(.5,0,.25)
            if ux*vy-uy*vx>0:
                ux,uy,vx,vy = vx,vy,ux,uy
            shadow.append(f'M{u:g},{v:g}l{ux:g},{uy:g} {vx:g},{vy:g} {-ux:g},{-uy:g}Z')
        for i,sign,light in ((0,turn,.67 if turn>0 else .89),(1,1,1.08),(2,-1,.94)):
            q=move(p,i,sign)
            if q in cells:
                continue
            j,k=(i+1)%3,(i+2)%3
            ao=sum(move(q,t,s) in cells for t in (j,k) for s in (-1,1))
            ink=inks.get((i*2+int(sign>0),src),src)
            tone=shade(ink,light*(1-.068*ao)*(.94 if p[1]==0 else 1))
            a=q if sign>0 else p
            u,v=xy(*a)
            du,dv=xy(*move([0,0,0],j,1))
            eu,ev=xy(*move([0,0,0],k,1))
            ends.extend(((u,v),(u+du,v+dv),(u+eu,v+ev),(u+du+eu,v+dv+ev)))
            faces.append(f'<path fill="{tone}" d="M{u},{v}l{du},{dv} {eu},{ev} {-du},{-dv}Z"/>')
    xx,yy=zip(*ends)
    scale=min(width/(max(xx)-min(xx)),height/(max(yy)-min(yy)))
    tx=cx-scale*(min(xx)+max(xx))/2
    ty=cy-scale*(min(yy)+max(yy))/2
    return (f'<g transform="translate({tx:.2f} {ty:.2f}) scale({scale:.5f})">'
            f'<path fill="#6d542e" opacity=".17" d="{"".join(shadow)}"/>'
            +''.join(faces)+'</g>')


def plate(views):
    panels = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1540 830" width="1540" height="830">
<title>世界未定　切石机、捆扎台与可摆放的七款成品</title>
<rect width="1540" height="830" fill="#f1ebda"/>
<rect width="1540" height="92" fill="#233e36"/>
<g font-family="Microsoft YaHei, PingFang SC, sans-serif" text-anchor="middle" fill="#284336">
<text x="48" y="59" text-anchor="start" font-size="35" fill="#fbf2da" font-weight="bold">切石与捆扎</text>
<text x="1490" y="54" text-anchor="end" font-size="22" fill="#f0d395" letter-spacing="2">世界未定　/　待接入造型</text>
<path d="M48 535H1492" stroke="#b3a789"/>
<g shape-rendering="crispEdges">''']
    labels=[]
    for key,caption,x,w,turn in (
            ('spruce_cutter','切石机',257,406,1),
            ('spruce_binder','捆扎台（暂名）',765,520,-1),
            ('trio','三捆叠放',1275,368,1)):
        src=scene(views[key if key=='trio' else key+'_placed'],views['bale_placed'] if key=='spruce_binder' else None)
        panels.append(project(src,x,295,w,325,turn))
        labels.append(f'<text x="{x}" y="501" font-size="25" font-weight="bold">{caption}</text>')
    for i,key in enumerate(('bale','roll','rick','carrots','wheat','spruce_boards','birch_boards')):
        x=131+213*i
        view=views[key+'_placed']
        panels.append(project(scene(view),x,665,171,163,-1 if key=='carrots' else 1))
        labels.append(f'<text x="{x}" y="788" font-size="22">{view["name"].split(" · ")[0]}</text>')
    text='\n'.join(panels+['</g>']+labels+['</g></svg>',''])
    assert len(text.encode())<=1024**2
    return text
