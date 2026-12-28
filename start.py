import os,sys,time,subprocess,urllib.request,json,webbrowser
from pathlib import Path
base=Path(__file__).resolve().parent
url='http://127.0.0.1:8768'
def ready():
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url+'/api',timeout=1) as r:
            return json.load(r).get('app')=='smysl-pro'
    except Exception:return False
if not ready():
    env=dict(os.environ,PYTHONUTF8='1',SMYSL_PORT='8768')
    env.pop('SMYSL_DATA',None)
    with (base/'start.log').open('ab') as log:
        proc=subprocess.Popen([sys.executable,'-B','server.py'],cwd=base,env=env,stdin=subprocess.DEVNULL,
            stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    for _ in range(75):
        if ready():break
        if proc.poll() is not None:break
        time.sleep(.2)
    if not ready():sys.exit('Не удалось запустить «Смысл». Посмотрите start.log рядом с программой.')
if '--no-browser' not in sys.argv:webbrowser.open(url)
print(url)
