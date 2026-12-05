"""Install a hash-pinned source archive without touching runtime data or secrets."""
import hashlib
import json
import re
import sys
from pathlib import Path,PurePosixPath
from zipfile import ZipFile

root=Path('C:/PaperDays/app')
if sys.platform!='win32' or not (root/'.env').exists():
    raise SystemExit('This installer is restricted to the initialized Windows deployment')
archive=Path(sys.argv[1])
expected=sys.argv[2].lower()
if archive.resolve().parent!=Path('C:/PaperDays/deployment').resolve() or not re.fullmatch('[a-f0-9]{64}',expected):
    raise SystemExit('Unexpected release path or digest')
if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:
    raise SystemExit('Release SHA256 mismatch')
changed=[]
with ZipFile(archive) as package:
    if package.testzip() is not None: raise SystemExit('ZIP CRC mismatch')
    manifest=json.loads(package.read('paper-days/source-manifest.json'))
    verified={}
    for name,digest in manifest.items():
        path=PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or any(part in {'.env','instance','.venv','_work','.git'} for part in path.parts):
            raise SystemExit('Unsafe source path')
        data=package.read('paper-days/'+name)
        if hashlib.sha256(data).hexdigest()!=digest: raise SystemExit('Source manifest mismatch')
        verified[name]=data
    for name,data in verified.items():
        target=root.joinpath(*PurePosixPath(name).parts)
        if not target.resolve().is_relative_to(root.resolve()): raise SystemExit('Unsafe target')
        if target.exists() and target.read_bytes()==data: continue
        target.parent.mkdir(parents=True,exist_ok=True)
        temporary=target.with_name(target.name+'.deploy-tmp')
        temporary.write_bytes(data)
        temporary.replace(target)
        changed.append(name)
    (root/'source-manifest.json').write_bytes(package.read('paper-days/source-manifest.json'))
for name,digest in manifest.items():
    if hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest: raise SystemExit('Deployed source differs')
result={'source_archive_sha256':expected,'source_files_verified':len(manifest),'changed_files':changed,'runtime_data_and_credentials_excluded':True}
(root.parent/'deployment/source-deployment.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
