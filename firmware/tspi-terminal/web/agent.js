"use strict";
const agentView=(()=>{
 const provider={custom:"第三方接口",openai:"OpenAI / ChatGPT",opencode:"OpenCode Zen","opencode-go":"OpenCode Go"};
 const states={idle:"空闲",running:"执行中",failed:"执行失败",done:"已完成",stopped:"已停止"};
 const errors={profile:"配置已变更，请刷新",full:"最多保存 100 条配置",url:"请检查接口地址",key:"请输入此地址的密钥",model:"请填写模型名称",limit:"请检查上下文和输出长度",
  login:"请先完成官方登录",types:"请选择输入输出类型",upstream:"无法获取上游模型",empty:"上游未返回模型",
  prompt:"请输入任务",busy:"正在执行任务",offline:"后台未连接"};
 const val=id=>$(id).value.trim();
 const say=s=>txt("aiMessage",tr(s));
 let data,token=0,timer,locked=false,choices=[];
 opts("aiEffort",["default","none","minimal","low","medium","high","xhigh","max"]);
 for(const id of ["aiInput","aiOutput"]){
  for(const type of ["text","image","audio","video","pdf"]){
   const l=document.createElement("label"),c=document.createElement("input");
   l.className="aiToggle";c.type="checkbox";c.value=type;
   l.append(c,type);$(id).append(l);
  }
 }
 function types(id,values){
  const fields=Array.from($(id).querySelectorAll("input"));
  if(values)for(const el of fields)el.checked=values.includes(el.value);
  return fields.filter(el=>el.checked).map(el=>el.value);
 }
 let uid="new",inventory=null,revision=0,loginRevision=0;
 const visible=()=>!$("aiView").hidden&&!document.hidden;
 const record=()=>inventory?.records.find(r=>r.uid===uid);
 async function privateView(job){
  const p=exec(["/usr/local/bin/opencode","--tspi-api"]);
  p.input(JSON.stringify(job));
  const r=JSON.parse(await p);
  if(r.error)throw Error();
  return r;
 }
 function clearLogin(){
  ++loginRevision;
  txt("aiToken","");
  $("aiTokenBox").hidden=true;
 }
 function clearSecrets(){
  ++revision;clearLogin();inventory=null;
  for(const id of ["aiKey","asrKey","billKey"])$(id).value="";
  for(const id of ["aiRecords","billKeys"])$(id).replaceChildren();
 }
 function action(label,fn){
  const b=document.createElement("button");
  b.textContent=tr(label);b.onclick=fn;
  return b;
 }
 function card(target,title,r,buttons=[]){
  const row=document.createElement("section"),head=document.createElement("div"),name=document.createElement("strong");
  row.className="aiRecord";head.className="group";name.textContent=title;
  head.append(name,...buttons);row.append(head);
  for(const [label,value] of [["URL",r.url],["Key",r.key]]){
   const box=document.createElement("div"),k=document.createElement("small"),v=document.createElement("code");
   k.textContent=label;v.textContent=value||(label==="URL"?tr("工具默认"):tr("未配置密钥"));
   box.append(k,v);row.append(box);
  }
  $(target).append(row);
 }
 function edit(id){
  if(locked||!inventory)return;
  uid=id;
  $("aiMode").value="custom";config();
  $("aiEditor").scrollIntoView({block:"start"});
  $("aiName").focus({preventScroll:true});
 }
 function remove(id){
  if(confirm(tr("仅删除这条第三方配置？其他工具仍在使用的密钥将保留。")))request({op:"forget",uid:id},true)
 }
 function renderInventory(){
  const inv=inventory;
  const selected=(id,base)=>{const model=data.panel_tasks?.[id]?.model;return model&&model!==base?" · "+tr("屏幕")+" "+model:""};
  $("aiRecords").replaceChildren();$("billKeys").replaceChildren();
  for(const r of inv.records){
   const label=["OpenCode",r.name,r.model,r.active?tr("当前使用"):""].filter(Boolean).join(" · ");
   const actions=[action("编辑",()=>edit(r.uid)),action("删除",()=>remove(r.uid))];
   if(!r.active)actions.unshift(action("设为当前",()=>request({op:"activate",uid:r.uid},true)));
   card("aiRecords",label+(r.active?selected("opencode",r.model):""),r,actions);
  }
  if(data.mode!=="custom")card("aiRecords","OpenCode · "+provider[data.mode]+" · "+(data.profiles[data.mode]?.model||tr("默认模型"))+" · "+tr("当前使用"),{key:tr("见官方登录")});
  if(inv.codex.model||inv.codex.provider||inv.codex.url)
   card("aiRecords","Codex · "+(inv.codex.model||tr("默认模型"))+selected("codex",inv.codex.model),{...inv.codex,key:inv.codex.key||tr("由工具管理")});
  if(inv.asr.model)card("aiRecords",tr("语音转写")+" · "+inv.asr.model,inv.asr);
  for(const [k,r] of Object.entries(inv.bills))card("billKeys",tr(bills[k]),r);
 }
 async function refreshPrivate(reset){
  const rev=++revision;
  clearLogin();
  try{
   const d=await privateView({op:"inventory"});
   if(rev!==revision||!visible())return;
   inventory=d;renderInventory();
   if(reset){
    uid=d.records.find(r=>r.active)?.uid||d.records[0]?.uid||"new";
    config();
   }
   if(reset||$("asrUrl").value===d.asr.url)$("asrKey").value=d.asr.key||"";
   fillBill();
  }catch(e){if(rev===revision){clearSecrets();say("读取配置失败")}}
 }
 async function revealLogin(id){
  clearLogin();
  const rev=loginRevision;
  try{
   const d=await privateView({op:"login_detail",provider:id});
   if(rev!==loginRevision||!visible())return;
   txt("aiToken",(provider[id]||"Codex")+" · "+(d.login||tr("没有可显示的登录令牌")));
   $("aiTokenBox").hidden=false;
  }catch(e){if(rev===loginRevision)say("读取配置失败")}
 }
 function credentials(){
  return {uid,url:val("aiUrl"),key:val("aiKey"),noKey:$("aiNone").checked};
 }
 function config(){
  const mode=val("aiMode"),r=record();
  const p=mode==="custom"?(uid==="new"?{}:Object.values(data?.profiles||{}).find(v=>v.url&&(v.uid||"original")===uid)||{}):data?.profiles[mode]||{};
  $("aiName").value=r?.name||"";
  $("aiForget").hidden=mode!=="custom"||!r;
  $("aiCustom").hidden=mode!=="custom";$("aiOfficial").hidden=mode==="custom";
  $("aiModel").value=p.model||"";$("aiEffort").value=p.effort||"default";
  $("aiKey").value=mode==="custom"?r?.key||"":"";$("aiUrl").value=p.url||"";
  $("aiNone").checked=!!p.url&&!p.saved;
  $("aiContext").value=p.context||32768;$("aiMax").value=p.max||4096;
  txt("aiSecret",tr(p.saved?"已保存密钥，留空可复用":"未配置密钥"));
  txt("aiLimits",tr("未返回的能力需手动设置，初始长度仅为本机默认值。"));
  types("aiInput",p.input||["text"]);types("aiOutput",p.output||["text"]);
  $("aiChoices").hidden=true;choices=[];$("aiList").replaceChildren();
  txt("aiLogin","opencode auth login "+mode);
  say("");
 }
 const bills={fan:"APIKEY.FAN",mimo:"MiMo",deepseek:"DeepSeek",custom:"自定义"};
 const billState={missing:"请在网页配置",idle:"待查询",running:"查询中",denied:"授权失败",failed:"查询失败"};
 function fillBill(){
  const name=val("billProvider"),cfg=data?.balances?.[name]||{},fixed=name!=="custom";
  $("billKey").value=inventory?.bills[name]?.key||"";$("billUrl").value=cfg.url||"";$("billUrl").readOnly=fixed;
  $("billAuth").value=cfg.auth||"bearer";$("billAuth").disabled=fixed;
  $("billPath").value=cfg.path||"";$("billUnit").value=cfg.unit||"";
  for(const id of ["billPath","billUnit"])$(id).disabled=fixed;
  txt("billSecret",tr(cfg.saved?"已保存密钥，留空可复用":"未配置密钥"));
 }
 function services(d,reset){
  const a=d.asr||{};
  if(reset){
   $("asrUrl").value=a.url||"";$("asrKey").value="";$("asrModel").value=a.model||"";
   $("asrAuth").value=a.auth||"bearer";fillBill()
  }
  badge("asrStatus",tr(a.saved?"云端优先":"仅本地"),!!a.saved);
  txt("asrSecret",tr(a.saved?"已保存密钥，留空可复用":"未配置密钥"));
  $("asrRemove").disabled=!a.saved;
  const rows=d.balances||{},sel=rows[val("billProvider")];
  $("billQuery").disabled=$("billRemove").disabled=!sel?.saved||sel.state==="running";
  $("billRows").replaceChildren(...Object.entries(bills).map(([key,name])=>{
   const row=document.createElement("div"),v=rows[key]||{};
   row.className="line";
   const title=document.createElement("b"),amount=document.createElement("strong"),time=document.createElement("small");
   title.textContent=tr(name);
   amount.textContent=v.amount||tr(billState[v.state]||"待查询");
   time.textContent=v.time?new Date(v.time*1000).toLocaleString():"";
   row.append(title,amount,time);return row
  }))
 }
 function display(d,reset){
  const changed=inventory&&["opencode","codex"].some(id=>data?.panel_tasks?.[id]?.model!==d.panel_tasks?.[id]?.model);
  data=d;services(d,reset);
  if(changed&&!reset)renderInventory();
  const task=d.task,active=task.state==="running";
  if(reset){$("aiMode").value=d.mode;config()}
  badge("agentState",tr(states[task.state]||"空闲"),active||task.state==="done");
  txt("aiCurrent",tr(provider[d.mode])+" · "+(d.profiles[d.mode]?.model||tr("默认模型")));
  txt("aiAuth",Object.keys(d.auth).map(k=>provider[k]+"  "+tr(d.auth[k]?"有登录记录":"未登录")).join("   /   "));
  txt("aiAnswer",task.answer||"");
  $("aiStart").disabled=active;$("aiStop").disabled=!active;
  $("aiContinue").disabled=active||!task.id;
  for(const id of ["aiChat","aiZen","aiGo","aiSave","aiForget"])$(id).disabled=active;
  $("aiForget").hidden=val("aiMode")!=="custom"||!record();
  const jobs=d.panel_tasks||{};
  renderLedger("aiLedger","ocActive",d.sessions,[task,jobs.opencode]);
  renderLedger("codexLedger","cxActive",d.codex_sessions||[],[jobs.codex]);
 }
 function renderLedger(id,label,rows,jobs){
  const active=jobs.some(j=>j?.state==="running")||rows.some(r=>r.state==="running");
  badge(label,tr(active?"执行中":states[rows[0]?.state]||"空闲"),active);
  $(id).replaceChildren(...rows.map(r=>{
   const row=document.createElement("div");row.className="line";
   const code=document.createElement("code"),counts=document.createElement("strong"),state=document.createElement("b");
   code.textContent=new Date(r.time).toLocaleString()+" · "+r.id.slice(-8);
   counts.textContent=["IN","OUT","THINK","CACHE"].map((name,i)=>name+" "+([r.input,r.output,r.reasoning,r.cache][i]??"—")).join("    ");
   const job=jobs.find(j=>j&&r.id===j.id);
   state.textContent=tr(states[job?.state||r.state]||"空闲");
   row.append(code,counts,state);return row
  }));
  if(!rows.length)txt(id,tr(active?"执行中":"暂无会话"));
 }
 async function request(job,reset=false){
  if(locked)return;
  const feedback=job.op.startsWith("asr_")?"asrMsg":job.op.startsWith("balance_")?"billMsg":"aiMessage";
  const notify=s=>txt(feedback,tr(s));
  const polling=job.op==="status",rev=++token;
  if(!polling){locked=true;notify("")}
  clearTimeout(timer);
  try{
   const p=exec(["/usr/local/bin/opencode","--tspi-api"]);
   p.input(JSON.stringify(job));
   const d=JSON.parse(await p);
   if(rev!==token||!visible())return;
   if(d.error){notify(errors[d.error]||(/^HTTP \d+$/.test(d.error)?d.error:"操作未完成"));return}
   if(d.models){
    choices=d.models;
    $("aiChoices").replaceChildren(new Option(tr("选择模型"),""),...choices.map(m=>new Option(m.id,m.id)));
    $("aiList").replaceChildren(...choices.map(m=>new Option(m.id,m.id)));
    $("aiChoices").hidden=false;
    if(choices.length===1||choices.some(m=>m.id===val("aiModel"))){
      $("aiChoices").value=choices.length===1?choices[0].id:val("aiModel");$("aiChoices").onchange()
    }
    return;
   }
   const reload=reset||!data;
   display(d,reload);
   if(visible()&&(reload||["asr_save","asr_remove","balance_save","balance_remove"].includes(job.op)))await refreshPrivate(reload);
   if(rev!==token||!visible())return;
   if(feedback!=="aiMessage"){
    if(job.op==="balance_query")notify("");
    else{
     if(feedback==="billMsg")fillBill();
     else{$("asrUrl").value=d.asr.url||"";$("asrModel").value=d.asr.model||""}
     notify("设置已更新")
    }
   }
   if(["switch","save","forget","activate"].includes(job.op))say("设置已更新");
   if(job.op==="run")$("aiPrompt").value="";
  }catch(e){notify("后台未连接")}
  finally{
   if(!polling)locked=false;
   if(rev===token&&!$("aiView").hidden&&!document.hidden)
    timer=setTimeout(()=>request({op:"status"}),Object.values(data?.balances||{}).some(r=>r.state==="running")?800:data?.task.state==="running"?1500:4500)
  }
 }
 function pick(){
  const m=choices.find(x=>x.id===val("aiModel"));
  if(!m)return;
  if(m.context)$("aiContext").value=m.context;
  if(m.max)$("aiMax").value=m.max;
  if(m.input?.length)types("aiInput",m.input);
  if(m.output?.length)types("aiOutput",m.output);
  txt("aiLimits",tr("上游已提供")+" · "+(Object.keys(m).join(", "))+" · "+tr("未返回的能力需手动设置，初始长度仅为本机默认值。"));
 }
 $("aiMode").onchange=config;
 $("aiChoices").onchange=()=>{if(val("aiChoices")){$("aiModel").value=val("aiChoices");pick()}};
 $("aiModel").onchange=pick;
 $("aiUrl").oninput=()=>{
  $("aiKey").value="";choices=[];$("aiList").replaceChildren();$("aiChoices").hidden=true;
  txt("aiSecret",tr("请输入此地址的密钥"));
 };
 $("aiKey").oninput=()=>{$("aiNone").checked=false};
 $("aiNone").onchange=()=>{if($("aiNone").checked)$("aiKey").value=""};
 $("aiFetch").onclick=()=>request({op:"models",...credentials()});
 $("aiSave").onclick=()=>request({op:"save",name:val("aiName"),mode:val("aiMode"),model:val("aiModel"),effort:val("aiEffort"),
    ...credentials(),context:$("aiContext").valueAsNumber,max:$("aiMax").valueAsNumber,
    input:types("aiInput"),output:types("aiOutput")},true);
 for(const [id,mode] of [["aiChat","openai"],["aiZen","opencode"],["aiGo","opencode-go"]])
  $(id).onclick=()=>request({op:"switch",mode},true);
 $("aiForget").onclick=()=>remove(uid);
 $("aiAdd").onclick=()=>edit("new");
 $("aiReload").onclick=()=>request({op:"status"},true);
 $("aiConceal").onclick=clearLogin;
 for(const [id,name] of Object.entries({...provider,codex:"Codex"}))
  if(id!=="custom")$("aiLogins").append(action(name,()=>revealLogin(id)));
 $("aiStart").onclick=()=>request({op:"run",prompt:val("aiPrompt")});
 $("aiContinue").onclick=()=>request({op:"run",prompt:val("aiPrompt"),session:data.task.id});
 $("aiStop").onclick=()=>request({op:"cancel"});
 $("aiTerm").onclick=()=>cockpit.jump("/system/terminal");
 $("asrUrl").oninput=()=>{$("asrKey").value=""};
 $("billUrl").oninput=()=>{$("billKey").value=""};
 $("billProvider").onchange=()=>{txt("billMsg","");fillBill()};
 $("asrSave").onclick=()=>{
  const key=val("asrKey");$("asrKey").value="";
  request({op:"asr_save",url:val("asrUrl"),key,auth:val("asrAuth"),model:val("asrModel")})
 };
 $("asrRemove").onclick=()=>{if(confirm(tr("删除语音设置？")))request({op:"asr_remove"})};
 $("billSave").onclick=()=>{
  const key=val("billKey");$("billKey").value="";
  request({op:"balance_save",provider:val("billProvider"),key,url:val("billUrl"),auth:val("billAuth"),path:val("billPath"),unit:val("billUnit")})
 };
 $("billQuery").onclick=()=>request({op:"balance_query",provider:val("billProvider")});
 $("billRemove").onclick=()=>{if(confirm(tr("删除查询设置？")))request({op:"balance_remove",provider:val("billProvider")})};
 function sync(){
  ++token;clearTimeout(timer);
  clearSecrets();
  if(!visible())return;
  if(locked){timer=setTimeout(sync,200);return}
  request({op:"status"},true);
 }
 document.addEventListener("visibilitychange",sync);
 window.addEventListener("pagehide",()=>{++token;clearTimeout(timer);clearSecrets()});
 window.addEventListener("pageshow",e=>{if(e.persisted)sync()});
 return {sync};
})();
