'use strict';
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const {restoreBounds,classifyLoadError}=require('./window-state.cjs');
const FIXED_CLOUD_URL='https://paper.xiaozecarlog.cn/';
const APP_USER_MODEL_ID='com.squirrel.PaperDays.PaperDays';
const SESSION_PARTITION='persist:paper-days-cloud';
const RETRY_CHANNEL='paper-cloud:retry';
const STATUS_REASONS=['loading','offline','tls','load'];
function parsed(value){try{return new URL(value);}catch{return null;}}
function createPolicy({testUrl,packaged=false,statusPagePath}={}){
  if(packaged&&testUrl!==undefined)throw new Error('Packaged endpoint cannot be overridden');
  let targetUrl=FIXED_CLOUD_URL;
  if(testUrl!==undefined){
    const candidate=parsed(testUrl);
    if(!candidate||candidate.protocol!=='http:'||!['127.0.0.1','localhost'].includes(candidate.hostname)||!candidate.port||candidate.username||candidate.password)
      throw new Error('Tests require an explicit loopback HTTP fixture');
    targetUrl=candidate.href;
  }
  const origin=new URL(targetUrl).origin;
  const statusURL=pathToFileURL(path.resolve(statusPagePath||path.join(__dirname,'../ui/status.html')));
  const localAssets=new Set([statusURL.href,new URL('./status.css',statusURL).href,new URL('./status.js',statusURL).href,new URL('../assets/paper.png',statusURL).href]);
  const isTrustedRemote=value=>{const u=parsed(value);return !!(u&&u.origin===origin&&!u.username&&!u.password);};
  const isTrustedBlob=value=>{const u=parsed(value);return !!(u&&u.protocol==='blob:'&&u.origin===origin);};
  const isStatusPage=value=>{
    const u=parsed(value);
    if(!u||u.protocol!=='file:'||u.host!==statusURL.host||u.pathname!==statusURL.pathname||u.hash)return false;
    const entries=[...u.searchParams];
    return new Set(entries.map(([k])=>k)).size===entries.length&&entries.every(([k,v])=>(k==='reason'&&STATUS_REASONS.includes(v))||(k==='network'&&v==='public'));
  };
  const isAllowedRequest=(value,type='')=>{
    if(type==='subFrame')return false;
    if(isTrustedRemote(value)||isTrustedBlob(value))return true;
    const u=parsed(value);
    if(!u||u.protocol!=='file:')return false;
    u.search='';
    return !u.hash&&localAssets.has(u.href);
  };
  const isExternalLink=value=>{
    const u=parsed(value);
    return !!(u&&u.origin==='https://beian.miit.gov.cn'&&!u.username&&!u.password);
  };
  const isTrustedDownload=({urlChain,filename,webContentsUrl,initiatorOrigin}={})=>{
    if(!isTrustedRemote(webContentsUrl)||!sanitizeDownloadName(filename)||!Array.isArray(urlChain)||!urlChain.length)return false;
    if(initiatorOrigin&&initiatorOrigin!==origin)return false;
    return urlChain.every(value=>{
      if(isTrustedBlob(value))return true;
      const u=parsed(value);
      return isTrustedRemote(value)&&u.pathname==='/api/admin/stats.csv';
    });
  };
  return Object.freeze({targetUrl,origin,channel:'public',isTrustedRemote,isTrustedBlob,isStatusPage,isAllowedRequest,isAllowedNavigation:isTrustedRemote,isExternalLink,isTrustedDownload});
}
function sanitizeDownloadName(value){
  let name=String(value||'').replaceAll('\\','/').split('/').pop().replace(/[<>:"/\\|?*\x00-\x1f]/g,'_').replace(/[. ]+$/g,'');
  if(!/\.csv$/i.test(name))return null;
  name=name.slice(0,-4).slice(0,140)+'.csv';
  if(/^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)/i.test(name))name='PaperDays-'+name;
  return name;
}
module.exports={FIXED_CLOUD_URL,APP_USER_MODEL_ID,SESSION_PARTITION,RETRY_CHANNEL,createPolicy,restoreBounds,classifyLoadError,sanitizeDownloadName};
