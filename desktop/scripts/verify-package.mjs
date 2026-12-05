import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {Data,NtExecutable,NtExecutableResource,Resource} from 'resedit';
import {listPackage,extractFile} from '@electron/asar';
import {getCurrentFuseWire,FuseV1Options,FuseState} from '@electron/fuses';
const root=fileURLToPath(new URL('../',import.meta.url));
const version=JSON.parse(await fs.readFile(path.join(root,'package.json'),'utf8')).version;
const app=path.join(root,'out/纸间商店-win32-x64');
const installer=path.join(root,'out/make/squirrel.windows/x64/PaperDaysSetup.exe');
const digest=data=>createHash('sha256').update(data).digest('hex');
const iconHash=item=>digest(Buffer.from(item.isRaw()?item.bin:item.generate()));
const icon=await fs.readFile(path.join(root,'assets/paper.ico'));
const expected=Data.IconFile.from(icon).icons.map(item=>iconHash(item.data)).sort();
const targets={installer,application:path.join(app,'PaperDays.exe')};
if(process.argv[2]){
  targets.installedApplication=path.join(process.argv[2],`app-${version}/PaperDays.exe`);
  targets.installedLauncher=path.join(process.argv[2],'PaperDays.exe');
  assert.equal(digest(await fs.readFile(path.join(process.argv[2],'app.ico'))),digest(icon));
}
const checks={};
for(const [name,filename] of Object.entries(targets)){
  const resources=NtExecutableResource.from(NtExecutable.from(await fs.readFile(filename)));
  const groups=Resource.IconGroupEntry.fromEntries(resources.entries);
  assert.ok(groups.some(group=>JSON.stringify(group.getIconItemsFromEntries(resources.entries).map(iconHash).sort())===JSON.stringify(expected)),name+' icon mismatch');
  checks[name+'Icon']=true;
}
const archive=path.join(app,'resources/app.asar');
assert.equal(JSON.parse(extractFile(archive,'package.json').toString()).version,version);
const entries=listPackage(archive);
for(const entry of entries){
  assert.ok(!/(?:^|\/)(?:\.env|instance|\.test-output|\.cache|tests|\.venv)(?:\/|$)/.test(entry),entry);
  if(entry.startsWith('/node_modules/'))assert.ok(['electron-squirrel-startup','debug','ms'].includes(entry.slice('/node_modules/'.length).split('/')[0]),entry);
}
const policy=extractFile(archive,'src/policy.cjs').toString();
assert.ok(policy.includes('https://paper.xiaozecarlog.cn/'));
assert.ok(!policy.includes('carlog-cloud')&&!policy.includes('www.xiaozecarlog.cn'));
checks.sourceArchiveIsolated=true;
const wire=await getCurrentFuseWire(path.join(app,'PaperDays.exe'));
for(const option of [FuseV1Options.RunAsNode,FuseV1Options.EnableNodeOptionsEnvironmentVariable,FuseV1Options.EnableNodeCliInspectArguments])assert.equal(wire[option],FuseState.DISABLE);
for(const option of [FuseV1Options.EnableCookieEncryption,FuseV1Options.EnableEmbeddedAsarIntegrityValidation,FuseV1Options.OnlyLoadAppFromAsar])assert.equal(wire[option],FuseState.ENABLE);
checks.hardenedFuses=true;
const result={passed:true,version,checkedAt:new Date().toISOString(),iconFrames:expected.length,asarEntries:entries.length,checks,sourceIconSHA256:digest(icon),installerSHA256:digest(await fs.readFile(installer))};
await fs.mkdir(path.join(root,'.test-output'),{recursive:true});
await fs.writeFile(path.join(root,'.test-output',process.argv[2]?'installed-package-verification.json':'package-verification.json'),JSON.stringify(result,null,2));
console.log(JSON.stringify(result));
