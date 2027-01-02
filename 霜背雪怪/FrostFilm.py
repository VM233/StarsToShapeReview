"""Produce the three short effects, cue sheet and the terminal's two WebGL clips."""
import base64
import json
import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

from FrostBomb import FPS, FRAMES, HERE, generate

RATE = 48000
CUES = json.loads((HERE/'Audio/Cues.json').read_bytes())
TAKES = ('FrostBomb','PlayerFrostBomb')


def effect(name, n, impacts, seed):
    rng = np.random.default_rng(seed)
    t = np.arange(n)/RATE
    def wind(width):
        source = rng.normal(size=n)
        return np.convolve(source, np.hanning(width)/math.sqrt(width), 'same')
    def decay(s):
        return np.exp(-t/s)
    # Broadband fractures over a short, non-periodic pressure front.
    if name=='FrostBurst':
        y = (wind(230)*.79+wind(11)*.28)*decay(.29)
        y += np.sin(2*np.pi*(47*t+3.5*(1-decay(.018))))*decay(.12)*1.1
        y += wind(6)*.51*decay(.054)
    elif name=='FrostCast':
        y = (wind(130)*.77+wind(27)*.64+wind(7)*.22)*(.3+np.sin(5*t)**2)*decay(.19)
    else:
        # A fine, granular frost creep. No sustained ringing under later pulses.
        y = (wind(118)*.53+wind(12)*.24)*(.3+np.sin(7*t)**2)*decay(.19)
    for i in range(impacts):
        start = 0 if not i else int(rng.random()**2*n*.88)
        x = t[:min(9600,n-start)]
        f = rng.uniform(720,3650)
        damping = rng.uniform(140,310) if name=='FrostCrackle' else rng.uniform(23,90)
        tail = (np.sin(x*(2*np.pi*f))+np.sin(x*(2*np.pi*1.73*f))*.44)*np.exp(-x*damping)
        tick = rng.normal(size=len(x))*np.exp(-x*(230 if name=='FrostCrackle' else 540))
        y[start:start+len(x)] += (.26*tail+.43*tick)*math.exp(-start/n*2.7)
    y *= np.minimum(1,(n-np.arange(n))/720)
    return np.tanh(y*1.27)*.81


def effects():
    for name, impacts, seed in [('FrostCast',5,25),('FrostBurst',31,230),('FrostCrackle',12,151)]:
        spec = CUES['audio'][name]
        y = effect(name,spec['samples'],impacts,seed)
        with wave.open(str(HERE/spec['file']),'wb') as out:
            out.setparams((1,2,RATE,0,'NONE','not compressed'))
            out.writeframes(np.rint(y*32767).astype('<i2').tobytes())

def audio(take):
    mix = np.zeros(FRAMES*RATE//FPS)
    rows = []
    for mark in CUES['preview'][take]:
        start = mark['sample']
        assert (mark['frame']-1)*RATE//FPS==start
        rate = mark['playbackRate']
        sound = CUES['audio'][mark['cue']]
        with wave.open(str(HERE/sound['file'])) as clip:
            assert (clip.getframerate(),clip.getnchannels(),clip.getsampwidth())==(RATE,1,2)
            samples = np.frombuffer(clip.readframes(clip.getnframes()),'<i2')/32768
        assert len(samples)==sound['samples']
        if rate!=1:
            samples = np.interp(np.arange(0,len(samples),rate),np.arange(len(samples)),samples)
        mix[start:start+len(samples)] += samples*10**(mark['gainDB']/20)
        rows.append(dict(frame=mark['frame'],end=math.ceil((start+len(samples))*FPS/RATE),
                         label=sound['label'],source=sound['file'],gainDB=mark['gainDB'],rate=rate))
    assert abs(mix).max()<.99
    path = HERE/'animation-audio.json'
    sheet = json.loads(path.read_bytes())
    track = dict(path=f'Animations/{take}.mp4',cues=rows,fps=FPS,frames=FRAMES,recorded=True)
    sheet['tracks'] = [track]+[t for t in sheet['tracks'] if t['path']!=track['path']]
    path.write_text(json.dumps(sheet,ensure_ascii=False,indent=2)+'\n','utf-8')
    return np.rint(mix*32767).astype('<i2').tobytes()


def film(sound,take):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome',headless=True)
        page = browser.new_page()
        for file in ['FrostBombData.js','FrostIce.js','FrostSurface.js','FrostScene.js']:
            page.add_script_tag(path=HERE/file)
        page.evaluate("""player=>{
          const canvas=document.createElement('canvas');
          canvas.width=1280;canvas.height=720;
          const draw=frostScene(canvas,frostData);
          window.capture=k=>{
            draw(k,'track',[0,0],1,true,player,'tool');
            const error=canvas.getContext('webgl2').getError();
            if(error)throw Error('WebGL '+error);
            return canvas.toDataURL('image/png').split(',')[1];
          };
        }""",take=='PlayerFrostBomb')
        # The caller owns a temporary PCM file for the duration of this encode.
        with subprocess.Popen(['ffmpeg','-loglevel','error','-y','-threads','2',
                               '-f','image2pipe','-framerate',str(FPS),'-i','pipe:0',
                               '-f','s16le','-ar',str(RATE),'-ac','1','-i',str(sound),
                               '-pix_fmt','yuv420p','-c:v','libx264','-threads','2','-crf','16',
                               '-c:a','aac','-b:a','160k','-movflags','+faststart',str(HERE/'Animations'/f'{take}.mp4')],
                              stdin=subprocess.PIPE) as proc:
            for frame in range(FRAMES):
                proc.stdin.write(base64.b64decode(page.evaluate('n=>capture(n)',frame)))
            proc.stdin.close()
            if proc.wait()!=0:
                raise RuntimeError('FFmpeg failed')
        browser.close()


if __name__=='__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scratch',type=Path,help='An unused work folder outside the review library')
    cache = parser.parse_args().scratch.resolve()
    if cache.is_relative_to(HERE.parent):
        parser.error('请使用审阅库外的临时目录')
    cache.mkdir(parents=True,exist_ok=False)
    effects()
    for take in TAKES:
        with (cache/f'{take}.pcm').open('xb') as temp:
            temp.write(audio(take))
    generate(cache)
    for take in TAKES:
        film(cache/f'{take}.pcm',take)
