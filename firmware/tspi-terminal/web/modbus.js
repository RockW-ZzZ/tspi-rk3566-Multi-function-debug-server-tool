"use strict";
const modbusView=(()=>{
 const kinds=["uint16","int16","uint32","int32","float","long","double"];
 const widths=[1,1,2,2,2,4,4];
 const orders={1:["AB","BA"],2:["ABCD","BADC","CDAB","DCBA"],4:["ABCDEFGH","BADCFEHG","GHEFCDAB","HGFEDCBA"]};
 const states={idle:"就绪",ok:"操作成功",listening:"从机运行中",waiting:"等待响应",timeout:"响应超时",
  port:"串口不可用或被占用",crc:"CRC 校验失败",unit:"设备地址错误",address:"寄存器地址越界",
  quantity:"寄存器数量错误",echo:"写入回显不符",function:"功能码错误",alignment:"数量与类型不匹配",
  value:"数值越界或无效",mismatch:"数值个数与数量不符",length:"帧长度错误",broadcast:"广播已发送",
  stopped:"从机已停止",stopping:"正在停止",invalid:"输入格式错误",occupied:"串口不可用或被占用",
  confirm:"请重新确认写入",order:"输入格式错误",type:"输入格式错误"};
 let mode="master",timer=null,revision=0,session={},running=false,monitor=false,confirmJob=null;
 const slave=()=>mode==="slave",parser=()=>mode==="parse",fc=()=>Number($("mbFc").value);
 const width=()=>widths[kinds.indexOf($("mbType").value)]||1;
 const writing=()=>mode==="master"&&fc()>=6;
 const stopped=()=>slave()&&session.active;
 function cancel(){
  $("mbConfirm").hidden=true;
  confirmJob=null;
 }
 function config(){
  const single=fc()===6&&!parser();
  opts("mbType",single?kinds.slice(0,2):kinds);
  const n=width();
  opts("mbOrder",orders[n]);
  const qty=$("mbQty");
  qty.disabled=single;
  qty.step=n;
  qty.min=n;
  qty.max=Math.floor((single?1:fc()===16?123:125)/n)*n;
  $("mbLine").hidden=$("mbRange").hidden=parser();
  $("mbRaw").hidden=!parser();
  $("mbPayload").hidden=!(writing()||slave());
  $("mbSet").hidden=$("mbPeek").hidden=!slave();
  txt("mbTitle",tr(slave()?"寄存器监视":"收发记录"));
  txt("mbHint",tr("地址从 0 开始，可用 0x 前缀")+" · "+n+tr(" 个寄存器 / 值"));
  txt("mbHelp",tr(parser()?"输入完整 HEX 帧，仅解析，不发送。":slave()?
   "04 对应输入寄存器，其余对应保持寄存器。切换页签后从机继续运行。":
   writing()?"多个值用逗号分隔":"按 16 位寄存器填写数量。"));
  controls();
 }
 function controls(){
  const lock=!!(session.active||session.busy);
  const held=last?.serial?.port;
  const port=$("mbPort").value;
  const available=!!port&&port!==held;
  for(const id of ["mbPort","mbBaud","mbParity","mbUnit"])$(id).disabled=lock||running;
  $("mbRun").disabled=running||!!confirmJob||(!parser()&&!stopped()&&(!available||lock));
  $("mbSet").disabled=running||!!session.busy;
  $("mbPeek").disabled=running;
  txt("mbRun",tr(parser()?"解析帧":slave()?session.active?"停止":"启动":writing()?"写入":"读取"));
  txt("mbConnection",session.active?tr("从机运行中")+" · "+session.port:
      session.busy?tr("等待响应")+" · "+session.port:parser()?"":!port?tr("无可用串口"):
      port===held?tr("串口不可用或被占用"):"");
  $("mbConnection").hidden=!$("mbConnection").textContent;
 }
 function render(d){
  const old=$("mbPort").value;
  opts("mbPort",d.ports.length?d.ports:[""],{"":tr("无可用串口"),...d.labels});
  if(old!==$("mbPort").value)cancel();
  config();
 }
 function result(x){
  const ok=["ok","broadcast","listening"].includes(x.state);
  badge("mbStatus",tr(states[x.state]||x.state),ok);
  txt("mbCounts",slave()?"RX "+x.received+"  ·  CRC/ERR "+x.bad:"");
  txt("mbDetails",x.details||"");
  txt("mbTx",x.tx||"—");txt("mbRx",x.rx||"—");
  // Keep the service's decimal strings intact, particularly signed 64-bit values.
  const key=JSON.stringify(x.values);
  const grid=$("mbResults");
  if(grid.dataset.values===key)return;
  grid.dataset.values=key;
  grid.replaceChildren(...x.values.map((v,i)=>{
   const row=document.createElement("div"),index=document.createElement("small"),value=document.createElement("code");
   index.textContent="#"+(i+1);value.textContent=v;row.append(index,value);return row;
  }));
 }
 function build(op){
  const job={op,kind:$("mbType").value,order:$("mbOrder").selectedIndex};
  if(parser())return {...job,data:$("mbHex").value.trim()};
  const input=$("mbReg").value.trim();
  if(!/^(?:[0-9]+|0x[0-9a-f]+)$/i.test(input))throw Error(tr("寄存器地址越界"));
  const reg=Number(input),count=$("mbQty").valueAsNumber,unit=$("mbUnit").valueAsNumber;
  if(!Number.isInteger(unit)||unit<(op==="write"?0:1)||unit>247)throw Error(tr("设备地址错误"));
  if(!Number.isInteger(count)||count<1||count>Number($("mbQty").max))throw Error(tr("寄存器数量错误"));
  if(count%width())throw Error(tr("数量与类型不匹配"));
  if(reg+count>65536)throw Error(tr("寄存器地址越界"));
  const data=["write","seed"].includes(op)?$("mbValues").value.trim():"";
  if(["write","seed"].includes(op)&&(!data||data.split(",").length*width()!==count))throw Error(tr("数值个数与数量不符"));
  return {...job,unit,reg,count,data,dev:$("mbPort").value,baud:Number($("mbBaud").value),mode:$("mbParity").value,fc:fc()};
 }
 function schedule(){
  clearTimeout(timer);
  if(!$("iot").hidden&&!document.hidden&&!parser()&&!confirmJob)
   timer=setTimeout(poll,session.busy?250:1500);
 }
 async function request(job,background=false){
  if(running)return;
  clearTimeout(timer);
  const rev=++revision;
  if(!background){running=true;controls()}
  try{
   const p=exec(["/usr/local/bin/tspi-ctl","modbus"]);
   p.input(JSON.stringify(job));
   const x=JSON.parse(await p);
   if(rev!==revision)return;
   session=x;
   if(x.active){
    const [port,baud,format,,id]=x.port.split(" ");
    if(last?.ports.includes(port))$("mbPort").value=port;
    $("mbBaud").value=baud;$("mbParity").value=format.slice(1);$("mbUnit").value=id;
   }
   if(job.op==="status"&&background&&!x.active&&!x.busy&&!monitor){
    if(!$("mbStatus").textContent||$("mbStatus").textContent==="—")badge("mbStatus",tr("就绪"),false);
    return;
   }
   result(x);
   if(!background)monitor=job.op==="read"||job.op==="write"?x.busy:
    job.op==="stop"?true:slave()&&["ok","listening"].includes(x.state);
   if(mode==="master"&&!x.busy)monitor=false;
  }catch(e){badge("mbStatus",tr("状态读取失败"),false)}
  finally{if(!background)running=false;controls();schedule()}
 }
 function poll(){
  if($("iot").hidden||document.hidden||parser()||confirmJob)return;
  try{request(slave()&&monitor?build("peek"):{op:"status"},true)}
  catch(e){monitor=false;badge("mbStatus",e.message,false);schedule()}
 }
 function submit(op){
  if(running)return;
  try{
   const job=op==="stop"?{op}:build(op);
   if(op!=="write"){request(job);return}
   ++revision;clearTimeout(timer);
   confirmJob=job;
   txt("mbWarning",tr(job.unit?"确认写入寄存器？":"广播写入所有从机？"));
   txt("mbTarget",[job.dev,job.baud,"8"+job.mode,"ID "+job.unit,"FC "+(job.fc===6?"06":"10"),
       "@"+job.reg+" – "+(job.reg+job.count-1),job.kind,$("mbOrder").value].join("  ·  "));
   txt("mbCheck",job.data);
   $("mbConfirm").hidden=false;
   controls();$("mbCancel").focus();
  }catch(e){badge("mbStatus",e.message,false)}
 }
 function changed(ev){
  ++revision;cancel();monitor=false;
  config();
  if(["mbType","mbFc"].includes(ev.target.id)){
   const qty=$("mbQty"),n=width();
   if(fc()===6||!qty.value||Number(qty.value)%n||Number(qty.value)>Number(qty.max))qty.value=n;
  }
  schedule();
 }
 $("iot").addEventListener("input",changed);
 for(const button of $("mbModes").children)button.onclick=()=>{
  if(mode===button.dataset.mode)return;
  mode=button.dataset.mode;
  for(const b of $("mbModes").children)b.setAttribute("aria-pressed",String(b===button));
  changed({target:$("mbFc")});
  result({state:"idle",values:[],received:0,bad:0});
  sync();
 };
 $("mbAccept").onclick=()=>{
  const job=confirmJob;
  if(!job||running)return;
  cancel();
  request({...job,confirm:job.unit?"write":"broadcast"});
 };
 $("mbCancel").onclick=()=>{cancel();controls();schedule()};
 $("mbRun").onclick=()=>submit(parser()?"parse":slave()?session.active?"stop":"slave":writing()?"write":"read");
 $("mbSet").onclick=()=>submit("seed");
 $("mbPeek").onclick=()=>submit("peek");
 function sync(){
  ++revision;cancel();clearTimeout(timer);
  if($("iot").hidden||document.hidden)return;
  if(last)render(last);
  if(!parser())request({op:"status"},true);
 }
 opts("mbBaud",Array.from($("baud").options,o=>o.value));
 document.addEventListener("visibilitychange",sync);
 config();
 return {sync,render};
})();
