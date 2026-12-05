"""Reproducible source archive; excludes credentials, databases, venv and QA scratch."""
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parent.parent
archive = root / '纸间商城_源码.zip'
included = ['shop', 'static', 'templates', 'scripts', 'tests', 'docs']
files = [root / name for name in ['README.md','requirements.txt','requirements.lock.txt','.gitignore','.env.example','run.py','启动纸间商店.cmd','运行测试.cmd','运行MySQL测试.cmd','ex.html','云端演示记录.md']]
for name in included:
    files.extend(p for p in (root/name).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc')
desktop=root/'desktop'
for name in ['package.json','pnpm-lock.yaml','pnpm-workspace.yaml','.npmrc','.gitignore','forge.config.cjs','README.md']:
    if (desktop/name).is_file(): files.append(desktop/name)
for name in ['src','ui','assets','scripts','tests']:
    files.extend(p for p in (desktop/name).rglob('*') if p.is_file() and not any(part in {'.test-output','node_modules','__pycache__','.artifacts'} for part in p.relative_to(desktop).parts))
files = sorted(files, key=lambda p:p.relative_to(root).as_posix())
manifest = {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
with ZipFile(archive,'w',ZIP_DEFLATED) as z:
    for path in files:
        z.write(path, 'paper-days/' + path.relative_to(root).as_posix())
    z.writestr('paper-days/source-manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
with ZipFile(archive) as z:
    assert z.testzip() is None
    for path,expected in manifest.items():
        assert hashlib.sha256(z.read('paper-days/'+path)).hexdigest() == expected
result = dict(archive=archive.name,files=len(files)+1,sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),crc_ok=True,source_hashes_ok=True)
(root/'源码包校验.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
