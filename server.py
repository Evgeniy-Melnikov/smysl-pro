from pathlib import Path
import contextlib, json, os, sqlite3, subprocess, sys, threading, uuid, shutil
from datetime import datetime
import uvicorn
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from speech import BASE, CREATE
from analysis_local import MODEL

PORT=int(os.getenv('SMYSL_PORT','8768'))
ROOT=Path(os.getenv('SMYSL_DATA',BASE/'Встречи')).resolve()
ROOT.mkdir(exist_ok=True,parents=True)
DB=ROOT/'meetings.sqlite3'
lock=threading.RLock()
WORK='Обрабатывается'
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
exports=('Расшифровка.txt','Конспект.md','Данные.json')
@contextlib.contextmanager
def db():
    with contextlib.closing(sqlite3.connect(DB,timeout=10)) as conn:
        with conn: yield conn

def save(item,**fields):
    item.update(fields)
    with db() as c:
        c.execute('INSERT INTO meetings VALUES(?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body',
                  (item['id'],json.dumps(item,ensure_ascii=False)))

def get(mid):
    with db() as c:
        row=c.execute('SELECT body FROM meetings WHERE id=?',(mid,)).fetchone()
    if not row:raise HTTPException(404,'Встреча не найдена')
    return json.loads(row[0])

def stamp(t):
    m,s=divmod(int(t),60)
    return f'{m:02}:{s:02}'

def files(item):
    folder=ROOT/item['id']
    folder.mkdir(exist_ok=True)
    lines=item['lines']
    txt='\n\n'.join(f"[{stamp(x['start'])}] {x['text']}" for x in lines)
    md='# '+item['name']+'\n\n'+item['date']+'\n\n'
    if item.get('notes'):
        n=item['notes']
        md+='## Краткое содержание\n\n'+n['summary']+'\n'
        for k,title in [('decisions','Решения'),('tasks','Задачи'),('questions','Открытые вопросы')]:
            md+='\n## '+title+'\n\n'
            for quote in n[k]:
                x=lines[quote['line']-1]
                md+=f"- [{stamp(x['start'])}] {quote['text']}\n"
            if not n[k]:md+='Не упомянуто\n'
    else:md+='Конспект пока не готов.'
    for name,value in zip(exports,(txt,md,json.dumps(visible(item),ensure_ascii=False,indent=2))):
        tmp=folder/(name+'.tmp')
        tmp.write_text(value,'utf8')
        tmp.replace(folder/name)


import secrets, time, hashlib
import cloud
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from urllib.parse import urlsplit
from fastapi.concurrency import run_in_threadpool
PUBLIC=BASE/'public'
REMOTE=os.getenv('SMYSL_MODE')=='relay'
URL=f'http://127.0.0.1:{PORT}'
KEY=os.environ['SMYSL_WORKER'] if REMOTE else secrets.token_urlsafe(32)
ORIGIN=os.environ['SMYSL_ORIGIN'].rstrip('/') if REMOTE else URL
if REMOTE:
    keys=[KEY,os.environ['SMYSL_OWNER'],os.environ['SMYSL_GUEST']]
    if min(map(len,keys))<24 or len(set(keys))!=3 or not ORIGIN.startswith('https://'):
        raise RuntimeError('Проверьте адрес и три разных ключа')
    expiry=datetime.fromisoformat(os.environ['SMYSL_EXPIRES']).timestamp()
    app.add_middleware(CORSMiddleware,allow_origins=[ORIGIN],allow_methods=['GET','POST'],allow_headers=['Authorization','X-Smysl','Content-Type'])
QUEUE='В очереди'
RECEIVE='Получение файла'
def visible(m):
    return {k:v for k,v in m.items() if k not in ('owner','digest','lease','until','url')}
def all_rows():
    with db() as c:return [json.loads(r[0]) for r in c.execute('SELECT body FROM meetings ORDER BY rowid')]
def video(m):return ROOT/(m['id']+'.video')
def owned(req,mid):
    m=get(mid)
    if m['owner']!=req.state.owner:raise HTTPException(404,'Встреча не найдена')
    return m

