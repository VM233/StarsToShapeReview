"""Reuse the workbench Lumi walk and the existing third campsite's tree trunk."""
from base64 import b64decode, b64encode
import gzip
import json
import numpy as np
from sources import OUT
from player_model import Players


def export_player(cache):
    approved=[]
    def take(model=None,**_):
        if model and model['defaultLook']:
            approved.append(model)
    Players(cache).build(take)
    row,=approved
    assert row['mm']==50 and row['species']=='lumi'
    mesh=row['mesh']
    assert mesh['segments'][-2:]==['RightFoot','LeftFoot']
    def grid(metres):
        return b64encode(np.ascontiguousarray(metres*20,dtype='<f4')).decode()
    mesh['points']=grid(np.frombuffer(b64decode(mesh['points']),'<f4'))
    clips={}
    for a in mesh.pop('actions'):
        if a['key'] not in ('Stand','Walk'):continue
        assert a['fps']==24
        pose=np.frombuffer(b64decode(a['data']),'<f4').reshape(a['frames'],mesh['count'],16).copy()
        pose[:,:,12:15]*=20
        clips[a['key']]=dict(data=b64encode(pose).decode(),frames=len(pose),fps=a['fps'])
    assert set(clips)=={'Walk','Stand'}
    bank=json.dumps(dict(mesh=mesh,clips=clips),separators=(',',':')).encode()
    compact=b64encode(gzip.compress(bank,mtime=0)).decode()
    d=json.loads((OUT/'camp-data.js').read_text('utf8').split('=',1)[1].strip('; \r\n'))[2]
    trunk,=[g for g in d['parts'] if g['key']=='tree']
    cells=np.frombuffer(gzip.decompress(b64decode(d['faces'])),'u1').reshape(-1,12)
    body=cells[trunk['first']:trunk['first']+trunk['n']].copy()
    # Use the contact centre of the woody trunk exactly once for each preview placement.
    stem=body[body[:,2]==26,:2].astype('i4')-128
    centre=(stem.min(0)+stem.max(0))//2
    assert np.all(centre==[19,30])
    body[:,:2]=body[:,:2]-centre
    tree=b64encode(body).decode()
    (OUT/'visitor-data.js').write_text(f"window.LUMI_WALK='{compact}';\nwindow.CAMP_TRUNK='{tree}';\n",'utf8')
