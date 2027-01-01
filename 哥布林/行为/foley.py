"""Sound references are shared by the terminal rail and the real-time camp viewer. Frames are 1-based."""
from pathlib import Path
import json
import math
import wave

from rig import CLAN, ROOT, FPS, b64encode
import climb
import duty
import shelter

WHISTLE = '声音/棘帽短哨.wav'
SHEET = CLAN/'animation-audio.json'


def cue(frame, label, sound, gain=.3, rate=1):
    if '/' not in sound:
        sound = '@InteractionAudio/'+sound+'.wav'
    return dict(frame=int(frame),label=label,sound=sound,gain=gain,rate=rate)


def step(frame, i, material='Grass', rate=1, gain=.3):
    surface = {'Wood':'踏木','Grass':'草地','Dirt':'泥地'}[material]
    return cue(frame,surface+(' · 左脚' if i%2==0 else ' · 右脚'),
               f'@CombatAudio/Step{material}{1+i%3}.wav',gain,rate)


def added(key):
    if key=='Approach':
        return [step(f+1,i,'Grass',.96,.26) for i,f in enumerate([12,22,32,42,52])]
    if key in ('SlipIn','BackIn','SlipOut','StepOut'):
        rev = key in ('SlipOut','StepOut')
        first = {'SlipOut':'SlipIn','StepOut':'BackIn'}.get(key,key)
        marks = shelter.FOOTFALLS[first]
        # On exit a new contact happens when a reverse-sampled foot has finished moving.
        d = 10 if first=='SlipIn' else 14
        return sorted([step((marks[-1]+7-f+d if rev else f)+1,i,'Dirt',1.13,.18)
                       for i,f in enumerate(marks)],key=lambda c:c['frame'])
    if key in ('ClimbUp','ClimbDown','FaceRoad','FaceLadder'):
        turning = key.startswith('Face')
        marks = climb.TURN_MARKS if turning else climb.MARKS
        last = marks[-1]+(4 if turning else 12)
        d = 9 if turning else 17
        rev = key in ('ClimbDown','FaceLadder')
        return sorted([step((last-f+d if rev else f)+1,i,'Grass' if key=='ClimbDown' and i<2 else 'Wood',
                            (1.09 if turning else .97)+.05*(i%2),.17 if turning else .32)
                       for i,f in enumerate(marks)],key=lambda c:c['frame'])
    table = {
        'HighShot':[cue(13,'俯射松弦','@WorldAudio/Bow1.wav',.6),cue(20,'落在横木','Wood2',.29,1.16)],
        'Alert':[cue(6,'首次目击 · 短哨',WHISTLE,.46)],
        'Whistle':[cue(6,'首次目击 · 短哨',WHISTLE,.46)],
        'Feed':[cue(15,'咬口粮','Eat1',.29),cue(30,'咀嚼','Eat2',.24)],
        'Peek':[cue(7,'压低身形','Equip1',.14)],
        'RaiseShield':[cue(10,'转过盾面','Equip2',.21,.92),cue(45,'木盾归侧','Wood1',.13,1.28)],
        'PlantShield':[cue(10,'送出塔盾','Equip1',.29,.82),cue(24,'盾沿落地','Wood2',.42,.88),
                       cue(44,'提盾','Equip2',.26,.83)],
        'BarWay':[cue(9,'横过矛杆','@CombatAudio/SwingLight.wav',.19,.82),cue(47,'收矛','Equip2',.2)],
        'Tighten':[cue(duty.GRIP,'捏住绳结','Equip1',.21),cue(duty.GRIP+2,'绳索收紧','Reel1',.32,.7),
                   cue(40,'架木受力','Wood1',.19,.86),cue(duty.PULL_END+1,'松手','Equip2',.15,.91)],
        'Settle':[cue(20,'压住卧草','@CombatAudio/NestHay1.wav',.4,.75),
                  cue(25,'草叶挤动','Grass1',.22,.92)],
        'Startle':[cue(6,'惊醒 · 抬头','Equip2',.22),cue(12,'卧草回弹','@CombatAudio/NestHay2.wav',.4,.69)],
    }
    return table.get(key,[])


class Sheet:
    def __init__(self):
        data = json.loads(SHEET.read_text('utf8'))
        self.video = {t['path']:t for t in data['tracks'] if t['path'].endswith('.mp4')}
        self.rows = []
        self.wav = {}

    def for_actor(self,r,pack,path):
        folder = r.path.parent.name+'/动作/'
        for k,clip in pack['clips'].items():
            cues = added(k)
            if k in r.original:
                movie = folder+r.name+'_'+k+'.mp4'
                row = self.video.get(movie)
                if not row:
                    a, = [a for a in r.info['actions'] if a['name']==k]
                    row = dict(path=movie,cues=[],fps=FPS,frames=a['last']-int(a['loop']),recorded=False)
                    self.video[movie] = row
                if cues:
                    row['cues'] = cues
                    row.pop('note',None)
                else:
                    cues = row['cues']
                assert not row['recorded'] and row['fps']==FPS
            for c in cues:
                assert 1<=c['frame']<=clip['frames'], (k,c)
            self.rows.append(dict(path=path,clip=k,cues=cues))

    def attach(self, path, pack):
        # Add resolved marks only to the offline scene copy, never to the clean .poses.json.
        for row in self.rows:
            k = row['clip']
            if row['path']!=path or k not in pack['clips']:
                continue
            clip = pack['clips'][k]
            clip['cues'] = []
            for c in row['cues']:
                key=c['sound']
                self.include(key)
                length = self.wav[key]['seconds']/c['rate']
                last = min(c['frame']-1+math.ceil(length*FPS-1e-8),clip['frames'])
                clip['cues'].append(dict(c,end=last))

    def include(self,key):
        if key in self.wav:
            return
        file = ROOT/'Assets/GameResources/Resources'/key[1:] if key.startswith('@') else CLAN/key
        with wave.open(str(file),'rb') as source:
            seconds = source.getnframes()/source.getframerate()
        self.wav[key] = dict(data=b64encode(file.read_bytes()).decode('ascii'),seconds=seconds)

    def save(self):
        tracks = [*self.video.values(),*self.rows]
        SHEET.write_text(json.dumps(dict(version=1,tracks=tracks),ensure_ascii=False,indent=2)+'\n','utf8')
