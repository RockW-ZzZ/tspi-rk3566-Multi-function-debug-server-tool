"use strict";
const $=id=>document.getElementById(id);
let dictionary={},lang="zh";
function tr(s){
 if(lang!=="en" || !s)return s;
 if(s.startsWith("网关 "))return "Gateway "+tr(s.slice(3));
 return Object.hasOwn(dictionary,s)?dictionary[s]:s;
}
// Remember only static interface text. Never translate device names, input or raw serial data.
const translated=[];
const walk=document.createTreeWalker(document.documentElement,NodeFilter.SHOW_TEXT);
while(walk.nextNode()){
 const node=walk.currentNode,source=node.data;
 if(/[\u3400-\u9fff]/.test(source))translated.push(()=>{node.data=source.replace(source.trim(),tr(source.trim()))});
}
for(const el of document.querySelectorAll("[aria-label]")){
 const label=el.getAttribute("aria-label");
 translated.push(()=>el.setAttribute("aria-label",tr(label)));
}
function applyLanguage(next){
 if(!dictionary["语言"]||lang===(next||"zh"))return;
 lang=next==="en"?"en":"zh";
 document.documentElement.lang=lang==="en"?"en":"zh-CN";
 translated.forEach(update=>update());
 $("format").onchange();
 liveScreen.relabel();
 notice="";
 if($("fileList").textContent==="目录为空"||$("fileList").textContent==="Empty folder")$("fileList").textContent=tr("目录为空");
 msg("");
}
fetch("en.json").then(r=>r.json()).then(data=>{dictionary=data;if(last)render(last)}).catch(()=>{});
const txt=(id,v)=>$(id).textContent=v;
const badge=(id,t,ok)=>{txt(id,t);$(id).classList.toggle("off",!ok)};
function cellUnits(n,rate=false){
 if(!Number.isFinite(n)||n<0)return "—";
 const labels=["B","KiB","MiB","GiB","TiB","PiB","EiB"];
 let i=0;
 while(n>=1024&&i<labels.length-1){n/=1024;i++}
 return n.toFixed(i?2:0)+" "+labels[i]+(rate?"/s":"");
}
const units=n=>n==null?"—":n>=1073741824?(n/1073741824).toFixed(2)+" GiB":(n/1048576).toFixed(1)+" MiB";
const msg=t=>{$("feedback").hidden=!t;txt("feedback",t||"")};
const opts=(id,xs,labels={})=>{let el=$(id),prev=el.value,key=JSON.stringify([xs,labels]);if(key===el.dataset.list)return;el.replaceChildren(...xs.map(x=>new Option(labels[x]||x,x)));if(xs.includes(prev))el.value=prev;el.dataset.list=key};
const exec=(argv,root=false)=>cockpit.spawn(argv,{err:"message",superuser:root?"require":false});
async function call(...args){
 const output=JSON.parse(await exec(["/usr/local/bin/tspi-ctl",...args]));
 if(output.error)throw Error(tr(output.error));return output
}
let last,started=false,enabled=false,locking=false,updating=false,notice="";
let zoneSent=false,stampAt=0;
function localZone(){return Intl.DateTimeFormat().resolvedOptions().timeZone}
async function syncZone(){
 const zone=localZone();
 if(!zone||zone===last.timezone)return;
 try{await call("timezone",zone)}catch(e){msg(e.message)}
}
$("syncZone").onclick=syncZone;
function showTime(){
 if(!last||!last.epoch||performance.now()-stampAt>6000)return;
 const d=last;
 const utc=Number(d.utc_offset.slice(0,3))*60+(d.utc_offset[0]==="-"?-1:1)*Number(d.utc_offset.slice(3));
 const clock=new Date(1000*d.epoch+performance.now()-stampAt+utc*60000).toISOString().slice(0,19).replace("T"," ");
 txt("stamp",clock.slice(-8)+tr(" · 每 3 秒刷新"));
 txt("wallTime",clock+" · "+d.timezone+" · "+(d.busy==="timesync"?tr("正在校时"):d.synced?tr("已同步"):tr("等待同步")));
}
setInterval(showTime,250);
function render(d){
 last=d;stampAt=performance.now();
 if(!zoneSent&&!d.busy&&location.hostname==="192.168.7.2"){zoneSent=true;syncZone()}
 applyLanguage(d.language);
 const s=d.serial,t=d.tf,m=d.cell,n=d.link||d.net,card=t.state!=="missing";
 $("led").className="ok";txt("health",tr("共享后台在线"));txt("stamp",d.clock+tr(" · 每 3 秒刷新"));
 txt("identity","TaiShan Pi  /  "+d.host);
 txt("ram",units(d.avail));txt("root",units(d.root_free));txt("uptime",tr("总内存 ")+units(d.ram));
 const u=d.otg,k=d.card;
 txt("tf",card?units(t.free):tr("未挂载"));txt("tfText",card?t.fs+tr(" · 共 ")+units(t.total)+(t.state==="readonly"?tr(" · 只读"):" · /data"):k.device?tr("在「数据文件」中挂载"):tr("等待 TF 卡"));
 const states={off:tr("已关闭"),starting:tr("启动中"),failed:tr("启动失败"),unplugged:tr("等待接线"),waiting:tr("等待 DHCP"),connected:tr("已连接")};
 badge("usbState",states[u.state]||tr("读取中"),u.state==="connected");
 txt("usbIP",u.address||"—");txt("pcIP",u.peer||"—");
 txt("usbSSH",u.address?"ssh nas@"+u.address:tr("等待分配地址"));
 showTime();
 txt("sharePath",card?"\\\\"+(u.peer?u.address:n.address||u.address||"tspi-terminal.local")+"\\TF":tr("请先挂载 TF 卡"));
 txt("verified",d.busy==="verify"?tr("校验中，请稍候"):d.update.version?(d.update.backup||d.update.version)+" · "+d.update.sha256.slice(0,16):tr("未校验"));
 $("verifyImage").disabled=!card||!!d.busy;
 txt("usbHint",u.mode.toUpperCase()+tr(" · 使用 Type-C 数据线直连电脑"));
 $("usbOff").hidden=!u.enabled;$("rndis").hidden=$("ncm").hidden=u.enabled;
 for(const id of ["usbOff","rndis","ncm"])$(id).disabled=!!d.busy;
 txt("sdDev",k.device?[k.device,k.fs||tr("未格式化"),units(k.size)].join(" · "):"—");
 txt("sdCID",k.suffix||"—");
 txt("sdHint",d.busy==="format"?tr("正在格式化，请勿断电或拔卡"):s.log?tr("请先停止串口记录再格式化"):k.status==="blocked"?tr("卡片被占用或分区不受支持"):card?tr("已挂载至 /data"):k.mount?tr("点击一键挂载以启用本卡"):k.format?tr("未检测到可挂载的文件系统"):tr("等待可用的单分区 TF 卡"));
 $("mountCard").disabled=!!d.busy||!k.mount||card;
 $("eraseCard").disabled=!!d.busy||!k.format||s.log;
 for(const [id,v] of [["ram",d.avail/d.ram],["root",d.root_free/d.root_total],["tf",t.free/t.total]])$(id+"Meter").value=v||0;
 txt("core",tr("运行中"));badge("network",n.up?tr("已连接"):tr("未连接"),n.up);txt("addr",(n.name||"ETH")+" · "+(n.address||tr("暂无地址"))+" · "+(n.speed?n.speed+" Mbps":"—"));
 txt("gateway",n.gateway||"—");renderTests(d);
 $("syncZone").disabled=$("syncNow").disabled=!!d.busy;
 txt("syncNow",d.busy==="timesync"?tr("正在校时"):tr("立即校时"));
 $("ping").disabled=$("speed").disabled=!n.up||!n.address||!!d.busy;
 badge("modem",!m.present?tr("未检测到"):m.online?tr("已连接"):tr("待机"),m.present);
 txt("signal",m.signal==null?"—":m.signal+"%");txt("usage",cellUnits(m.bytes));
 txt("cellInterface",m.interface||"—");
 txt("cellRx",cellUnits(m.rx_bytes));txt("cellTx",cellUnits(m.tx_bytes));
 txt("cellRxRate",cellUnits(m.rx_bps,true));txt("cellTxRate",cellUnits(m.tx_bps,true));
 txt("dial",m.online?tr("断开 4G"):tr("手动连接"));$("dial").disabled=!m.present||!!d.busy;
 badge("host",d.host,true);txt("kernel","Linux "+d.kernel);
 txt("load",d.load.toFixed(2));txt("elapsed",Math.floor(d.uptime/3600)+tr(" 小时 ")+Math.floor(d.uptime/60%60)+tr(" 分钟"));
 opts("ports",s.port?[s.port]:d.ports.length?d.ports:[tr("无可用串口")],d.labels);
 $("ports").disabled=$("baud").disabled=!!s.port;
 if(s.port)$("baud").value=s.baud;
 badge("serialState",d.labels[s.port]||s.port||tr("未连接"),!!s.port);txt("open",s.port?tr("关闭串口"):tr("打开串口"));$("open").disabled=!s.port&&!d.ports.length;
 txt("record",s.log?tr("停止记录"):tr("记录到 TF"));$("record").disabled=!s.port||(!t.log_ok&&!s.log);
 $("send").disabled=!s.port;
 let log=s.lines.join("\n")||tr("等待接收数据…");if($("monitor").textContent!==log){txt("monitor",log);$("monitor").scrollTop=$("monitor").scrollHeight}
 txt("counts","RX "+s.rx+" B   /   TX "+s.tx+" B    ·    "+(s.log?tr("正在写入 /data/logs"):tr("日志未开启")));
 if(typeof modbusView!=="undefined")modbusView.render(d);
 badge("diskStatus",card?t.state==="readonly"?tr("只读"):tr("已挂载"):tr("未挂载"),card);
 $("reload").disabled=!card;if(!card)txt("fileList",tr("等待数据盘接入"));
 if(d.notice!==notice){notice=d.notice;msg(tr(notice))}
}
async function refresh(){
 if(updating||locking)return;updating=true;
 try{
  render(await call("status"));
  const states=await exec(["systemctl","show","tspi-panel.service","--property=ActiveState,UnitFileState"]);
  started=states.includes("ActiveState=active");enabled=states.includes("UnitFileState=enabled");
  badge("panel",started?tr("运行中"):states.includes("ActiveState=failed")?tr("启动失败"):tr("已停止"),started);
  txt("boot",enabled?tr("已开启"):tr("已关闭"));txt("display",started?tr("停止界面"):tr("启动界面"));txt("enable",enabled?tr("关掉自启"):tr("开启自启"));
 }catch(e){$("led").className="";txt("health",tr("状态读取失败"));txt("core",tr("待确认"));msg(e.message)}
 finally{updating=false}
}
function bind(id,fn){$(id).onclick=async()=>{
 // A background status read must not discard an explicit click. The broker checks busy state.
 if(locking||!last)return;
 locking=true;let error;
 try{await fn()}catch(e){error=e.message||tr("操作未完成")}finally{locking=false;await refresh();if(error)msg(error)}
}}
bind("syncNow",()=>call("timesync"));

