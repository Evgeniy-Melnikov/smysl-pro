"""Local-only Qwen3 adapter. Never pulls models."""
import json, os, shutil, socket, subprocess, time, urllib.request
from pathlib import Path

BASE=Path(__file__).resolve().parent
MODEL='qwen3:1.7b'
def analyze(lines):
    exe=os.getenv('SMYSL_OLLAMA') or shutil.which('ollama') or str(Path(os.getenv('LOCALAPPDATA',''))/'KVAN-Ollama'/'ollama.exe')
    if not Path(exe).is_file():
        raise ValueError('Не найден Ollama. Укажите путь SMYSL_OLLAMA и повторите анализ.')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        host='127.0.0.1:'+str(sock.getsockname()[1])
    env=dict(os.environ,OLLAMA_HOST=host,OLLAMA_NO_CLOUD='1',OLLAMA_NUM_PARALLEL='1',OLLAMA_KEEP_ALIVE='0')
    proc=subprocess.Popen([exe,'serve'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def api(path,body=None):
        data=json.dumps(body).encode() if body else None
        r=urllib.request.Request('http://'+host+'/api/'+path,data,{'Content-Type':'application/json'})
        with opener.open(r,timeout=420 if body else 3) as f:return json.load(f)
    try:
        for i in range(60):
            if proc.poll() is not None: raise ValueError('Локальный Ollama не запустился.')
            try:
                models=api('tags')['models']
                break
            except OSError: time.sleep(.25)
        else: raise ValueError('Нет ответа локального сервиса Ollama.')
        if MODEL not in [m['name'] for m in models]:raise ValueError('Модель '+MODEL+' отсутствует в Ollama.')
        prompt=(BASE/'Шаблон.txt').read_text('utf-8-sig')
        transcript='\n'.join('[%d] %s'%(i+1,x['text']) for i,x in enumerate(lines))
        fields={'summary':{'type':'string'}}
        for key in ('decisions','tasks','questions'):
            fields[key]={'type':'array','items':{'type':'integer'},'maxItems':12}
        req={'model':MODEL,'stream':False,'think':False,'keep_alive':0,
             'options':{'temperature':0,'num_ctx':6144,'num_predict':480,'num_thread':3},
             'format':{'type':'object','properties':fields,'required':list(fields)},
             'messages':[{'role':'system','content':prompt},{'role':'user','content':transcript}]}
        result=json.loads(api('chat',req)['message']['content'])
        if not result['summary'].strip():raise ValueError('Qwen3 вернула пустой конспект.')
        for key in ('decisions','tasks','questions'):
            result[key]=list(dict.fromkeys(i for i in result[key] if type(i)==int and 1<=i<=len(lines)))
        return result
    finally:
        if proc.poll() is None:proc.terminate()
        proc.wait(timeout=10)