@app.middleware('http')
async def guard(req:Request,call):
    def deny():return JSONResponse({'detail':'Проверьте код доступа и срок его действия.'},403)
    if REMOTE and req.url.path in ('/','/ui.js','/project','/stop'):return deny()
    if not REMOTE and req.headers.get('host')!=urlsplit(URL).netloc:return deny()
    if req.method=='OPTIONS' and REMOTE:return await call(req)
    if req.method=='POST' and (req.headers.get('x-smysl')!='pro' or req.headers.get('origin') not in (None,ORIGIN)):return deny()
    auth=req.headers.get('authorization','').encode()
    def valid(k):return secrets.compare_digest(auth,('Bearer '+k).encode())
    if req.url.path.startswith('/worker/'):
        if not valid(KEY):return deny()
    elif not REMOTE:req.state.owner='owner'
    elif valid(os.environ['SMYSL_OWNER']):req.state.owner='owner'
    elif valid(os.environ['SMYSL_GUEST']) and time.time()<expiry:req.state.owner='guest'
    else:
        r=deny()
        r.headers['Access-Control-Allow-Origin']=ORIGIN
        return r
    r=await call(req)
    r.headers['Cache-Control']='no-store'
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['Content-Security-Policy']="default-src 'self'; style-src 'self' 'unsafe-inline'; media-src blob:; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'"
    return r

@app.get('/')
def home():return FileResponse(PUBLIC/'index.html')
@app.get('/ui.js')
def script():return FileResponse(PUBLIC/'ui.js',media_type='text/javascript')
@app.get('/project')
def project():return FileResponse(PUBLIC/'Справка.html')
@app.get('/api')
def meetings(req:Request):
    rows=[visible(x) for x in reversed(all_rows()) if x['owner']==req.state.owner]
    return {'app':'smysl-pro','items':rows,'busy':any(x['status'] in (WORK,QUEUE,RECEIVE) for x in rows)}
@app.get('/files/{mid}/{index}')
def export(req:Request,mid:str,index:int):
    m=owned(req,mid)
    if index not in range(3) or not m['lines']:raise HTTPException(404)
    name=exports[index]
    f=ROOT/mid/name
    if not f.exists():raise HTTPException(404)
    return FileResponse(f,filename=name,media_type='application/octet-stream')
@app.get('/video/{mid}')
def play(req:Request,mid:str):
    m=owned(req,mid)
    if not video(m).exists():raise HTTPException(404)
    return FileResponse(video(m),media_type='video/'+Path(m['name']).suffix[1:].lower())

def new(owner,name,source):
    return dict(id=uuid.uuid4().hex,name=name,size=0,date=datetime.now().astimezone().isoformat(timespec='seconds'),
        source=source,owner=owner,status=RECEIVE,stage=RECEIVE,lines=[],notes=None,error='',model=MODEL)
def enqueue(m,name,size,digest):
    with lock:
        for x in reversed(all_rows()):
            if x['owner']==m['owner'] and x.get('digest')==digest and x['status'] in (WORK,QUEUE,'Готово'):
                video(m).unlink(missing_ok=True)
                with db() as c:c.execute('DELETE FROM meetings WHERE id=?',(m['id'],))
                return {'existing':x['id']}
        save(m,name=name,size=size,digest=digest,status=QUEUE,stage=QUEUE)
        return {'id':m['id']}

def check_limit(owner):
    if REMOTE:
        rows=[x for x in all_rows() if x['owner']==owner]
        if sum(x['status']==RECEIVE for x in all_rows())>=2:raise HTTPException(429,'Идёт получение файлов. Повторите позже.')
        if sum(x['status']!='Ошибка' for x in rows)>= (12 if owner=='guest' else 100) or shutil.disk_usage(ROOT).free<2*1024**3:
            raise HTTPException(429,'Лимит записей или места на сервере. Обратитесь к владельцу.')
@app.post('/cloud')
async def add(req:Request):
    owner=req.state.owner
    try:
        if int(req.headers.get('content-length','9999'))>4096:raise ValueError('Слишком длинная ссылка.')
        link=cloud.normalize((await req.body()).decode())
    except ValueError as e:raise HTTPException(400,str(e))
    m=new(owner,'Яндекс Диск','Из облака')
    with lock:
        check_limit(owner)
        save(m)
    try:
        info=await run_in_threadpool(cloud.receive,link,video(m))
        return enqueue(m,*info)
    except Exception as e:
        video(m).unlink(missing_ok=True)
        save(m,status='Ошибка',stage='',error=str(e) if type(e) is ValueError else 'Не удалось получить видео.'+cloud.FALLBACK)
        return {'id':m['id']}

