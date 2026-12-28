"""Relay integration checks without touching production data."""
import os, secrets, sys, json, time, subprocess, tempfile
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from contextlib import contextmanager
port=18769
owner,guest,key=[secrets.token_urlsafe(32) for i in range(3)]
def api(path,token=owner,data=None,expected=200):
    req=Request(f'http://127.0.0.1:{port}'+path,data,{'Authorization':'Bearer '+token,'X-Smysl':'pro','Content-Type':'application/json','Origin':'https://example.org'})
    try:
        with urlopen(req,timeout=20) as r:
            assert r.status==expected
            assert r.headers.get('Access-Control-Allow-Origin')=='https://example.org'
            return json.load(r)
    except HTTPError as e:
        if e.code!=expected:raise
@contextmanager
def serve(d,expires='2037-01-01T00:00:00Z'):
    env=dict(os.environ,SMYSL_MODE='relay',SMYSL_PORT=str(port),SMYSL_DATA=d,SMYSL_ORIGIN='https://example.org',
        SMYSL_WORKER=key,SMYSL_GUEST=guest,SMYSL_OWNER=owner,SMYSL_EXPIRES=expires)
    proc=subprocess.Popen([sys.executable,'-B','server.py'],env=env)
    try:
        for i in range(70):
            try:api('/api');break
            except OSError:time.sleep(.2)
        assert proc.poll() is None
        yield
    finally:
        proc.terminate();proc.wait()
with tempfile.TemporaryDirectory() as d:
    with serve(d):
        api('/api','bad',expected=403)
        api('/cloud',guest,b'https://example.org/x',400)
        api('/worker/next',guest,b'{}',403)
        a=Path('tests/meeting.mp4').read_bytes()
        mid=api('/upload?name=a.mp4',guest,a)['id']
        assert not api('/api')['items']
        api('/video/'+mid,owner,expected=404)
        assert api('/api',guest)['items'][0]['status']=='В очереди'
        assert api('/upload?name=b.mp4',guest,a)=={'existing':mid}
        other=api('/upload?name=c.mp4',owner,a)['id']
        assert other!=mid
    with serve(d):
        job=api('/worker/next',key,b'{}')
        assert job['id']==mid
        assert api('/worker/next',key,b'{}') is None
        api('/worker/'+mid,key,json.dumps({'lease':job['lease'],'error':'test'}).encode())
        assert api('/worker/next',key,b'{}')['id']==other
        assert api('/api',guest)['items'][0]['status']=='Ошибка'
    with serve(d,'2020-01-01T00:00:00Z'):
        api('/api',guest,expected=403)
print('PASS: relay / queue restart / duplicate / access isolation / expiry')
