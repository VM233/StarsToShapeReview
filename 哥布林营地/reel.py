"""Record the local motion review at its native clock. No still sequences, scene edits or Blender renders."""
from base64 import b64decode
from pathlib import Path
import io
import json
import subprocess
import sys
import wave

import numpy as np
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent
FPS=24
RATE=48000
FRAME=RATE//FPS
OUT=ROOT/'营地动作.mp4'


def record_audio(audio,frames,pcm):
    foley=json.loads((ROOT/'camp-motion.js').read_text('utf8').split('window.CAMP_FOLEY=')[1].split(';')[0])
    pcm_values=np.zeros((frames*FRAME,2),np.float64)
    cues=[]
    for cue in audio:
        start=cue['at']*FRAME
        with wave.open(io.BytesIO(b64decode(foley[cue['sound']]['data'])),'rb') as f:
            assert f.getsampwidth()==2
            data=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,f.getnchannels()).astype(float)/32768
            t=np.arange(cue['until']*FRAME-start)*(f.getframerate()*cue['rate']/RATE)
        t=t[t<len(data)]
        val=np.stack([np.interp(t,np.arange(len(data)),v) for v in data.T],axis=1)
        n=min(len(t),RATE//200)
        val[-n:]*=np.linspace(1,0,n)[:,None]
        pcm_values[start:start+len(t)]+=val*cue['gain']
        title=cue['label'] if cue['label'].startswith('玩家') else cue['role']+' · '+cue['label']
        cues.append(dict(frame=cue['at']+1,end=cue['until'],label=title))
    peak=np.max(abs(pcm_values))
    assert .005<peak and 1<=len(cues)<=128
    # Preserve the source mix and leave intersample headroom for AAC.
    scale=min(1.75,.82/peak)
    with wave.open(str(pcm),'wb') as file:
        file.setparams((2,2,RATE,0,'NONE','not compressed'))
        file.writeframes(np.rint(pcm_values*scale*32767).astype('<i2').tobytes())
    print('Audio',len(cues),'marks, peak',round(scale*peak,3),flush=True)
    return dict(path=OUT.name,fps=FPS,frames=frames,recorded=True,cues=cues)


def export(work):
    work=work.resolve()
    assert work.parent==ROOT.parents[2]/'Logs'/'Verification' and (work/'.verification-run').is_file()
    pcm=work/'camp-reel.wav'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True,args=['--enable-unsafe-swiftshader','--renderer-process-limit=1'])
        p=browser.new_page(viewport={'width':1000,'height':650},device_scale_factor=1)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto((ROOT/'预览.html').as_uri()+'#1-motion')
        p.wait_for_function("document.body.dataset.motion==='ready'",timeout=60000)
        p.add_script_tag(path=str(ROOT/'reel.js'))
        reel=p.evaluate("motionReel()")
        n=reel['frames']
        meta=record_audio(reel['audio'],n,pcm)
        print(n,'frames',reel['edits'],flush=True)
        cmd=['ffmpeg','-y','-loglevel','error','-threads','1','-framerate',str(FPS),'-f','image2pipe',
             '-vcodec','mjpeg','-i','pipe:0','-i',str(pcm),'-filter_threads','1',
             '-c:v','libx264','-threads','2','-preset','veryfast','-crf','16','-pix_fmt','yuv420p',
             '-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709',
             '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
             '-c:a','aac','-b:a','192k','-movflags','+faststart',str(OUT)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
            for i in range(n):
                frame=p.evaluate('f=>reel.frame(f)',i)
                assert frame and not errors,errors
                proc.stdin.write(b64decode(frame))
                if not i%120:print(i,'/',n,flush=True)
            proc.stdin.close()
            assert proc.wait(timeout=60)==0
        browser.close()
    spec=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(OUT)]))
    v,a=spec['streams']
    assert v['r_frame_rate']=='24/1' and int(v['nb_frames'])==n
    assert a['codec_name']=='aac' and abs(float(a['duration'])-n/FPS)<1/FPS
    (ROOT/'animation-audio.json').write_text(json.dumps(dict(version=1,tracks=[meta]),ensure_ascii=False,indent=2)+'\n','utf8')
    print('Ready',OUT.name,OUT.stat().st_size)


if __name__=='__main__':
    export(Path(sys.argv[1]))
