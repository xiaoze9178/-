'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const {createPolicy,FIXED_CLOUD_URL,APP_USER_MODEL_ID,SESSION_PARTITION,sanitizeDownloadName,restoreBounds,classifyLoadError}=require('../src/policy.cjs');
const policy=createPolicy({packaged:true});
test('packaged client is pinned to production and isolated from CarLog',()=>{
  assert.equal(policy.targetUrl,'https://paper.xiaozecarlog.cn/');
  assert.throws(()=>createPolicy({packaged:true,testUrl:'http://127.0.0.1:12345'}));
  assert.equal(APP_USER_MODEL_ID,'com.squirrel.PaperDays.PaperDays');
  assert.equal(SESSION_PARTITION,'persist:paper-days-cloud');
});
test('origin checks reject spoofed hosts, credentials, insecure protocols and alternate ports',()=>{
  for(const url of ['http://paper.xiaozecarlog.cn','https://paper.xiaozecarlog.cn.evil.test','https://evil.test/?next='+FIXED_CLOUD_URL,'https://user@paper.xiaozecarlog.cn','https://paper.xiaozecarlog.cn:1234','file:///C:/Windows/win.ini','javascript:alert(1)','data:text/html,hello'])assert.equal(policy.isAllowedNavigation(url),false,url);
  assert.equal(policy.isAllowedNavigation(FIXED_CLOUD_URL+'#/orders'),true);
  assert.equal(policy.isAllowedRequest(FIXED_CLOUD_URL,'subFrame'),false);
});
test('development overrides remain limited to explicit loopback fixtures',()=>{
  assert.equal(createPolicy({testUrl:'http://127.0.0.1:12345/'}).origin,'http://127.0.0.1:12345');
  for(const value of ['https://evil.test','http://localhost','http://127.0.0.1.evil.test:12345','http://user:pass@localhost:12345'])assert.throws(()=>createPolicy({testUrl:value}));
});
test('status bridge admits only exact local page and valid nonduplicate parameters',()=>{
  const url=pathToFileURL(path.resolve(__dirname,'../ui/status.html')).href;
  assert.equal(policy.isStatusPage(url+'?reason=offline&network=public'),true);
  for(const suffix of ['?reason=evil','?reason=load&reason=offline','?next=https://evil.test','#hash'])assert.equal(policy.isStatusPage(url+suffix),false);
  assert.equal(policy.isStatusPage(url.replace('/ui/','/other/')),false);
  assert.equal(policy.isStatusPage(FIXED_CLOUD_URL+'ui/status.html'),false);
  assert.equal(policy.isAllowedRequest(pathToFileURL('C:/Windows/win.ini').href,'image'),false);
});
test('external links are restricted to the existing ICP destination',()=>{
  assert.equal(policy.isExternalLink('https://beian.miit.gov.cn/'),true);
  for(const value of ['https://beian.miit.gov.cn.evil.test','http://beian.miit.gov.cn','https://user@beian.miit.gov.cn','ms-settings:','file:///C:/bad.exe'])assert.equal(policy.isExternalLink(value),false);
});
test('downloads require production initiator, CSV extension and approved URL chain',()=>{
  const good={urlChain:[FIXED_CLOUD_URL+'api/admin/stats.csv?start=2026-10-01'],filename:'sales.csv',webContentsUrl:FIXED_CLOUD_URL,initiatorOrigin:policy.origin};
  assert.equal(policy.isTrustedDownload(good),true);
  for(const patch of [{filename:'bad.exe'},{urlChain:[FIXED_CLOUD_URL+'bad.exe']},{urlChain:[FIXED_CLOUD_URL+'api/admin/stats.csv','https://evil.test/a.csv']},{initiatorOrigin:'https://evil.test'},{webContentsUrl:'file:///C:/evil.html'}])assert.equal(policy.isTrustedDownload({...good,...patch}),false);
  assert.equal(sanitizeDownloadName('../../sales.csv'),'sales.csv');
  assert.equal(sanitizeDownloadName('CON.csv'),'PaperDays-CON.csv');
  assert.equal(sanitizeDownloadName('payload.exe'),null);
});
test('window placement recovers from removed monitors and fits small screens',()=>{
  const result=restoreBounds({bounds:{x:5000,y:5000,width:2000,height:2000}},[{workArea:{x:0,y:0,width:800,height:600}}]);
  assert.deepEqual(result,{x:0,y:0,width:800,height:600,maximized:false});
  const second=restoreBounds({bounds:{x:-1100,y:10,width:900,height:650},maximized:true},[{x:0,y:0,width:1920,height:1080},{x:-1280,y:0,width:1280,height:800}]);
  assert.equal(second.x,-1100);assert.equal(second.maximized,true);
});
test('TLS failures stay distinct from network or service failures',()=>{
  assert.equal(classifyLoadError(-202,'net::ERR_CERT_AUTHORITY_INVALID'),'tls');
  assert.equal(classifyLoadError(-106,'net::ERR_INTERNET_DISCONNECTED'),'offline');
  assert.equal(classifyLoadError(-102,'net::ERR_CONNECTION_REFUSED'),'load');
});
