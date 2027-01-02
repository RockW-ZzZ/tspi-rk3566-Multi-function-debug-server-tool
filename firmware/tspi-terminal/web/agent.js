"use strict";
const agentView=(()=>{
 const provider={custom:"第三方接口",openai:"OpenAI / ChatGPT",opencode:"OpenCode Zen","opencode-go":"OpenCode Go"};
 const states={idle:"空闲",running:"执行中",failed:"执行失败",done:"已完成",stopped:"已停止"};
 const errors={url:"请检查接口地址",key:"请输入此地址的密钥",model:"请填写模型名称",limit:"请检查上下文和输出长度",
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
 function credentials(){
  return {url:val("aiUrl"),key:val("aiKey"),noKey:$("aiNone").checked};
 }
 function config(){
  const mode=val("aiMode"),p=data?.profiles[mode]||{};
  $("aiCustom").hidden=mode!=="custom";$("aiOfficial").hidden=mode==="custom";
  $("aiModel").value=p.model||"";$("aiEffort").value=p.effort||"default";
  $("aiKey").value="";$("aiUrl").value=p.url||"";
  $("aiNone").checked=!!p.url&&!p.saved;
  $("aiContext").value=p.context||32768;$("aiMax").value=p.max||4096;
  txt("aiSecret",tr(p.saved?"已保存密钥，留空可复用":"未配置密钥"));
  txt("aiLimits",tr("未返回的能力需手动设置，初始长度仅为本机默认值。"));
  types("aiInput",p.input||["text"]);types("aiOutput",p.output||["text"]);
  $("aiChoices").hidden=true;choices=[];$("aiList").replaceChildren();
  txt("aiLogin","opencode auth login "+mode);
  say("");
 }
 function display(d,reset){
  data=d;
  const task=d.task,active=task.state==="running";
  if(reset){$("aiMode").value=d.mode;config()}
  badge("agentState",tr(states[task.state]||"空闲"),active||task.state==="done");
  txt("aiCurrent",tr(provider[d.mode])+" · "+(d.profiles[d.mode]?.model||tr("默认模型")));
  txt("aiAuth",Object.keys(d.auth).map(k=>provider[k]+"  "+tr(d.auth[k]?"有登录记录":"未登录")).join("   /   "));
  txt("aiAnswer",task.answer||"");
  $("aiStart").disabled=active;$("aiStop").disabled=!active;
  $("aiContinue").disabled=active||!task.id;
  for(const id of ["aiChat","aiZen","aiGo","aiSave","aiForget"])$(id).disabled=active;
  $("aiForget").hidden=!d.profiles.custom;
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
  const polling=job.op==="status",rev=++token;
  if(!polling){locked=true;say("")}
  clearTimeout(timer);
  try{
   const p=exec(["/usr/local/bin/opencode","--tspi-api"]);
   p.input(JSON.stringify(job));
   const d=JSON.parse(await p);
   if(rev!==token)return;
   if(d.error){say(errors[d.error]||(/^HTTP \d+$/.test(d.error)?d.error:"操作未完成"));return}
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
   display(d,reset||!data);
   if(["switch","save","forget"].includes(job.op))say("设置已更新");
   if(job.op==="run")$("aiPrompt").value="";
  }catch(e){say("后台未连接")}
  finally{
   if(!polling)locked=false;
   if(rev===token&&!$("aiView").hidden&&!document.hidden)
    timer=setTimeout(()=>request({op:"status"}),data?.task.state==="running"?1500:4500)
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
 $("aiSave").onclick=()=>request({op:"save",mode:val("aiMode"),model:val("aiModel"),effort:val("aiEffort"),
    ...credentials(),context:$("aiContext").valueAsNumber,max:$("aiMax").valueAsNumber,
    input:types("aiInput"),output:types("aiOutput")},true);
 for(const [id,mode] of [["aiChat","openai"],["aiZen","opencode"],["aiGo","opencode-go"]])
  $(id).onclick=()=>request({op:"switch",mode},true);
 $("aiForget").onclick=()=>{if(confirm(tr("删除第三方配置和本机密钥？")))request({op:"forget"},true)};
 $("aiStart").onclick=()=>request({op:"run",prompt:val("aiPrompt")});
 $("aiContinue").onclick=()=>request({op:"run",prompt:val("aiPrompt"),session:data.task.id});
 $("aiStop").onclick=()=>request({op:"cancel"});
 $("aiTerm").onclick=()=>cockpit.jump("/system/terminal");
 function sync(){
  ++token;clearTimeout(timer);
  if($("aiView").hidden){$("aiKey").value="";return}
  if(!document.hidden)request({op:"status"},true);
 }
 document.addEventListener("visibilitychange",()=>{if(!document.hidden&&!$("aiView").hidden)request({op:"status"})});
 return {sync};
})();
