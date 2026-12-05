"""Extract the delivered portable ZIP and verify every file independently."""
import hashlib
import json
import os
import subprocess
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

root=Path(__file__).resolve().parents[2]
version=json.loads((root/'desktop/package.json').read_text(encoding='utf-8'))['version']
archive=root/f'桌面端发布/纸间商店_{version}_免安装版.zip'
target=root/'_work'/('portable-check-'+uuid4().hex)
target.mkdir(parents=True)
with ZipFile(archive) as package:
    assert package.testzip() is None
    for member in package.infolist():
        assert (target/member.filename).resolve().is_relative_to(target.resolve())
        assert member.filename.startswith('纸间商店/')
    package.extractall(target)
app=target/'纸间商店'
manifest=json.loads((app/'portable-manifest.json').read_text(encoding='utf-8'))
for name,expected in manifest.items():
    path=(app/name).resolve()
    assert path.is_relative_to(app.resolve())
    assert hashlib.sha256(path.read_bytes()).hexdigest()==expected
result={'version':version,'portable_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
        'zip_crc_ok':True,'extracted_file_hashes_ok':True,'verified_files':len(manifest),
        'extracted_directory':str(app),'executable':str(app/'PaperDays.exe')}
if os.name=='nt':
    environment=os.environ.copy()
    environment.pop('ELECTRON_RUN_AS_NODE',None)
    environment.pop('NODE_OPTIONS',None)
    process=subprocess.Popen([str(app/'PaperDays.exe')],cwd=app,env=environment)
    result['launched_pid']=process.pid
folder=root/'desktop/.test-output'
folder.mkdir(parents=True,exist_ok=True)
(folder/'portable-extraction.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
