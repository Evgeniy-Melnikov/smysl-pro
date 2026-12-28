"""A single outbound worker. Both uploads and cloud jobs use analyze_job."""
import json, os, sys, time, subprocess, hashlib, tempfile
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, Request, HTTPRedirectHandler
from urllib.error import HTTPError
from speech import BASE, CREATE, decode
from analysis_local import analyze, MODEL
from evidence import evidence

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):return None
client=build_opener(ProxyHandler({}),NoRedirect())
url=os.environ['SMYSL_SERVER'].rstrip('/')
if not url.startswith(('https://','http://127.0.0.1:')):raise SystemExit('Требуется HTTPS')
token=os.environ['SMYSL_WORKER']
def call(path,data=None):
    req=Request(url+'/worker/'+path,None if data is None else json.dumps(data).encode(),
        {'Authorization':'Bearer '+token,'Content-Type':'application/json','X-Smysl':'pro'})
    return client.open(req,timeout=60)

def analyze_job(job):
    mid=job['id']
    def report(**fields):
        with call(mid,dict(lease=job['lease'],**fields)):pass
    lines=job['lines']
    stage='проверки видео'
    try:
        if not lines:
            with tempfile.TemporaryDirectory(prefix='smysl-pro-') as tmp:
                folder=Path(tmp)
                path=folder/('source'+Path(job['name']).suffix.lower())
                digest=hashlib.sha256()
                with call(mid+'/'+job['lease']) as r,path.open('wb') as f:
                    while chunk:=r.read(262144):
                        if f.tell()+len(chunk)>512*1024**2:raise ValueError('Видео превышает 512 МБ.')
                        f.write(chunk)
                        digest.update(chunk)
                if digest.hexdigest()!=job['digest']:raise ValueError('Передача прервана. Загрузите файл заново.')
                pts=decode(path,folder)
                (folder/'points.json').write_text(json.dumps(pts))
                stage='распознавания речи'
                report(stage='Распознавание речи · GigaAM v3',duration=pts[-1])
                subprocess.run([sys.executable,'-B',str(BASE/'speech.py'),tmp],check=True,
                    timeout=900,creationflags=CREATE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                lines=json.loads((folder/'lines.json').read_text('utf8'))
                if not lines:raise ValueError('Разборчивая речь не найдена. Проверьте звук в записи.')
        stage='составления конспекта'
        report(stage='AI-анализ · '+MODEL,lines=lines)
        notes=evidence(lines,analyze(lines))
        if not os.getenv('SMYSL_LOCAL'):
            folder=BASE/'Результаты'/job['owner']/mid
            folder.mkdir(parents=True,exist_ok=True)
            (folder/'Данные.json').write_text(json.dumps(dict(name=job['name'],date=job['date'],lines=lines,notes=notes),ensure_ascii=False,indent=2),'utf8')
        report(notes=notes)
    except Exception as e:
        error=str(e) if type(e) is ValueError else f'Ошибка {stage} ({type(e).__name__}). Проверьте модели, память и соединение.'
        report(error=error)

if __name__=='__main__':
    while True:
        try:
            with call('next',{}) as r:job=json.load(r)
            if job:analyze_job(job)
            else:time.sleep(2 if os.getenv('SMYSL_LOCAL') else 8)
        except Exception as exc:
            if os.getenv('SMYSL_LOCAL') and (isinstance(exc,ConnectionError) or getattr(exc,'code',None)==403 or isinstance(getattr(exc,'reason',None),ConnectionRefusedError)):break
            print('Связь с очередью:',type(exc).__name__,flush=True)
            time.sleep(10)
