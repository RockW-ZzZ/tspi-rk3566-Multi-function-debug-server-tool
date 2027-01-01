"use strict";
// Keep at most one frame in flight. A hidden tab has no live process or cached image.
const liveScreen=(()=>{
 const viewport=document.getElementById("screenView");
 const canvas=document.getElementById("screenCanvas");
 const context=canvas.getContext("2d",{alpha:false});
 const pause=document.getElementById("screenPause");
 let channel=null,buffer="",timer,timeout,frame="0",key="",pending=false,paused=false,locked=false,queued="";
 let state="正在连接屏幕";
 function status(message){
  state=message;
  document.getElementById("screenStatus").textContent=tr(message);
  pause.textContent=tr(paused?"继续":"暂停");
 }
 function showing(){return !viewport.hidden && !document.hidden && !paused && !cockpit.hidden;}
 function stop(){
  clearTimeout(timer);clearTimeout(timeout);
  const old=channel;channel=null;
  if(old)old.close();
  buffer="";frame="0";key="";pending=locked=false;queued="";
  canvas.hidden=true;context.clearRect(0,0,canvas.width,canvas.height);
 }
 function retry(){
  stop();
  if(showing()){
   status("屏幕服务不可用，正在重连");
   timer=setTimeout(sync,1500);
  }
 }
 function send(line){
  clearTimeout(timer);
  timeout=setTimeout(retry,4000);
  channel.input(line+"\n",true);
 }
 function poll(){if(channel){locked=true;send("get "+frame);}}
 async function receive(c,data){
  if(channel!==c)return;
  clearTimeout(timeout);
  if(data.offline){retry();return}
  if("tap" in data){
   if(!data.tap)status("画面已变化，请重新点击");
   locked=false;
   timer=setTimeout(poll,data.tap?50:450);
   return;
  }
  if(data.image){
   const bytes=Uint8Array.from(atob(data.image),ch=>ch.charCodeAt(0));
   const bitmap=await createImageBitmap(new Blob([bytes],{type:"image/png"}));
   if(channel!==c){bitmap.close();return}
   if(canvas.width!==bitmap.width || canvas.height!==bitmap.height){
    canvas.width=bitmap.width;canvas.height=bitmap.height;
   }
   context.drawImage(bitmap,0,0);bitmap.close();
   canvas.hidden=false;
  }
  frame=data.frame;key=data.key;
  if(queued){const line=queued;queued="";send(line);return}
  pending=false;
  status("实时");
  document.getElementById("screenSize").textContent=canvas.width+" × "+canvas.height;
  locked=false;timer=setTimeout(poll,250);
 }
 function sync(){
  if(!showing()){stop();return}
  if(channel)return;
  clearTimeout(timer);
  status("正在连接屏幕");
  const c=channel=cockpit.spawn(["/usr/local/bin/tspi-ctl","screen"],{err:"message",superuser:false});
  c.stream(part=>{
   if(channel!==c)return;
   buffer+=part;
   if(buffer.length>2000000){retry();return}
   let pos;
   while((pos=buffer.indexOf("\n"))>=0){
    const line=buffer.slice(0,pos);buffer=buffer.slice(pos+1);
    try{receive(c,JSON.parse(line)).catch(()=>{if(c===channel)retry()})}
    catch(e){retry();return}
   }
  });
  const ended=()=>{if(c===channel)retry()};
  c.then(ended,ended);poll();
 }
 canvas.addEventListener("wheel",event=>{
  if(!showing()||!channel||canvas.hidden||!key||!event.deltaY||event.ctrlKey)return;
  event.preventDefault();
  if(pending)return;
  pending=true;
  const line="scroll "+key+" "+Math.sign(event.deltaY);
  if(locked)queued=line;else send(line);
 },{passive:false});
 canvas.addEventListener("click",event=>{
  if(!showing()||!channel||canvas.hidden||!key||pending||event.button!==0)return;
  const rect=canvas.getBoundingClientRect();
  const x=Math.floor((event.clientX-rect.left)*canvas.width/rect.width);
  const y=Math.floor((event.clientY-rect.top)*canvas.height/rect.height);
  if(x<0||y<0||x>=canvas.width||y>=canvas.height)return;
  pending=true;
  const line="tap "+key+" "+x+" "+y;
  if(locked)queued=line;else send(line);
 });
 pause.onclick=()=>{paused=!paused;sync();if(paused)status("已暂停，点击继续")};
 document.addEventListener("visibilitychange",sync);
 window.addEventListener("pagehide",stop);
 window.addEventListener("pageshow",sync);
 cockpit.addEventListener("visibilitychange",sync);
 return {sync,relabel:()=>status(state)};
})();
