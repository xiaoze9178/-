import fs from 'node:fs/promises';
import path from 'node:path';
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../',import.meta.url));
const electron=path.join(root,'node_modules/electron/dist/electron.exe');
for(const phase of ['seed','check']){
  const env={...process.env};delete env.ELECTRON_RUN_AS_NODE;delete env.NODE_OPTIONS;
  const code=await new Promise((resolve,reject)=>{
    const child=spawn(electron,[path.join(root,'tests/runtime-entry.cjs'),phase],{cwd:root,env,stdio:'inherit',windowsHide:true});
    const timeout=setTimeout(()=>{child.kill();reject(new Error('Runtime test timed out'));},60000);
    child.on('error',reject);child.on('exit',code=>{clearTimeout(timeout);resolve(code);});
  });
  const result=JSON.parse(await fs.readFile(path.join(root,'.test-output/runtime-'+phase+'-result.json'),'utf8'));
  console.log(JSON.stringify({phase,exitCode:code,...result}));
  if(code!==0||!result.passed)process.exit(1);
}
