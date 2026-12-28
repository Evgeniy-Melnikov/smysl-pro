"""Public Yandex Disk files only. No account credentials or arbitrary URL requests."""
import json, re, hashlib, time
from pathlib import Path
from urllib.parse import urlsplit, urlencode
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError

LIMIT=512*1024**2
API='https://cloud-api.yandex.net/v1/disk/public/resources'
FALLBACK=' Проверьте доступ по ссылке или скачайте видео и нажмите «Открыть видео».'

def normalize(link):
    match=re.fullmatch(r'https://(disk\.yandex\.(?:ru|com)|yadi\.sk)/(d|i)/([A-Za-z0-9_-]{5,160})/?(?:[?#][^\s]*)?',link.strip(),re.I)
    if not match:
        raise ValueError('Нужна публичная ссылка на один файл Яндекс Диска.'+FALLBACK)
    return 'https://disk.yandex.ru/'+match[2].lower()+'/'+match[3]

def safe(url):
    p=urlsplit(url)
    h=p.hostname or ''
    if (p.scheme!='https' or p.port not in (443,None) or p.username is not None
        or not re.fullmatch(r'[a-z0-9.-]+',h) or not h.endswith(('.yandex.ru','.yandex.net','.yandex.com','.yandexcloud.net'))):
        raise ValueError('Неожиданный адрес загрузки.'+FALLBACK)
    return url

class Redirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return super().redirect_request(req,fp,code,msg,headers,safe(newurl))

http=build_opener(ProxyHandler({}),Redirect())
def metadata(link,action=''):
    with http.open(API+action+'?'+urlencode({'public_key':link}),timeout=20) as r:
        return json.loads(r.read(131072))

def receive(link,target):
    try:
        meta=metadata(link)
        name=meta['name']
        if meta['type']!='file' or Path(name).suffix.lower() not in ('.mp4','.webm'):
            raise ValueError('Выберите ссылку на отдельную видеозапись MP4 или WebM.')
        if not 0<meta['size']<=LIMIT:
            raise ValueError('Выберите непустую запись до 512 МБ.')
        href=safe(metadata(link,'/download')['href'])
        digest=hashlib.sha256()
        total=0
        deadline=time.monotonic()+600
        with http.open(href,timeout=30) as r, target.open('wb') as out:
            while chunk:=r.read(262144):
                total+=len(chunk)
                if total>LIMIT or time.monotonic()>deadline:
                    raise ValueError('Превышен размер файла или время получения.'+FALLBACK)
                digest.update(chunk)
                out.write(chunk)
        if total!=meta['size'] or (meta.get('sha256') and digest.hexdigest()!=meta['sha256'].lower()):
            raise ValueError('Файл изменился или загружен не полностью.'+FALLBACK)
        return name,total,digest.hexdigest()
    except HTTPError as exc:
        raise ValueError('Яндекс Диск не выдал файл (код %d).'%exc.code+FALLBACK) from None
    except (OSError,KeyError,TypeError,json.JSONDecodeError):
        raise ValueError('Не удалось получить файл с Яндекс Диска.'+FALLBACK) from None
