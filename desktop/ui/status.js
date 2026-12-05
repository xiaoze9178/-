'use strict';
const reason=new URLSearchParams(location.search).get('reason');
const messages={
  loading:['正在打开纸间','正在连接商店，请稍候。'],
  offline:['网络连接中断','请检查网络，恢复连接后再试。'],
  tls:['安全连接暂不可用','站点证书暂时未能通过验证，请稍后重试。'],
  load:['商店暂时无法打开','请稍后重新连接。'],
};
const current=Object.hasOwn(messages,reason)?reason:'load';
document.querySelector('#heading').textContent=messages[current][0];
document.querySelector('#message').textContent=messages[current][1];
const retry=document.querySelector('#retry');
retry.hidden=current==='loading';
document.querySelector('#hint').textContent=current==='loading'?'paper.xiaozecarlog.cn':'paper.xiaozecarlog.cn · 按 F5 也可重连';
retry.addEventListener('click',async()=>{
  retry.disabled=true;
  try{const result=await window.paperDesktop.retry();if(!result?.accepted)retry.disabled=false;}
  catch{retry.disabled=false;}
});
