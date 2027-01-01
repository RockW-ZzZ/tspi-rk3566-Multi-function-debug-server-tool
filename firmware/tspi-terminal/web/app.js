"use strict";
const $=id=>document.getElementById(id);
const txt=(id,v)=>$(id).textContent=v;
const badge=(id,t,ok)=>{txt(id,t);$(id).classList.toggle("off",!ok)};
const units=n=>n==null?"—":n>=1073741824?(n/1073741824).toFixed(2)+" GiB":(n/1048576).toFixed(1)+" MiB";
const msg=t=>{$("feedback").hidden=!t;txt("feedback",t||"")};
const opts=(id,xs,labels={})=>{let el=$(id),prev=el.value,key=JSON.stringify([xs,labels]);if(key===el.dataset.list)return;el.replaceChildren(...xs.map(x=>new Option(labels[x]||x,x)));if(xs.includes(prev))el.value=prev;el.dataset.list=key};
const exec=(argv,root=false)=>cockpit.spawn(argv,{err:"message",superuser:root?"require":false});
async function call(...args){
 const output=JSON.parse(await exec(["/usr/local/bin/tspi-ctl",...args]));
 if(output.error)throw Error(output.error);return output
}
let last,started=false,enabled=false,locking=false,updating=false,notice="";
function render(d){
 last=d;
 const s=d.serial,t=d.tf,m=d.cell,n=d.net,card=t.state!=="missing";
 $("led").className="ok";txt("health","共享后台在线");txt("stamp",d.clock+" · 每 3 秒刷新");
 txt("identity","TaiShan Pi  /  "+d.host);
 txt("ram",units(d.avail));txt("root",units(d.root_free));txt("uptime","总内存 "+units(d.ram));
 const u=d.otg,k=d.card;
 txt("tf",card?units(t.free):"未挂载");txt("tfText",card?t.fs+" · 共 "+units(t.total)+(t.state==="readonly"?" · 只读":" · /data"):k.device?"在「数据文件」中挂载":"等待 TF 卡");
 const states={off:"已关闭",starting:"启动中",failed:"启动失败",unplugged:"等待接线",waiting:"等待 DHCP",connected:"已连接"};
 badge("usbState",states[u.state]||"读取中",u.state==="connected");
 txt("usbIP",u.address||"—");txt("pcIP",u.peer||"—");
 txt("usbSSH",u.address?"ssh nas@"+u.address:"等待分配地址");
 txt("wallTime",d.date+" "+d.clock+" · "+(d.synced?"已同步":"等待同步"));
 txt("sharePath",card?"\\\\"+(u.peer?u.address:n.address||u.address||"tspi-terminal.local")+"\\TF":"请先挂载 TF 卡");
 txt("verified",d.busy==="verify"?"校验中，请稍候":d.update.version?d.update.version+" · "+d.update.sha256.slice(0,16):"未校验");
 $("verifyImage").disabled=!card||!!d.busy;
 txt("usbHint",u.mode.toUpperCase()+" · 使用 Type-C 数据线直连电脑");
 $("usbOff").hidden=!u.enabled;$("rndis").hidden=$("ncm").hidden=u.enabled;
 for(const id of ["usbOff","rndis","ncm"])$(id).disabled=!!d.busy;
 txt("sdDev",k.device?[k.device,k.fs||"未格式化",units(k.size)].join(" · "):"—");
 txt("sdCID",k.suffix||"—");
 txt("sdHint",d.busy==="format"?"正在格式化，请勿断电或拔卡":s.log?"请先停止串口记录再格式化":k.status==="blocked"?"卡片被占用或分区不受支持":card?"已挂载至 /data":k.mount?"点击一键挂载以启用本卡":k.format?"未检测到可挂载的文件系统":"等待可用的单分区 TF 卡");
 $("mountCard").disabled=!!d.busy||!k.mount||card;
 $("eraseCard").disabled=!!d.busy||!k.format||s.log;
 for(const [id,v] of [["ram",d.avail/d.ram],["root",d.root_free/d.root_total],["tf",t.free/t.total]])$(id+"Meter").value=v||0;
 txt("core","运行中");badge("network",n.up?"已连接":"未连接",n.up);txt("addr",(n.name||"ETH")+" · "+(n.address||"暂无地址")+" · "+(n.speed?n.speed+" Mbps":"—"));
 txt("gateway",n.gateway||"—");txt("latency",d.ping||"未测试");
 $("ping").disabled=!n.gateway||!!d.busy;
 badge("modem",!m.present?"未检测到":m.online?"已连接":"待机",m.present);
 txt("signal",m.signal==null?"—":m.signal+"%");txt("usage",units(m.bytes));
 txt("dial",m.online?"断开 4G":"手动连接");$("dial").disabled=!m.present||!!d.busy;
 badge("host",d.host,true);txt("kernel","Linux "+d.kernel);
 txt("load",d.load.toFixed(2));txt("elapsed",Math.floor(d.uptime/3600)+" 小时 "+Math.floor(d.uptime/60%60)+" 分钟");
 opts("ports",s.port?[s.port]:d.ports.length?d.ports:["无可用串口"],d.labels);
 $("ports").disabled=$("baud").disabled=!!s.port;
 if(s.port)$("baud").value=s.baud;
 badge("serialState",d.labels[s.port]||s.port||"未连接",!!s.port);txt("open",s.port?"关闭串口":"打开串口");$("open").disabled=!s.port&&!d.ports.length;
 txt("record",s.log?"停止记录":"记录到 TF");$("record").disabled=!s.port||(!t.log_ok&&!s.log);
 $("send").disabled=!s.port;
 let log=s.lines.join("\n")||"等待接收数据…";if($("monitor").textContent!==log){txt("monitor",log);$("monitor").scrollTop=$("monitor").scrollHeight}
 txt("counts","RX "+s.rx+" B   /   TX "+s.tx+" B    ·    "+(s.log?"正在写入 /data/logs":"日志未开启"));
 badge("diskStatus",card?t.state==="readonly"?"只读":"已挂载":"未挂载",card);
 $("reload").disabled=!card;if(!card)txt("fileList","等待数据盘接入");
 if(d.notice!==notice){notice=d.notice;msg(notice)}
}
async function refresh(){
 if(updating||locking)return;updating=true;
 try{
  render(await call("status"));
  const states=await exec(["systemctl","show","tspi-panel.service","--property=ActiveState,UnitFileState"]);
  started=states.includes("ActiveState=active");enabled=states.includes("UnitFileState=enabled");
  badge("panel",started?"运行中":states.includes("ActiveState=failed")?"启动失败":"已停止",started);
  txt("boot",enabled?"已开启":"已关闭");txt("display",started?"停止界面":"启动界面");txt("enable",enabled?"关掉自启":"开启自启");
 }catch(e){$("led").className="";txt("health","状态读取失败");txt("core","待确认");msg(e.message)}
 finally{updating=false}
}
function bind(id,fn){$(id).onclick=async()=>{
 if(locking||updating||!last)return;
 locking=true;let error;
 try{await fn()}catch(e){error=e.message||"操作未完成"}finally{locking=false;await refresh();if(error)msg(error)}
}}
bind("ping",()=>call("ping"));
bind("usbOff",async()=>{
 if(confirm("关闭 OTG 会断开经 USB 建立的 SSH 和网页连接。可从触屏重新开启，也可在下次开机自动恢复。确定关闭？"))await call("otg","off")
});
for(const mode of ["rndis","ncm"])bind(mode,()=>call("otg",mode));
bind("mountCard",()=>call("mount",last.card.token));
bind("verifyImage",()=>call("verify"));
bind("eraseCard",async()=>{
 const k=last.card;
 if(!k.format||!k.token||!k.suffix)return;
 const code=k.suffix.slice(-4);
 const answer=prompt("确认清除 TF 卡分区 "+k.device+"（"+units(k.size)+"，卡号末 8 位 "+k.suffix+"）上的全部数据并格式化为 exFAT？此操作无法撤销。\n请先备份，再输入卡号末 4 位确认。");
 if(answer===null)return;
 if(answer.trim().toLowerCase()!==code.toLowerCase())throw Error("卡号不符，已取消格式化");
 await call("format",k.token,"ERASE")
});
bind("dial",async()=>{const on=last.cell.online;if(on||confirm("确定通过 EC20 拨号？连接后可能产生流量费用。"))await call(on?"down":"up","EC20")});
bind("open",()=>last.serial.port?call("close"):call("open",$("ports").value,$("baud").value));
bind("record",()=>call("log",last.serial.log?"off":"on"));
bind("send",async()=>{await call($("format").value,$("message").value);$("message").value=""});
bind("display",()=>exec(["systemctl",started?"stop":"start","tspi-panel.service"],true));
bind("enable",()=>exec(["systemctl",enabled?"disable":"enable","tspi-panel.service"],true));
bind("reload",async()=>{
 const d=await call("files",$("folders").value);
 const list=$("fileList");list.replaceChildren();
 if(!d.files.length)list.textContent="目录为空";
 for(const f of d.files){
 const line=document.createElement('div');line.className='line';
 const title=document.createElement('span'),size=document.createElement('strong');title.textContent=f.name;size.textContent=f.size<1048576?f.size+" B":units(f.size);line.append(title,size);list.append(line)}
});
for(const [id,path] of Object.entries({terminal:"/system/terminal",services:"/system/services",logs:"/system/logs",settings:"/network",storage:"/storage"}))$(id).onclick=()=>cockpit.jump(path);
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{
 document.querySelectorAll("nav button").forEach(t=>{t.classList.toggle('active',t===b);$(t.dataset.tab).hidden=b!==t})
});
opts("folders",["firmware","logs","reports","captures","scripts","downloads","projects","database","backup"]);
opts("baud",["9600","19200","38400","57600","115200","230400","460800","921600","1500000"]);$("baud").value="115200";
$("format").value="hex";$("message").placeholder="HEX · 例如 01 03 00 FF";
$("format").onchange=()=>{$("message").placeholder=$("format").value==="hex"?"HEX · 例如 01 03 00 FF":"输入发送内容"};
$("refresh").onclick=refresh;refresh();setInterval(refresh,3000)
