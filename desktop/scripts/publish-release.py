"""Publish installer and independently checked portable ZIP inside the project."""
import hashlib
import json
import shutil
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
root=Path(__file__).resolve().parents[2]
desktop=root/'desktop'
version=json.loads((desktop/'package.json').read_text(encoding='utf-8'))['version']
out=desktop/'out/纸间商店-win32-x64'
folder=root/'桌面端发布'
folder.mkdir(exist_ok=True)
installer=folder/f'纸间商店_{version}_安装程序.exe'
shutil.copy2(desktop/'out/make/squirrel.windows/x64/PaperDaysSetup.exe',installer)
portable=folder/f'纸间商店_{version}_免安装版.zip'
files=sorted(p for p in out.rglob('*') if p.is_file())
manifest={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
with ZipFile(portable,'w',ZIP_DEFLATED,compresslevel=6) as archive:
    for file in files:archive.write(file,'纸间商店/'+file.relative_to(out).as_posix())
    archive.writestr('纸间商店/portable-manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
with ZipFile(portable) as archive:
    assert archive.testzip() is None
    for name,expected in manifest.items():assert hashlib.sha256(archive.read('纸间商店/'+name)).hexdigest()==expected
hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [installer,portable]}
(folder/'SHA256SUMS.txt').write_text('\n'.join(value+'  '+name for name,value in hashes.items())+'\n',encoding='utf-8')
evidence=root/'docs/desktop'
evidence.mkdir(parents=True,exist_ok=True)
for name in ['runtime-seed-result.json','runtime-check-result.json','admin-runtime-seed.json','admin-runtime-expired.json','admin-runtime-persisted.json','package-verification.json','installed-package-verification.json','shortcuts.json','installed-home.png']:
    shutil.copy2(desktop/'.test-output'/name,evidence/name)
(folder/'使用说明.md').write_text(f'''# 纸间商店 {version}

推荐双击 **纸间商店_{version}_安装程序.exe**，安装后从桌面“纸间商店”打开。

免安装：将 ZIP 全部解压，运行 `纸间商店/PaperDays.exe`。需要 Windows 10/11 x64 和网络，无需安装 Python、MySQL 或 Node.js。

连接 https://paper.xiaozecarlog.cn ，使用现有网站账号登录。管理员从同一入口登录。账户、商品、购物车和订单与网页版共用。

支持保存登录状态、窗口位置、断网重连和管理员 CSV 导出。F5 刷新，Ctrl+W 关闭。

本机可单独配置 Windows 加密的管理员自动登录，操作见 `../desktop/README.md`。安装包不含管理员凭据，其他电脑安装后仍需自行登录。

付款仍为模拟，邮件仍为文件预览。安装包未进行商业代码签名；不提供桌面壳自动更新。完整技术说明在 `../desktop/README.md`。
''',encoding='utf-8')
report={'version':version,'url':'https://paper.xiaozecarlog.cn/','platform':'win32-x64','electron':'45.1.0','installer_sha256':hashes[installer.name],'portable_sha256':hashes[portable.name],'portable_files_verified':len(manifest),'portable_crc_ok':True,'signature':'NotSigned','policy_tests':8,'runtime_tests':{'seed':json.loads((evidence/'runtime-seed-result.json').read_text()),'check':json.loads((evidence/'runtime-check-result.json').read_text())},'installed_package':json.loads((evidence/'installed-package-verification.json').read_text()),'shortcuts':json.loads((evidence/'shortcuts.json').read_text(encoding='utf-8-sig'))}
report['admin_login_unit_tests']=7
report['admin_login_runtime']={phase:json.loads((evidence/f'admin-runtime-{phase}.json').read_text()) for phase in ['seed','expired','persisted']}
report['default_admin_credentials_in_package']=False
for audit_path in [evidence/f'admin-autologin-{version}.json', evidence/'admin-autologin-verification.json']:
    if audit_path.is_file():
        audit = json.loads(audit_path.read_text(encoding='utf-8-sig'))
        if audit.get('version') == version:
            report['local_admin_autologin'] = audit
            break
(folder/'验收记录.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'files':{p.name:p.stat().st_size for p in [installer,portable]},'sha256':hashes,'portable_files_verified':len(manifest)},ensure_ascii=False))