bind("usbOff",async()=>{
 if(confirm(tr("关闭 OTG 会断开虚拟键鼠和经 USB 建立的 SSH、网页连接。可从触屏重新开启，也可在下次开机自动恢复。确定关闭？")))await call("otg","off")
});
for(const mode of ["rndis","ncm"])bind(mode,()=>call("otg",mode));
bind("mountCard",()=>call("mount",last.card.token));
bind("verifyImage",()=>call("verify"));
bind("eraseCard",async()=>{
 const k=last.card;
 if(!k.format||!k.token||!k.suffix)return;
 const code=k.suffix.slice(-4);
 const answer=prompt(tr("确认清除 TF 卡分区 ")+k.device+(lang==="en"?" (":"（")+units(k.size)+tr("，卡号末 8 位 ")+k.suffix+tr("）上的全部数据并格式化为 exFAT？此操作无法撤销。\n请先备份，再输入卡号末 4 位确认。"));
 if(answer===null)return;
 if(answer.trim().toLowerCase()!==code.toLowerCase())throw Error(tr("卡号不符，已取消格式化"));
 await call("format",k.token,"ERASE")
});
bind("dial",async()=>{const on=last.cell.online;if(on||confirm(tr("确定通过 EC20 拨号？连接后可能产生流量费用。")))await call(on?"down":"up","EC20")});
bind("open",()=>last.serial.port?call("close"):call("open",$("ports").value,$("baud").value));
bind("record",()=>call("log",last.serial.log?"off":"on"));
bind("send",async()=>{await call($("format").value,$("message").value);$("message").value=""});
bind("display",()=>exec(["systemctl",started?"stop":"start","tspi-panel.service"],true));
bind("enable",()=>exec(["systemctl",enabled?"disable":"enable","tspi-panel.service"],true));
bind("reload",async()=>{
 const d=await call("files",$("folders").value);
 const list=$("fileList");list.replaceChildren();
 if(!d.files.length)list.textContent=tr("目录为空");
 for(const f of d.files){
 const line=document.createElement('div');line.className='line';
 const title=document.createElement('span'),size=document.createElement('strong');title.textContent=f.name;size.textContent=f.size<1048576?f.size+" B":units(f.size);line.append(title,size);list.append(line)}
});
for(const [id,path] of Object.entries({terminal:"/system/terminal",services:"/system/services",logs:"/system/logs",settings:"/network",storage:"/storage"}))$(id).onclick=()=>cockpit.jump(path);
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{
 document.querySelectorAll("nav button").forEach(t=>{t.classList.toggle('active',t===b);$(t.dataset.tab).hidden=b!==t});
 liveScreen.sync();syncMesh();modbusView.sync();agentView.sync()
});
opts("folders",["img-update","logs","reports","captures","scripts","downloads","projects","database","backup"]);
opts("baud",["9600","19200","38400","57600","115200","230400","460800","921600","1500000"]);$("baud").value="115200";
$("format").value="hex";$("message").placeholder=tr("HEX · 例如 01 03 00 FF");
$("format").onchange=()=>{$("message").placeholder=$("format").value==="hex"?tr("HEX · 例如 01 03 00 FF"):tr("输入发送内容")};
$("refresh").onclick=refresh;refresh();setInterval(refresh,3000)
