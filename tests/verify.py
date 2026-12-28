"""Run with the bundled interpreter, from Pro. Receives test clips on the command line."""
import json, os, sys, tempfile, time, subprocess, urllib.request, urllib.parse
from pathlib import Path
from contextlib import contextmanager
port=18768
url=f'http://127.0.0.1:{port}'
def api(path='/api',body=None):
    req=urllib.request.Request(url+path,body,{'X-Smysl':'pro','Content-Type':'application/octet-stream'})
    with urllib.request.urlopen(req,timeout=10) as f:return f.read()
def items():return json.loads(api())['items']
@contextmanager
def serve(directory,broken=False):
    env=dict(os.environ,SMYSL_PORT=str(port),SMYSL_DATA=directory)
    if broken:env['SMYSL_OLLAMA']='missing-model-service.exe'
    proc=subprocess.Popen([sys.executable,'-B','server.py'],env=env)
    try:
        for i in range(100):
            try:items();break
            except OSError:time.sleep(.1)
        assert proc.poll() is None
        yield
    finally:
        proc.terminate();proc.wait()
def wait():
    last=''
    while True:
        state=json.loads(api());x=state['items'][0]
        if x['stage']!=last: print(x['stage'],round(time.monotonic()-start),flush=True);last=x['stage']
        if not state['busy']:break
        time.sleep(1)
    print(x['status'],x['error'],len(x['lines']),x['notes'],flush=True)
    return x
def send(name,body):
    global start
    start=time.monotonic()
    return json.loads(api('/upload?name='+urllib.parse.quote(name),body))['id']
with tempfile.TemporaryDirectory() as d:
    a,b=map(Path,sys.argv[1:3])
    with serve(d,True):
        send('bad.mp4',b'bad')
        assert wait()['status']=='Ошибка'
        for f in sys.argv[3:]:
            p=Path(f);send(p.name,p.read_bytes())
            assert wait()['status']=='Ошибка'
        mid=send(a.name,a.read_bytes())
        assert wait()['lines'] and items()[0]['status']=='Ошибка'
    with serve(d):
        start=time.monotonic()
        api('/retry/'+mid,b'')
        assert wait()['status']=='Готово'
        assert json.loads(api('/upload?name=renamed.mp4',a.read_bytes()))=={'existing':mid}
        for i in range(3):assert len(api('/files/'+mid+'/'+str(i)))>60
        send(b.name,b.read_bytes())
        assert wait()['status']=='Готово'
    with serve(d):
        assert len([x for x in items() if x['status']=='Готово'])==2
        print('PASS: restart + export + retry + two formats',flush=True)
