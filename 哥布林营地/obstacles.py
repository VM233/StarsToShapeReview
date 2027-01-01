"""Two alternate render layers for blocked routes. Do not change the placement VOX."""
from base64 import b64encode
import json
import numpy as np
from sources import OUT, read_scene
from build import faces


def broken_layers():
    data = json.loads((OUT/'camp-data.js').read_text('utf8').split('=',1)[1].strip('; \r\n'))
    out = {}
    for idx,key in [(1,'ladder'),(2,'waist')]:
        d = data[idx]
        layers,_,mm,_ = read_scene(OUT/'模型'/(d['name']+'.vox'),100000)
        assert mm == 100 and set(d['layers'].values()) == {g['name'] for g in layers}
        parts = [g for g in d['parts'] if g['key'] in d['layers']]
        layer, = [g for g in layers if g['name']==d['layers'][key]]
        points,rgba = layer['_source']
        low = np.min([g['lo'] for g in parts],axis=0)
        xyz = points[:,[0,2,1]].astype('i4') + low
        x,y,z = (xyz + (13,-12,0)).T
        if key == 'ladder':
            # The platform is independent. Keep the broken stump.
            foot = -10 + np.rint(z/9)
            cut = (abs(x-foot)<=3) & (y<=-7) & (z>=4+((x+13)%3)) & (z<19)
            assert 250 < cut.sum() < 500
        else:
            # Only the waist tie. No skin or support post belongs to this selection.
            cut = (8<=x)&(x<=15)&(-1<=y)&(y<=2)&(12<=z)&(z<=14)
            assert 7 <= cut.sum() <= 21
        visible = faces(xyz[~cut],rgba[~cut])
        out[idx] = dict(key=key,data=b64encode(visible).decode(),removed=int(cut.sum()))
    return out