@app.post('/upload')
async def upload(req:Request):
    name=Path(req.query_params.get('name','')).name[:255]
    if Path(name).suffix.lower() not in ('.mp4','.webm'):raise HTTPException(400,'Выберите MP4 или WebM.')
    m=new(req.state.owner,name,'Загружено вручную')
    with lock:
        check_limit(req.state.owner)
        save(m)
    try:
        digest=hashlib.sha256()
        size=0
        with video(m).open('wb') as f:
            async for chunk in req.stream():
                size+=len(chunk)
                if size>cloud.LIMIT:raise HTTPException(413,'Выберите файл до 512 МБ.')
                digest.update(chunk)
                f.write(chunk)
        return enqueue(m,name,size,digest.hexdigest())
    except BaseException:
        video(m).unlink(missing_ok=True)
        save(m,status='Ошибка',stage='',error='Передача не завершена. Выберите видео заново.')
        raise

@app.post('/retry/{mid}')
def retry(req:Request,mid:str):
    with lock:
        m=owned(req,mid)
        if not m['lines'] or m['status']!='Ошибка':raise HTTPException(400,'Повторный анализ недоступен.')
        save(m,status=QUEUE,stage=QUEUE,error='')
        return {'id':mid}

@app.post('/worker/next')
def take():
    with lock:
        rows=all_rows()
        for m in rows:
            if m['status']==WORK:
                if m['until']>time.time():return None
                save(m,status=QUEUE,stage=QUEUE)
        for m in rows:
            if m['status']==QUEUE:
                save(m,status=WORK,stage='Проверка видео',lease=secrets.token_hex(16),until=time.time()+1800)
                return m

def leased(mid,lease):
    m=get(mid)
    if m['status']!=WORK or m.get('lease')!=lease:raise HTTPException(409)
    return m
@app.get('/worker/{mid}/{lease}')
def original(mid:str,lease:str):return FileResponse(video(leased(mid,lease)))
@app.post('/worker/{mid}')
def progress(mid:str,data:dict):
    with lock:
        m=leased(mid,data.get('lease'))
        m.update({k:v for k,v in data.items() if k in ('stage','lines','duration','notes','error')})
        if m['error'] or m['notes']:
            m.update(status='Ошибка' if m['error'] else 'Готово',stage='')
            if m['lines']:files(m)
            if m['error'] and not m['lines']:video(m).unlink(missing_ok=True)
        elif m['lines']:files(m)
        save(m,until=time.time()+1800)
        return {'ok':True}

@app.post('/stop')
def stop():
    if REMOTE:raise HTTPException(403)
    if any(m['status'] in (WORK,QUEUE,RECEIVE) for m in all_rows()):raise HTTPException(409,'Дождитесь окончания обработки.')
    service.should_exit=True
    return {'stopped':True}

if __name__=='__main__':
    with db() as c:c.execute('CREATE TABLE IF NOT EXISTS meetings(id TEXT PRIMARY KEY,body TEXT NOT NULL)')
    for m in all_rows():
        if m['status']==RECEIVE:
            video(m).unlink(missing_ok=True)
            save(m,status='Ошибка',stage='',error='Получение прервано. Повторите загрузку.')
        if m['status']==WORK and not REMOTE:save(m,status=QUEUE,stage=QUEUE)
    service=uvicorn.Server(uvicorn.Config(app,host=os.getenv('SMYSL_BIND','127.0.0.1') if REMOTE else '127.0.0.1',port=PORT,access_log=False,log_level='warning'))
    if not REMOTE:
        def spawn():
            while not service.started and not service.should_exit:time.sleep(.1)
            if not service.should_exit:
                proc=subprocess.Popen([sys.executable,'-B',str(BASE/'worker.py')],creationflags=CREATE,
                    env=dict(os.environ,SMYSL_LOCAL='1',SMYSL_SERVER=URL,SMYSL_WORKER=KEY))
                while not service.should_exit and proc.poll() is None:time.sleep(.3)
                if proc.poll() is None:proc.terminate()
        threading.Thread(target=spawn,daemon=True).start()
    service.run()
