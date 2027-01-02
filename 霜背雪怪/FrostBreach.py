"""Bake the game's ground opening into the frost preview's animation data."""
import base64
from pathlib import Path
import re

import numpy as np
from playwright.sync_api import sync_playwright


# One offline transform-feedback pass. No game shader source, paths or
# dependency on the terrain viewer are needed when a reviewer opens the HTML.
SAMPLE = """({shader,frames})=>{
    const gl=document.createElement('canvas').getContext('webgl2');
    const program=gl.createProgram();
    const header='#version 300 es\\nprecision highp float;\\nprecision highp int;\\n';
    for(const [type,src] of [[gl.VERTEX_SHADER,shader],[gl.FRAGMENT_SHADER,'out vec4 col;void main(){col=vec4(0.);}']]){
        const s=gl.createShader(type);
        gl.shaderSource(s,header+src);
        gl.compileShader(s);
        if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
        gl.attachShader(program,s);
    }
    gl.transformFeedbackVaryings(program,['point','east','up','front'],gl.INTERLEAVED_ATTRIBS);
    gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
    const count=frames*80+57, buffer=gl.createBuffer(),values=new Float32Array(count*12);
    gl.useProgram(program);
    gl.uniform1f(gl.getUniformLocation(program,'intervals'),frames);
    gl.bindBuffer(gl.TRANSFORM_FEEDBACK_BUFFER,buffer);
    gl.bufferData(gl.TRANSFORM_FEEDBACK_BUFFER,values.byteLength,gl.STREAM_READ);
    gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER,0,buffer);
    gl.enable(gl.RASTERIZER_DISCARD);
    gl.beginTransformFeedback(gl.POINTS);
    gl.drawArrays(gl.POINTS,0,count);
    gl.endTransformFeedback();
    gl.getBufferSubData(gl.TRANSFORM_FEEDBACK_BUFFER,0,values);
    if(gl.getError())throw Error('Ground sample failed');
    return Array.from(values);
}"""

PROBE = """
uniform float intervals;
out vec3 point, east, up, front;
void main(){
    gl_Position=vec4(0.,0.,0.,1.);
    int frame=gl_VertexID/80;
    int index=gl_VertexID%80;
    float t=mix(.55,5.24,float(frame)/intervals);
    vec2 kind;
    east=up=front=vec3(0.);
    if(frame==int(intervals)){
        point=breachKnots[index];
    }else if(index<32){
        vec3 bottom;
        breachVertex(index*30,t,bottom,up,kind);
        point=vec3(breachEdges(float(index-16),t),bottom.y);
    }else{
        // Opposite corners give the centre. The three positive face
        // normals are the original block's rotation matrix.
        int first=BREACH_WALL_VERTICES+36*(index-32);
        vec3 a,b,corner,n;
        breachVertex(first,t,a,east,kind);
        breachVertex(first+8,t,b,n,kind);
        breachVertex(first+12,t,corner,up,kind);
        breachVertex(first+24,t,corner,front,kind);
        point=(a+b)*.5;
    }
}
"""


def sample(frames):
    root = Path(__file__).resolve().parents[3]
    shaders = root/'Assets/GameResources/Resources/PresentationShaders'
    assert '#include "Breach.hlsl"' in (shaders/'RiftEntrance.shader').read_text('utf-8-sig')
    stages = (root/'Tools/TerrainPreview/web/rift-stages.js').read_text('utf-8-sig')
    types = re.search(r'const types = `([^`]+)`',stages).group(1)
    shader = types+(shaders/'Breach.hlsl').read_text('utf-8-sig')+PROBE
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome',headless=True)
        raw = browser.new_page().evaluate(SAMPLE,dict(shader=shader,frames=frames))
        browser.close()
    data = np.asarray(raw).reshape(-1,12)
    steps = data[:-57].reshape(frames,80,12)
    # Keep the timing of the game's opening, but follow its right-hand
    # hairline trail. The snow only splits one cell wide, two at the blow.
    knots = np.rint(data[-57:,:3]*1000).astype(int)
    trail = knots[12:24]
    x = np.arange(-16,16)+.5
    line = np.floor(.006*np.interp((x+12)*1000/24,trail[:,1],trail[:,0]))
    opening = np.rint((steps[:,:32,1]-steps[:,:32,0])*10)
    spread = (abs(x)<12)&(opening>0)
    width = spread.astype(int)+((opening>=7)&(abs(x)<3))
    cuts = np.empty((frames,32,3),dtype='i1')
    cuts[:,:,0],cuts[:,:,1] = line+1-width,line+1
    cuts[:,:,2] = -np.minimum(1+width,np.rint(abs(steps[:,:32,2])*10))
    span = width.sum(axis=1)
    assert span[0]==span[-1]==0 and width.max()==2 and span.max()<=30
    assert abs(np.diff(line[4:28])).max()<=1
    clods = steps[:,32:]
    assert np.allclose(clods[:,:,0],(np.arange(48)//2-11.5)*.1)
    rot = clods[:,:,3:].reshape(frames,48,3,3)
    assert np.allclose(np.linalg.det(rot),1,atol=1.e-5)
    angles = [np.arctan2(rot[:,:,1,2],rot[:,:,2,2]), np.arcsin(-rot[:,:,0,2]),
              np.arctan2(rot[:,:,0,1],rot[:,:,0,0])]
    # Move the same tumbling 10 cm blocks to the edges of the thin cut.
    # Only reduce their travel, never the block dimensions.
    side = np.tile([1,-1],24)
    edges = cuts[:,4:28,1::-1].reshape(frames,48)
    travel = clods[:,:,2]-clods[:1,:,2]
    z = edges*.1+side*.057+travel*.45
    y = -.064+(clods[:,:,1]+.064)*.52
    y[np.repeat(~spread[:,4:28],2,axis=1)] = -.064
    banks = np.dstack([y,z,*angles])
    def pack(a):
        return base64.b64encode(a.tobytes()).decode()
    print('Breach.hlsl',frames,'samples, open cells',span.min(),span.max(),'max width',width.max(),'bank height',y.max())
    return dict(cuts=pack(cuts),banks=pack(np.rint(banks*1000).astype('<i2')),
                paths=[knots[a:b].tolist() for a,b in ((0,12),(12,30),(30,57))])
