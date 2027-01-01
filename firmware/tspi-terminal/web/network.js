"use strict";
function renderTests(d){
 const p=d.probe||{},s=d.throughput||{};
 const detail=x=>[x.device,x.target||x.server,x.ip,tr(x.phase||"未测试")].filter(Boolean).join(" · ");
 txt("pingInfo",detail(p));txt("speedInfo",detail(s));
 txt("latency",[p.min,p.avg,p.max].map(v=>v||"—").join(" / "));
 txt("jitter",p.mdev||"—");txt("loss",(p.received||"—")+" · "+(p.loss||"—"));
 txt("netDown",s.down||"—");txt("netUp",s.up||"—");
}
for(const op of ["ping","speed"]){
 const select=$(op+"Target"),host=$(op+"Host");
 select.onchange=()=>{host.hidden=!["custom","lan"].includes(select.value)};
 bind(op,async()=>{
  if(!host.hidden&&!host.value.trim())throw Error(tr("请检查 IP 或域名"));
  if(op==="speed"&&host.hidden)return call("speed");
  return call(op,host.hidden?select.value:host.value.trim());
 });
}
$("wifiMirror").onclick=()=>document.querySelector('[data-tab="screenView"]').click();
$("meshOpen").onclick=()=>document.querySelector('[data-tab="meshView"]').click();
const meshButtons=["meshConnect","meshAccessBtn","meshDown","meshLogout"];
let meshBusy=false,allowRemote=false,meshTimer;
function clearLink(){
 $("meshAuth").hidden=true;
 $("meshAuth").removeAttribute("href");
}
function showMesh(d){
 const states={Running:"已连接",NeedsLogin:"待登录",NeedsMachineAuth:"等待管理员批准",Starting:"正在连接",Stopped:"已断开",Off:"已关闭"};
 const up=d.state==="Running",off=d.state==="Off";
 allowRemote=d.access==="allow";
 badge("meshStatus",tr(states[d.state]||"读取中"),up);
 txt("meshNotice",tr(d.notice||"登录后可加入异地网络"));
 txt("meshIp",d.ip||"—");txt("meshName",d.name||"—");txt("meshVersion",d.version||"—");
 txt("meshPeers",up?d.online+" / "+d.peers:"—");
 txt("meshAccess",up?tr(allowRemote?"已开启":"已关闭"):"—");
 txt("meshAccessBtn",tr(allowRemote?"阻止异地访问":"允许异地访问本机"));
 $("meshConnect").disabled=!d.state||up||!!d.url||d.notice==="处理中";
 $("meshDown").disabled=!d.state||off;
 $("meshLogout").disabled=!(up||d.state==="Stopped"||d.state==="NeedsMachineAuth");
 $("meshAccessBtn").disabled=!up||d.access==="unknown";
 clearLink();
 if(/^https:\/\/login\.tailscale\.com\/a\/[a-zA-Z0-9_-]{5,128}$/.test(d.url)){
  $("meshAuth").href=d.url;$("meshAuth").hidden=false;
 }
}
async function syncMesh(action="status"){
 clearTimeout(meshTimer);
 if($("meshView").hidden){clearLink();return}
 if(meshBusy)return;
 meshBusy=true;
 try{
  if(action!=="status"){
   clearLink();meshButtons.forEach(b=>$(b).disabled=true);
  }
  const data=JSON.parse(await exec(["/usr/bin/python3","-I","-B","/usr/local/libexec/tspi/tailnet.py",action],true));
  if(!$("meshView").hidden)showMesh(data);
 }catch(e){
  clearLink();meshButtons.forEach(b=>$(b).disabled=true);
  badge("meshStatus",tr("待确认"),false);
  txt("meshNotice",tr("请在 Cockpit 顶栏切换到管理员权限。"));
  return;
 }finally{meshBusy=false}
 if(!$("meshView").hidden)meshTimer=setTimeout(()=>syncMesh(),action==="status"?2500:750);
}
$("meshReload").onclick=()=>syncMesh();
$("meshConnect").onclick=()=>syncMesh("connect");
$("meshDown").onclick=()=>{if(confirm(tr("关闭 Tailscale 将断开远程会话，确定继续？")))syncMesh("down")};
$("meshLogout").onclick=()=>{if(confirm(tr("退出后需要重新授权，确定继续？")))syncMesh("logout")};
$("meshAccessBtn").onclick=()=>{
 if(allowRemote||confirm(tr("允许异地访问前请修改出厂密码并限制访问规则。确定开启？")))syncMesh(allowRemote?"block":"allow");
};
