const fs=require('node:fs');
const path=require('node:path');
const {FusesPlugin}=require('@electron-forge/plugin-fuses');
const {FuseVersion,FuseV1Options}=require('@electron/fuses');
const vendor=path.join(__dirname,'.cache/winstaller-vendor');
const allowedRuntime=new Set(['electron-squirrel-startup','debug','ms']);
function ignored(candidate){
  const p=candidate.replaceAll('\\','/').replace(/^\/+/, '');
  if(!p||p==='package.json'||['src','ui','assets'].some(dir=>p===dir||p.startsWith(dir+'/')))return false;
  if(p==='node_modules')return false;
  if(p.startsWith('node_modules/')){
    if(/(?:^|\/)(test|tests|__tests__|\.github|examples?|docs|coverage)(\/|$)/i.test(p))return true;
    return !allowedRuntime.has(p.slice(13).split('/')[0]);
  }
  return true;
}
module.exports={
  hooks:{preMake:async()=>{
    const original=path.join(path.dirname(require.resolve('electron-winstaller')),'../vendor');
    fs.mkdirSync(vendor,{recursive:true});
    fs.cpSync(original,vendor,{recursive:true,filter:src=>!src.endsWith('.log')&&!src.endsWith('.pdb')});
    // Squirrel's bundled resource editor cannot handle Unicode project paths.
    const rcedit=path.dirname(path.dirname(require.resolve('rcedit')));
    fs.copyFileSync(path.join(rcedit,'bin/rcedit-x64.exe'),path.join(vendor,'rcedit.exe'));
  }},
  packagerConfig:{
    asar:true,prune:false,executableName:'PaperDays',icon:path.join(__dirname,'assets/paper.ico'),
    extraResource:[path.join(__dirname,'assets/paper.ico')],
    appCopyright:'Paper & Days',
    win32metadata:{CompanyName:'Paper & Days',FileDescription:'纸间商店',ProductName:'纸间商店',InternalName:'PaperDays'},
    ignore:ignored,
  },
  makers:[{name:'@electron-forge/maker-squirrel',config:{name:'PaperDays',setupExe:'PaperDaysSetup.exe',vendorDirectory:vendor,setupIcon:path.join(__dirname,'assets/paper.ico'),authors:'Paper & Days',description:'纸间 PAPER & DAYS Windows 桌面客户端',noMsi:true}}],
  plugins:[new FusesPlugin({version:FuseVersion.V1,
    [FuseV1Options.RunAsNode]:false,[FuseV1Options.EnableCookieEncryption]:true,
    [FuseV1Options.EnableNodeOptionsEnvironmentVariable]:false,[FuseV1Options.EnableNodeCliInspectArguments]:false,
    [FuseV1Options.EnableEmbeddedAsarIntegrityValidation]:true,[FuseV1Options.OnlyLoadAppFromAsar]:true,
  })],
};
