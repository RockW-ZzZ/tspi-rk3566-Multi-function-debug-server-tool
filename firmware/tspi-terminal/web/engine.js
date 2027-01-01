"use strict";
(()=>{
 const q=id=>document.getElementById(id);
 const show=value=>q("apiResult").textContent=typeof value==="string"?value:JSON.stringify(value,null,2);
 const lock=busy=>q("engine").querySelectorAll("button").forEach(el=>el.disabled=busy);
 const guard=async fn=>{
  lock(true);
  try{await fn()}catch(e){show((e.message||String(e))+"\n"+tr("请检查管理员权限和 Docker 服务"))}
  finally{lock(false)}
 };
 async function api(method,path,body){
  const channel=cockpit.spawn(["/usr/bin/python3","-I","-B","/usr/local/libexec/tspi/engine.py"],{superuser:"require",err:"message"});
  const r=JSON.parse(await channel.input(JSON.stringify({method,path,body})));
  if(r.status>=400)throw Error(r.status+" "+(r.data.message||String(r.data)));
  return r;
 }
 const routes={containers:"/containers/json?all=1",images:"/images/json",networks:"/networks",volumes:"/volumes"};
 let active="containers";
 function fill(method,path,body=""){
  q("apiVerb").value=method;q("apiPath").value=path;q("apiBody").value=body;
 }
 async function render(kind=active){
  const data=(await api("GET",routes[kind])).data;
  const rows=kind==="volumes"?data.Volumes||[]:data;
  active=kind;
  const list=q("engineList");list.replaceChildren();
  for(const el of q("engine").querySelectorAll("[data-kind]"))el.classList.toggle("dark",el.dataset.kind===kind);
  q("engineCount").textContent=String(rows.length);
  for(const item of rows){
   const id=item.Id||item.Name,ref=encodeURIComponent(id),base="/"+kind+"/"+ref;
   const line=document.createElement("div"),title=document.createElement("strong"),note=document.createElement("small");
   line.className="engineRow";
   title.textContent=item.Names?.[0]?.replace(/^\//,"")||item.RepoTags?.[0]||item.Name||id.slice(0,19);
   note.textContent=[item.Image,item.Status,item.Driver,item.Scope,item.Size?Math.round(item.Size/1048576)+" MiB":"",id.slice(0,12)].filter(Boolean).join(" · ");
   const info=document.createElement("div");info.append(title,note);line.append(info);
   const buttons=document.createElement("div");buttons.className="group";line.append(buttons);
   function act(label,verb,path,refresh=false){
    const b=document.createElement("button");b.textContent=tr(label);
    b.onclick=()=>guard(async()=>{
     if(verb!=="GET"&&!confirm(tr("确认执行 Docker 管理操作？")+"\n"+title.textContent+"\n"+verb+" "+path))return;
     show(await api(verb,path));if(refresh)await render();
    });
    buttons.append(b)
   }
   act("详情","GET",base+(["containers","images"].includes(kind)?"/json":""));
   if(kind==="containers"){
    act("日志","GET",base+"/logs?stdout=1&stderr=1&tail=120");
    if(item.State==="running"){
     act("停止","POST",base+"/stop",true);act("重启","POST",base+"/restart",true)
    }else act("启动","POST",base+"/start",true);
   }
   act("删除","DELETE",base,true);
   list.append(line);
  }
  if(!rows.length)list.textContent=tr("暂无项目");
 }
 q("engineConnect").onclick=()=>guard(async()=>{
  const info=(await api("GET","/version")).data;
  q("engineVersion").textContent="Docker "+info.Version+"  /  API "+info.ApiVersion;
  q("enginePanel").hidden=false;q("engineConnect").textContent=tr("刷新");
  await render();
 });
 for(const b of q("engine").querySelectorAll("[data-kind]"))b.onclick=()=>guard(()=>render(b.dataset.kind));
 q("apiSend").onclick=()=>guard(async()=>{
  const method=q("apiVerb").value,path=q("apiPath").value.trim(),raw=q("apiBody").value.trim();
  const body=raw?JSON.parse(raw):undefined;
  if(!path.startsWith("/")||path.startsWith("//"))throw Error(tr("请输入本机 API 路径"));
  if(method!=="GET"&&!confirm(tr("确认执行 Docker 管理操作？")+"\n"+method+" "+path+"\n"+raw.slice(0,500)))return;
  show(tr("正在执行"));show(await api(method,path,body));
  if(method!=="GET")await render();
 });
 q("apiClear").onclick=()=>{show("");fill("GET","/info")};
 q("apiExample").onchange=()=>{
  const pick=q("apiExample").value;
  if(pick==="pull")fill("POST","/images/create?fromImage=alpine&tag=latest");
  if(pick==="create")fill("POST","/containers/create?name=demo",JSON.stringify({Image:"alpine",Cmd:["sleep","600"]},null,2));
  if(pick==="network")fill("POST","/networks/create",JSON.stringify({Name:"debug-net"}));
  if(pick==="volume")fill("POST","/volumes/create",JSON.stringify({Name:"debug-data"}));
  if(pick==="info")fill("GET","/info");
 };
 window.addEventListener("pagehide",()=>{q("apiResult").textContent="";q("apiBody").value=""})
})();
