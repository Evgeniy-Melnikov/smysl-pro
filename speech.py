"""Offline GigaAM v3 E2E RNNT worker. Run in an isolated process."""
import json, os, re, subprocess, sys, wave
from pathlib import Path
from array import array

BASE = Path(__file__).resolve().parent
RUNTIME = BASE / 'runtime'
if not RUNTIME.is_dir(): RUNTIME = BASE.parent/'Lite'/'runtime'
CREATE = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

def decode(path, directory):
    path = Path(path).resolve()
    ff = RUNTIME / 'bin' / 'ffmpeg.exe'
    with path.open('rb') as f:
        header = f.read(4096)
    if not ((path.suffix == '.mp4' and header[4:8] == b'ftyp') or
            (path.suffix == '.webm' and header.startswith(bytes.fromhex('1a45dfa3')) and b'webm' in header)):
        raise ValueError('Файл повреждён или его содержимое не соответствует MP4/WebM.')
    wav = Path(directory) / 'speech.wav'
    cmd = [str(ff), '-nostdin','-hide_banner','-nostats','-protocol_whitelist','file',
           '-format_whitelist','mov,matroska,webm','-i',str(path),'-map','0:a:0','-vn',
           '-t','301','-ac','1','-ar','16000','-af','silencedetect=noise=-35dB:d=0.22',
           '-c:a','pcm_s16le',str(wav)]
    result = subprocess.run(cmd, capture_output=True, encoding='utf8', errors='replace',timeout=120,creationflags=CREATE)
    log = result.stderr
    if not re.search(r'Stream #0:\d+.*Video:',log):
        raise ValueError('Не найдена видеодорожка. Проверьте файл MP4 или WebM.')
    if result.returncode or not wav.exists():
        raise ValueError('Не удалось прочитать звуковую дорожку. Проверьте наличие звука и целостность файла.')
    with wave.open(str(wav),'rb') as audio:
        length = audio.getnframes()/16000
        if length>300: raise ValueError('В Lite выберите видео не длиннее 5 минут.')
        if length<0.4: raise ValueError('Запись слишком короткая.')
        audible=False
        while frames:=audio.readframes(16000):
            if max(map(abs,array('h',frames)))>100:
                audible=True
                break
        if not audible: raise ValueError('Аудиодорожка пустая или слишком тихая для распознавания.')
    starts = re.findall(r'silence_start: (-?[\d.]+)', log)
    ends = re.findall(r'silence_end: ([\d.]+)', log)
    pauses = [(float(a)+float(b))/2 for a,b in zip(starts,ends) if float(b)-float(a)>=0.55]
    points=[0.]
    while length-points[-1]>10:
        start=points[-1]
        options=[p for p in pauses if start+4<=p<=min(start+18,length-1)]
        if not options and length-start<=18: break
        points.append(min(options,key=lambda p:abs(p-start-7),default=start+16))
    return points+[length]

def recognize(folder):
    import torch, gigaam
    from omegaconf import OmegaConf
    torch.set_num_threads(3)
    os.chdir(RUNTIME / 'hf')
    os.environ['PATH']=str(RUNTIME/'bin')+os.pathsep+os.environ.get('PATH','')
    cfg=json.loads(Path('config.json').read_text('utf8'))['cfg']['model']['cfg']
    if cfg['model_name']!='v3_e2e_rnnt': raise ValueError('Нужна GigaAM v3 E2E RNNT')
    for section,target in [('preprocessor','preprocess.FeatureExtractor'),('encoder','encoder.ConformerEncoder'),
                           ('head','decoder.RNNTHead'),('decoding','decoding.RNNTGreedyDecoding')]:
        cfg[section]['_target_']='gigaam.'+target
    cfg['decoding']['model_path']='tokenizer.model'
    model=gigaam.GigaAMASR(OmegaConf.create(cfg))
    weights=torch.load('pytorch_model.bin',map_location='cpu',weights_only=True)
    model.load_state_dict({k.removeprefix('model.'):v for k,v in weights.items()})
    del weights
    model.eval()
    points=json.loads((folder/'points.json').read_text('utf8'))
    chunk=folder/'part.wav'
    lines=[]
    with wave.open(str(folder/'speech.wav'),'rb') as f, torch.inference_mode():
        for i,(start,end) in enumerate(zip(points,points[1:])):
            frames=f.readframes(round(end*16000)-round(start*16000))
            if not frames or max(map(abs,array('h',frames)))<100: continue
            with wave.open(str(chunk),'wb') as out:
                out.setparams(f.getparams())
                out.writeframes(frames.ljust(16000,b'\0'))
            value=model.transcribe(str(chunk))
            if isinstance(value,dict): value=value['e2e']
            text=value.text.strip()
            if text: lines.append(dict(start=round(start,3),end=round(end,3),text=text))
            print(i+1,len(points)-1,flush=True)
    (folder/'lines.json').write_text(json.dumps(lines,ensure_ascii=False),'utf8')

if __name__=='__main__':
    recognize(Path(sys.argv[1]).resolve())
