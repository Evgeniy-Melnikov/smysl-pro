"""Run from Pro. Requires the public link for tests/meeting.mp4."""
import sys, tempfile, hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cloud
for bad in ['https://localhost/d/fixture','http://disk.yandex.ru/d/fixture','https://disk.yandex.ru.evil.invalid/i/fixture']:
    try:cloud.normalize(bad)
    except ValueError:continue
    raise AssertionError('unsafe link')
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'video'
    name,size,sha=cloud.receive(cloud.normalize(sys.argv[1]),p)
    assert p.read_bytes()==Path('tests/meeting.mp4').read_bytes()
    print('PASS Yandex Disk',name,size,sha)
