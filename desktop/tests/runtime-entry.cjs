'use strict';
const fs=require('node:fs');
const path=require('node:path');
const http=require('node:http');
const assert=require('node:assert/strict');
const {app,ipcMain}=require('electron');
const {startDesktop}=require('../src/main.cjs');
const phase=process.argv.at(-1);
const folder=path.resolve(__dirname,'../.test-output');
fs.mkdirSync(folder,{recursive:true});
app.setPath('userData',path.join(folder,'runtime-profile'));
app.setPath('logs',path.join(folder,'runtime-logs'));
const delay=ms=>new Promise(r=>setTimeout(r,ms));
async function waitFor(check,label){for(let i=0;i<150;i++){if(await check())return;await delay(100);}throw new Error('Timeout: '+label);}
const checks={};
let port;
const handler=(req,res)=>{
  if(req.url==='/api/admin/stats.csv'){
    res.writeHead(200,{'Content-Type':'text/csv','Content-Disposition':'attachment; filename=sales.csv'});res.end('\ufeff日期,金额\n2026-10-29,39.00\n');return;
  }
  const hasCookie=(req.headers.cookie||'').includes('paper-fixture=persisted');
  if(phase==='seed')res.setHeader('Set-Cookie','paper-fixture=persisted; HttpOnly; SameSite=Lax; Max-Age=600');
  res.setHeader('Content-Type','text/html; charset=utf-8');
  res.end('<!doctype html><title>Paper fixture</title><h1 id="ready">Desktop fixture</h1><p id="cookie">'+(hasCookie?'persisted':'empty')+'</p>');
};
let server=http.createServer(handler);
async function listen(){await new Promise(resolve=>server.listen(port||0,'127.0.0.1',resolve));port=server.address().port;}
(async()=>{
  if(phase==='check')port=JSON.parse(fs.readFileSync(path.join(folder,'runtime-seed.json'))).port;
  await listen();
  const result=await startDesktop(require('electron'),{testUrl:`http://127.0.0.1:${port}/`,show:false,dialog:{showSaveDialogSync:()=>path.join(folder,'sales.csv'),showMessageBoxSync:()=>0}});
  const window=result.getWindow();
  await waitFor(()=>window.webContents.getURL()===result.targetUrl,'fixture navigation');
  await waitFor(async()=>window.webContents.executeJavaScript("Boolean(document.querySelector('#ready'))"),'fixture rendering');
  const prefs=window.webContents.getLastWebPreferences();
  assert.equal(prefs.nodeIntegration,false);assert.equal(prefs.contextIsolation,true);assert.equal(prefs.sandbox,true);assert.equal(prefs.webSecurity,true);checks.sandbox=true;
  const remote=await window.webContents.executeJavaScript("({require:typeof require,bridge:typeof window.paperDesktop})");
  assert.deepEqual(remote,{require:'undefined',bridge:'undefined'});checks.remoteHasNoNativeBridge=true;
  if(phase==='check'){
    assert.equal(await window.webContents.executeJavaScript("document.querySelector('#cookie').textContent"),'persisted');checks.loginCookieSurvivesRestart=true;
  }else{
    await new Promise((resolve,reject)=>{
      result.session.once('will-download',(_event,item)=>{item.once('done',(_e,state)=>state==='completed'?resolve():reject(new Error('Download '+state)));});
      window.webContents.downloadURL(result.targetUrl+'api/admin/stats.csv');
    });
    assert.ok(fs.readFileSync(path.join(folder,'sales.csv'),'utf8').startsWith('\ufeff日期'));checks.csvDownload=true;
    await new Promise(resolve=>server.close(resolve));
    window.webContents.reload();
    await waitFor(()=>window.webContents.getURL().startsWith('file:')&&window.webContents.getURL().includes('reason='),'offline status page');
    await waitFor(async()=>window.webContents.executeJavaScript("typeof window.paperDesktop==='object'"),'local retry bridge');
    server=http.createServer(handler);await listen();
    const retried=await window.webContents.executeJavaScript('window.paperDesktop.retry()');
    assert.equal(retried.accepted,true);
    await waitFor(()=>window.webContents.getURL()===result.targetUrl,'retry returns to fixture');checks.offlineRetry=true;
    window.setBounds({x:50,y:50,width:1050,height:740});
    fs.writeFileSync(path.join(folder,'runtime-seed.json'),JSON.stringify({port}));
  }
  fs.writeFileSync(path.join(folder,'runtime-'+phase+'-result.json'),JSON.stringify({phase,passed:true,checks,versions:process.versions},null,2));
  await new Promise(resolve=>server.close(resolve));
  window.close();
})().catch(error=>{
  fs.writeFileSync(path.join(folder,'runtime-'+phase+'-result.json'),JSON.stringify({phase,passed:false,error:String(error.stack)},null,2));
  app.exit(1);
});
