"""Run with python -B build_actions.py. Original GLBs, .blend sources and recordings are read-only."""
import sys
import subprocess
import numpy as np
import gzip
import json

from rig import CLAN, CAMP, HERE, FPS, Rig, b64encode
import climb
import duty
import foley
import motion
import shelter

LOOP = {'Lookout','Curl'}
NAMES = ('Briar','Yewbow','Thorncap','Rootseer','Ashpike','Oakguard')


def author(r):
    takes = motion.common(r)
    job, make = duty.job(r)
    takes[job] = make(r)
    if r.name=='Briar':
        takes.update(shelter.clips(r))
    if r.name=='Yewbow':
        takes.update(climb.clips(r))
    assert not (takes.keys() & r.original.keys())
    return takes


def to_json(value):
    return json.dumps(value,separators=(',',':'),ensure_ascii=False,allow_nan=False)


def run():
    sys.path.insert(0,str(CAMP))
    from obstacles import broken_layers
    blocked = broken_layers()
    sheet = foley.Sheet()
    config = dict(base=climb.BASE.tolist(),top=climb.TOP.tolist(),mat=shelter.MAT,side=shelter.SIDE,
                  worker=[duty.WORK_AT.tolist(),duty.WORK_YAW],grip=duty.GRIP,pullEnd=duty.PULL_END,
                  pull=duty.cord(np.arange(duty.WORK_END)).round(5).tolist(),fps=FPS)
    requested=json.loads(subprocess.check_output(
        ['node',str(HERE/'review.cjs'),'--clips'],input=to_json(config).encode('utf8')))
    assert set(requested)==set(NAMES)
    manifest = CLAN/'staged.json'
    index = json.loads(manifest.read_text('utf8'))
    item, = index['items']
    offline = {}
    total = 0
    for name in NAMES:
        r = Rig(name)
        takes = author(r)
        glb = HERE/(name+'_Camp.glb')
        path = HERE/(name+'.poses.json')
        ref = path.relative_to(CLAN).as_posix()
        model = glb.relative_to(CLAN).as_posix()
        verified = r.write_glb(takes,LOOP,glb)
        pack = r.pose_pack({**r.original,**verified},[r.path,glb])
        path.write_text(to_json(pack),'utf8')
        sheet.for_actor(r,pack,ref)
        for group in (item['sources'],item['evidence']['motion']):
            if model not in group:
                group.append(model)
        item['labels'][ref] = r.info['zh']+' · 营地与战斗动作'
        total += len(takes)
        print(name, len(takes), 'new /', len(pack['clips']), 'total',flush=True)
        # The independent role library retains all states. A site needs only its assigned moves.
        required=set(requested[name])
        assert required<=pack['clips'].keys(),(name,required-pack['clips'].keys())
        pack['clips']={k:clip for k,clip in pack['clips'].items() if k in required}
        sheet.attach(ref,pack)
        offline[name] = b64encode(gzip.compress(to_json(pack).encode(),compresslevel=6,mtime=0)).decode()
        if name=='Yewbow':
            arrow = r.j['Arrow']
    if foley.WHISTLE not in item['files']:
        item['files'].append(foley.WHISTLE)
    item['labels'][foley.WHISTLE]='越界警告 · 棘帽短哨'
    item['summary']=f'六个职业，十件木器。行为图可旋转看动作。另有 {total} 段营地动作，含换哨、登台、绷皮和进棚。'
    library = '行为/棘帽营务.blend'
    for group in (item['sources'],item['evidence']['motion']):
        if (CLAN/library).is_file() and library not in group:
            group.append(library)
    sheet.save()
    manifest.write_text(json.dumps(index,ensure_ascii=False,indent=2)+'\n','utf8')
    for i in range(1,4):
        sheet.include(f'@CombatAudio/StepStone{i}.wav')
    media = 'window.CAMP_MOVES='+to_json(offline)+';\nwindow.CAMP_FOLEY='+to_json(sheet.wav)+';\n'
    config.update(arrow=arrow,blocked=blocked)
    (CAMP/'camp-motion.js').write_text(media+'window.CAMP_MARKS='+to_json(config)+';\n','utf8')
    print(total,'new actions,',len(sheet.rows),'pose tracks,',len(sheet.wav),'scene sounds')


if __name__=='__main__':
    run()
