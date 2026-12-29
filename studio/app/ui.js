'use strict';
const $=s=>document.querySelector(s), el=s=>document.getElementById(s), section=$('section'),dlg=$('dialog'), names=['Dashboard','Video editor','Media library','Smart highlights','Queue','Watch folders','Auto uploads','Scheduler','Analytics','Branding','Upload history','Storage','Settings'], icons='E80F E714 E8B7 E945 E8FD E8B5 E898 E787 E9D2 E790 E81C EDA2 E713'.split(' ');
let C,S,page=0,selected=0,id='',info,ranges=[],current=0,analysis={},ticket=0,toastTimer,dirty=false,watchWanted=false,autoWanted=false;
const esc=v=>String(v??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
function toast(t){let o=$('output');o.hidden=false;o.textContent=t;clearTimeout(toastTimer);toastTimer=setTimeout(()=>o.hidden=true,5500)}
window.onunhandledrejection=e=>{toast(e.reason.message);if(dlg.open)alert(e.reason.message)};
async function api(op,key,data={}){let r=await fetch('api',{method:'POST',headers:{'X-Studio':'1'},body:JSON.stringify({op,key,...data})});let v=await r.json();if(!r.ok)throw Error(v);return v}
let index=0;const callbacks=new Map();
function bind(fn){callbacks.set(++index,fn);return index}
function btn(t,fn,cls=''){return '<button class="'+cls+'" data-action="'+bind(fn)+'">'+esc(t)+'</button>'}
document.onclick=e=>{let b=e.target.closest('[data-action]');if(b)callbacks.get(+b.dataset.action)?.()};
document.onchange=e=>{if(e.target.dataset.change)callbacks.get(+e.target.dataset.change)?.(e.target)};
function field(name,o,k,type='text',after=null,extra=''){
 const val=esc(o[k]),toggle=type==='check',attr=' data-change="'+bind(x=>{o[k]=toggle?x.checked:['number','range'].includes(type)?Number(x.value):x.value;if(after)after(o[k]);else dirty=true})+'" '+extra;
 return '<label>'+esc(name)+(Array.isArray(type)?'<select'+attr+'>'+type.map(t=>'<option '+(t==o[k]?'selected':'')+'>'+esc(t)+'</option>').join('')+'</select>':type==='area'?'<textarea rows="3"'+attr+'>'+val+'</textarea>':'<input type="'+(toggle?'checkbox':type)+'" '+(toggle&&o[k]?'checked':'')+' value="'+val+'"'+attr+'>')+'</label>'
}
const sw=(n,o,k,a)=>field(n,o,k,'check',a),card=(t,s)=>'<div class="card"><h2>'+esc(t)+'</h2>'+s+'</div>',row=(...s)=>'<div class="row">'+s.join('')+'</div>',grid=(...s)=>'<div class="grid">'+s.join('')+'</div>',three=(...s)=>'<div class="three">'+s.join('')+'</div>',small=t=>'<small>'+esc(t)+'</small>',p=t=>'<p>'+esc(t)+'</p>',item=t=>'<div class="item">'+t+'</div>',priv=['private','unlisted','public'],local=t=>new Date(t*1000).toLocaleString();
function modal(html){$('article').innerHTML=html;dlg.showModal()}
el('close').onclick=()=>dlg.close();dlg.onclose=()=>{$('article').innerHTML=''};
el('tray').onclick=()=>api('tray');el('quit').onclick=async()=>{if(confirm('Exit Studio? Monitoring and pending schedules will stop.')){await api('exit');window.close()}};
function theme(){
 const light=C.theme.includes('Light')||C.theme==='System'&&matchMedia('(prefers-color-scheme:light)').matches,glass=C.theme.includes('Glass')&&!C.performance;
 document.body.className=[light?'light':'',glass?'glass':'',C.animations&&!C.performance?'motion':''].join(' ');
 const s=document.documentElement.style;s.setProperty('--a',C.accent);s.setProperty('--pane','rgba('+(light?'255,255,255':'17,25,30')+','+(glass?C.opacity/100:1)+')');s.setProperty('--blur',(glass?C.blur:0)+'px')
}
async function save(){
 if((S.watching||S.auto)&&!confirm('Apply changes and stop current monitoring? Start again to use the new settings.'))return false;
 await api('save',null,{cfg:C});dirty=false;watchWanted=autoWanted=false;await refresh();toast('Saved');return true
}
const saveBtn=()=>btn('Save settings',async()=>{if(await save())go(page)},'primary');
const channelReview=el('channel-review');
function setChannelPicture(target,src,name){
 if(!target)return;
 const initial=Array.from(name?.trim()||'?')[0].toUpperCase();
 const key=(src||'')+'|'+initial;
 if(target.dataset.key===key)return;
 target.dataset.key=key;
 target.textContent=initial;
 target.setAttribute('aria-hidden','true');
 if(!src)return;
 const img=document.createElement('img');
 img.alt='YouTube channel picture';
 img.onerror=()=>{if(target.dataset.key===key)target.textContent=initial};
 img.src=src;target.replaceChildren(img)
}
function displayChannelReview(data){
 if(!data){
  if(channelReview.open)channelReview.close();
  if(channelReview.dataset.request)setChannelPicture(el('detected-picture'),'','');
  delete channelReview.dataset.request;
  return
 }
 if(data.request===channelReview.dataset.request)return;
 channelReview.dataset.request=data.request;
 setChannelPicture(el('detected-picture'),data.avatar,data.title);
 el('detected-name').textContent=data.title;
 el('detected-handle').textContent=data.handle;
 el('detected-handle').hidden=!data.handle;
 el('detected-id').textContent='Channel ID  '+data.channel;
 el('review-detail').textContent=data.remember?'Use this channel and remember it securely on this PC.':'Use this channel for this session only.';
 el('cancel-channel').disabled=el('confirm-channel').disabled=false;
 if(!channelReview.open)channelReview.showModal()
}
async function decideChannel(accept){
 const request=channelReview.dataset.request;
 if(!request||el('confirm-channel').disabled)return;
 el('cancel-channel').disabled=el('confirm-channel').disabled=true;
 try{
  await api('confirmChannel',request,{accept});
  channelReview.close()
 }catch(error){
  el('cancel-channel').disabled=el('confirm-channel').disabled=false;
  el('review-detail').textContent=error.message
 }
}
el('confirm-channel').onclick=()=>decideChannel(true);
el('cancel-channel').onclick=()=>decideChannel(false);
channelReview.oncancel=event=>{event.preventDefault();decideChannel(false)};
async function refresh(){
 const s=await api('status');
 displayChannelReview(s.channelReview);
 if(S&&s.message!==S.message)toast(s.message);
 if(!introActive&&S&&s.open&&s.open!==S.open)load(s.open);
 if(S&&s.channel!==S.channel)toast(s.channel||'Disconnected');
 S=s;el('activity').textContent=(S.phase==='Idle'?S.message:S.phase+' '+S.progress+'%')+' · '+S.waiting+' waiting';$('progress').value=S.progress;
 el('disk').textContent=S.free+' GB free  ·  '+(S.watching?'Watching':'Paused')+'  ·  Uploads '+(S.auto?'until '+new Date(S.autoUntil*1000).toLocaleTimeString():'OFF');
 if(el('jobProgress'))el('jobProgress').value=S.progress;
 if(el('update'))el('update').textContent=S.updates;
 if(el('account'))el('account').textContent=S.connecting?'Checking sign-in…':S.channel||'Disconnected';
 const sidebar=$('aside img');
 const source=S.channel&&S.avatar?S.avatar:'channel-logo.jpg';
 if(sidebar.dataset.picture!==source){
  sidebar.dataset.picture=source;
  sidebar.onerror=()=>{sidebar.onerror=null;sidebar.src='channel-logo.jpg'};
  sidebar.classList.toggle('youtube-picture',!!(S.channel&&S.avatar));
  sidebar.src=source;
 }
 setChannelPicture(el('account-picture'),S.avatar,S.channel);
 if(el('account-picture'))el('account-picture').hidden=!S.channel;
}
async function go(n){
 if(n!==page&&dirty&&!confirm('Discard unsaved settings?'))return;
 if(n!==page&&dirty){C=await api('cfg');theme();dirty=false}
 ticket++;page=n;callbacks.clear();$('main').scrollTop=0;
 $('nav').innerHTML=names.map((t,i)=>'<button class="'+(i===n?'selected':'')+'" data-action="'+bind(()=>go(i))+'"><i>'+String.fromCharCode(parseInt(icons[i],16))+'</i>'+t+'</button>').join('');
 $('h1').textContent=names[n];el('buttons').innerHTML=btn('Open output folder',()=>api('folder'))+btn('＋ Add recordings',choose,'primary');
 if([5,6,7,12].includes(n)){watchWanted=S.watching;autoWanted=S.auto}
 section.innerHTML='';
 [dashboard,editor,library,highlights,queueView,watchFolders,autoUploads,scheduler,analytics,branding,uploadHistory,storage,settings][n]()
 setChannelPicture(el("account-picture"),S.avatar,S.channel)
}
function master(){
 return three(...[['Background monitoring',S.watching,()=>toggle(false)],['Automatic uploads',S.auto,()=>toggle(true)],['Automatic cleanup',C.cleanup,async v=>{C.cleanup=v;if(v&&!confirm('Move future verified uploaded exports to the Recycle Bin? Originals stay on disk.'))C.cleanup=false;if(!await save())C.cleanup=!v}]].map(([name,value,fn])=>'<div class="card">'+sw(name,{value},'value',async v=>{try{await fn(v)}finally{await refresh();go(!C.folders.some(f=>f.enabled)&&!S.watching&&name!=='Automatic cleanup'?5:page)}})+'</div>'))
}
async function toggle(auto){
 if(auto?S.auto:S.watching){if(auto)await api('stopAuto');else await api('watch','stop');return}
 if(dirty&&!await save())return
 let fs=C.folders.filter(f=>f.enabled);
 if(!fs.length){await go(5);alert('Add a recording folder and save it first.');return}
 if(auto&&!fs.some(f=>f.auto)){await go(6);alert('Enable automatic uploads for a monitored folder first.');return}
 if(auto&&!S.channel){alert('Connect and verify your channel first.');return}
 if(auto)return startAuto();
 if(confirm('Start local monitoring?\n'+fs.map(f=>f.path+(f.recursive?' • subfolders':'')).join('\n')))await api('watch','local')
}
function account(){
 const forget=btn('Revoke access & clear YouTube data',revokeAccess);
 const status=S.connecting?'Checking sign-in…':S.channel||'Disconnected';
 const actions=S.connecting?small('Finish Google consent in your browser if prompted.'):
 S.channel?row(forget,btn('Refresh channel stats',async()=>{await api('stats');toast('Refreshing…')})):
 S.saved?row(btn('Retry saved login',async()=>{await api('resume');await refresh();go(page)}),forget):
 row(btn('Connect & remember',()=>connect(true),'primary'),btn('Connect once',()=>connect(false)));
 const picture='<span id="account-picture" class="channel-picture" '+(S.channel?'':'hidden')+'>'+esc(Array.from(status)[0])+'</span>';
 return card('YouTube','<div class="channel-identity">'+picture+'<p class="grow" id="account">'+esc(status)+'</p></div>'+reminder()+actions+small(S.saved?'Windows-encrypted sign-in saved on this PC. Studio checks the channel on launch.':S.channel?'Connected for this session only.':'Remembering your account is optional. Automatic uploads stay off on launch.'))
}
async function connect(remember=false){
 if(S.revocationPending)return alert('Review access in Google permissions first.');
 let promptText=remember?'Remember this channel on this PC? Google will request offline access. Studio encrypts the refresh token for your Windows user.':'Connect for this session only?';
 if(confirm(promptText+' Studio uses your existing private desktop JSON or asks you to choose it. Choose your channel in Google and review viewing and upload permissions. Confirm the detected channel here. Uploads stay off.')){
  const started=await api('connect',null,{remember});if(!started)toast('No desktop client selected.');await refresh();go(page)
 }
}
function overview(){
 const a=S.analytics,v=a.videos||[];
 const warning=a.failed?p('Refresh failed. '+(a.refreshed?'Showing the last successful refresh. ':'')+'Check your connection and retry.'):'';
 if(!a.refreshed)return card('YouTube channel',S.refreshing?p('Refreshing channel stats…'):warning+p(S.connecting?'Verifying your YouTube channel…':S.channel?'Use Refresh channel stats to try again.':'Connect to see YouTube channel statistics.'));
 const fmt=n=>n==null?'—':Number(n).toLocaleString();
 const metrics=three(...[['Views',a.viewCount],['Subscribers',a.subscriberCount],['Public videos',a.videoCount]].map(([t,n])=>'<div>'+small(t)+'<div class="number">'+fmt(n)+'</div></div>'));
 return card('YouTube channel',warning+metrics+small('Source · YouTube · '+local(a.refreshed)+(S.refreshing?' · Refreshing…':''))+
  (v.length?p('Recent uploads on YouTube'):'')+v.slice(0,page===8?50:4).map(i=>item('<a target="_blank" rel="noreferrer" href="https://www.youtube.com/watch?v='+encodeURIComponent(i.id)+'">'+esc(i.title)+'</a>'+small(fmt(i.views)+' views · '+fmt(i.likes)+' likes'))).join(''))
}
function dashboard(){
 section.innerHTML=master()+grid('<div>'+overview()+'<br>'+account()+'</div>','<div>'+card('Processing queue',p(S.phase+' • '+S.waiting+' waiting')+S.rows.slice(0,4).map(r=>item(esc(r.source.split('\\').pop())+small(r.state))).join('')+row(btn('Review queue',()=>go(4)),btn('Watch folders',()=>go(5))))+'<br>'+card('Schedule',p(S.pending+' pending • '+C.limit+' per day')+p(S.monitor)+btn('View schedule',()=>go(7)))+'</div>')+small('Studio API requests today (estimate) '+S.api+' • Gaming mode '+(C.gaming?'on':'off'))
}
const fileName=s=>String(s||'').split(/[\\/]/).pop();
const metric=(title,value,caption='')=>'<div class="card stat">'+small(title)+'<div class="number">'+esc(value)+'</div>'+small(caption)+'</div>';
const blank=(title,msg,action='')=>'<div class="empty"><b>'+esc(title)+'</b>'+p(msg)+action+'</div>';
const toPage=(name,n)=>btn(name,()=>go(n));
const line=(label,detail,...actions)=>item(row('<div class="grow"><b>'+esc(label)+'</b>'+small(detail)+'</div>',...actions));
function heading(sub,...actions){
 el('buttons').innerHTML=actions.join('');
 section.innerHTML='<p class="intro">'+esc(sub)+'</p>';
}
function autoswitch(auto){
 return sw(auto?'Automatic uploads':'Background monitoring',{on:auto?S.auto:S.watching},'on',async()=>{
  const before=page;
  try{await toggle(auto)}finally{await refresh();if(page===before)go(page)}
 })
}
function selectFolder(i){selected=i;go(page)}
async function addFolder(){
 const path=await api('pick','folder');if(!path)return;
 const found=C.folders.findIndex(x=>x.path.toLowerCase()===path.toLowerCase());
 if(found>=0){selectFolder(found);return}
 selected=C.folders.length;
 C.folders.push({path,enabled:true,brand:true,auto:false,privacy:'private',title:'{game} | {duration} gameplay | Sneaky Squid',description:'{game} gameplay. {selection} #Shorts'});
 dirty=true;go(5)
}
function watchFolders(){
 heading('Choose where Studio finds recordings. New folders start in local-only mode.',btn('＋ Add folder',addFolder,'primary'));
 const f=C.folders[selected];
 const list=C.folders.map((x,i)=>'<div class="folderline '+(selected===i?'chosen':'')+'">'+row(sw('',x,'enabled',()=>{dirty=true;go(5)}),btn(fileName(x.path),()=>selectFolder(i),'grow'),small(x.enabled?'Enabled':'Paused'))+small(x.path)+'</div>').join('');
 const remove=()=>{if(confirm('Remove this folder from Studio? Files stay in place.')){C.folders.splice(selected,1);selected=0;dirty=true;go(5)}};
 const rules=f?card('Source rules',p(f.path)+field('Game name',f,'game','text',null,'placeholder="Use folder name"')+sw('Include subfolders',f,'recursive')+sw('Render existing clips for review',f,'existing')+small('Existing clips always require approval. Only MP4 recordings are monitored.')+field('Game preset',f,'preset',['Default',...Object.keys(C.presets)])+sw('Apply branding',f,'brand')+row(saveBtn(),btn('Remove folder',remove))):card('Source rules',blank('No source selected','Add a game folder to choose its name, preset and subfolders.'));
 section.innerHTML+=grid(card('Recording folders',autoswitch(false)+small(S.watching?S.monitor:'Monitoring is paused')+(list||blank('No folders yet','Select a specific game folder to avoid scanning unrelated recordings.',btn('Browse folders',addFolder)))) ,rules)+card('Gaming mode',sw('Pause rendering during games',C,'gaming')+field('Game processes',C,'games','text',null,'placeholder="r5apex.exe, game.exe"')+row(saveBtn(),toPage('Upload rules →',6)))
}
function autoUploads(){
 heading('Decide which monitored folders can send new recordings to YouTube.',toPage('Watch folders',5),toPage('Scheduler',7));
 const f=C.folders[selected];
 const folders=C.folders.map((x,i)=>line(fileName(x.path),x.enabled?(x.auto?'Uploads allowed • '+x.privacy:'Local only'):'Monitoring disabled',btn('Edit',()=>selectFolder(i),selected===i?'selected':''))).join('');
 const policy=card('Upload policy',autoswitch(true)+sw('Require approval for each clip',C,'approval')+small('Unattended permission expires after one hour. Local monitoring stays on. Require review for mixed audiences. Duplicates are skipped. Clips over three minutes need review.')+saveBtn());
 const form=f?card('Rules for '+fileName(f.path),small(f.path)+sw('Allow automatic uploads',f,'auto')+field('Privacy',f,'privacy',priv)+field('Audience for every automatic upload',f,'audience',audiences)+field('Title template',f,'title')+field('Description',f,'description','area')+small('Available fields   {game}  {duration}  {recorded}  {selection}')+sw('Recycle verified uploads',f,'clean')+small('Global cleanup in Settings is '+(C.cleanup?'on.':'off. Both switches must be on for unattended cleanup.'))+row(saveBtn(),toPage('Cleanup settings',12))):card('Folder rules',blank('Add a source first','Choose a recording folder before allowing uploads.',toPage('Choose folders',5)));
 section.innerHTML+='<div class="grid"><div class="stack">'+account()+policy+'</div><div class="stack">'+card('Upload sources',folders||p('No monitored folders.'))+form+'</div></div>'
}
const cancelBtn=r=>btn('Cancel schedule',async()=>{await api('cancel',r.digest);await refresh();go(page)});
function scheduler(){
 heading('Plan send times in local time. Keep Studio running and signed in for scheduled uploads.',toPage('Review queue',4));
 const planned=S.rows.filter(r=>r.whenAt).sort((a,b)=>a.whenAt-b.whenAt);
 const ready=S.rows.filter(r=>r.state==='Ready'&&r.video&&!r.whenAt);
 const slots=planned.map(r=>line(local(r.whenAt),r.title+' • '+r.privacy,cancelBtn(r))).join('');
 section.innerHTML+=three(metric('Scheduled',planned.length,'Current session'),metric('Awaiting review',ready.length,'Available for scheduling'),metric('Next send',planned.length?new Date(planned[0].whenAt*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}):'—','Earliest requested time'))+
 grid(card('Upcoming uploads',slots||blank('Calendar is clear','Review a finished Short below and pick a date and time.')),card('Timing rules',field('Auto uploads from',C,'firstText','datetime-local',x=>{C.first=x?Date.parse(x)/1000:0;dirty=true})+field('Daily limit',C,'limit','number',null,'min=1 max=100')+field('Minimum interval (min)',C,'interval','number',null,'min=0 max=1440')+small('Limits apply to all uploads. Saving settings pauses monitoring and cancels pending automatic sends.')+saveBtn()))+
 card('Ready to schedule',ready.map(r=>line(r.title||fileName(r.source),r.privacy,btn('Review & schedule',()=>review(r)))).join('')||p('Finished clips will appear here.'))
}
function analytics(){
 heading('YouTube channel statistics and up to 50 recent uploads. A dash means unavailable.',toPage('Local upload history',10));
 section.innerHTML+=grid(account(),card('Local activity',small('API requests estimated by Squid Studio today')+'<div class="number">'+esc(S.api)+'</div>'))+overview()
}
function highlights(){
 heading('Find moments with motion and audio peaks, then send your picks to the editor.',btn('Choose recording',async()=>{const keys=await api('pick','mp4');if(keys.length){await refresh();await load(keys[0],3)}},'primary'));
 const libraryList=S.library.map(f=>line(f.name,f.game,btn('Select',()=>load(f.id,3),f.id===id?'selected':''))).join('');
 const stamp=ticket;
 section.innerHTML+=grid(card('Highlight finder',id?p(info.name)+'<video controls id="moment" src="'+id+'"></video>'+row(btn('Scan recording',scan,'primary'),toPage('Open editor',1)):blank('Select an MP4','Choose a recording or use a file from your library.')),card('Suggested moments','<div id="suggestions"></div>'))+card('Choose from library',libraryList||p('No recordings yet.'));
 function show(){
 const marks=analysis.marks;
 el('suggestions').innerHTML=marks?.length?marks.map(t=>line(new Date(t*1000).toISOString().slice(11,19),'Peak at '+t+' seconds',btn('Preview',()=>{let v=el('moment');v.currentTime=Math.max(0,t-3);v.play()}),btn('Add to edit',()=>{let end=Math.floor(info.duration*1000),a=Math.max(0,Math.min(end-10000,Math.floor(t*1000)-5000));let existing=ranges.findIndex(x=>x[0]===a);current=existing>=0?existing:ranges.push([a,Math.min(end,a+10000)])-1;toast('Clip '+(current+1)+' in editor');show()}))).join('')+item(btn('Edit ranges ('+ranges.length+')',()=>go(1),'primary')):p(marks?'No strong peaks detected. Choose a range in the editor.':'Run a local scan to see suggested moments here.')
 }
 async function scan(){el('suggestions').textContent='Scanning audio and motion…';try{const result=await api('analyze',id);if(ticket===stamp){analysis=result;show()}}catch(e){if(ticket===stamp)el('suggestions').textContent='Scan unavailable. Try a different recording.'}}
 show()
}
const videoLink=vid=>!/^[a-zA-Z0-9_-]{11}$/.test(vid)?small('Link cleared'):'<a target="_blank" rel="noreferrer" href="https://www.youtube.com/watch?v='+encodeURIComponent(vid)+'">YouTube ↗</a>';
function uploadHistory(){
 heading('Confirmed uploads from this Studio queue, including exports already recycled.',toPage('View storage',11));
 const sent=S.rows.filter(r=>r.state==='Uploaded').sort((a,b)=>b.stamp-a.stamp);
 section.innerHTML+=card('Published and private videos','<input type="search" id="findUpload" placeholder="Search title, file or channel"><div id="matches"></div>');
 const search=()=>{const q=el('findUpload').value.toLowerCase();el('matches').innerHTML=sent.filter(r=>[r.title,r.source,r.target,r.detail].join(' ').toLowerCase().includes(q)).map(r=>line(r.title||fileName(r.source),(r.stamp?local(r.stamp)+' • ':'')+(r.target||'Local record')+' • '+(r.video?'Local copy':'No local copy'),videoLink(r.detail.split(' ')[0]))).join('')||blank(sent.length?'No matches':'No uploads yet','Confirmed sends will appear here with a link to YouTube.')};
 el('findUpload').oninput=search;search()
}
function storage(){
 heading('Manage local exports. Original game recordings are excluded from cleanup.',btn('Open output folder',()=>api('folder')));
 const exports=S.rows.filter(r=>r.video),eligible=exports.filter(r=>r.state==='Uploaded');
 const total=xs=>(xs.reduce((n,r)=>n+(r.bytes||0),0)/1048576).toFixed(1)+' MB';
 section.innerHTML+=three(metric('Free disk space',S.free+' GB','Studio drive'),metric('Local exports',total(exports),exports.length+' files'),metric('Uploaded copies',total(eligible),eligible.length+' files pending eligibility checks'))+
 card('Recycle Bin',p('Automatic cleanup is '+(C.cleanup?'on':'off')+'. Only confirmed, unchanged exports can be recycled.')+toPage('Cleanup settings',12))+
 card('Files on disk',exports.sort((a,b)=>b.bytes-a.bytes).map(r=>line(fileName(r.output),total([r])+' • '+r.state,btn('Play',()=>watchVideo(r.video)),r.state==='Uploaded'?btn('Recycle',async()=>{if(confirm('Move '+fileName(r.output)+' to the Recycle Bin?')){await api('recycle',r.digest);await refresh();go(11)}}):'')).join('')||p('No exported Shorts on disk.'))
}
function queueView(){
 heading('Review renders, check failed jobs and approve finished Shorts.',btn('Refresh',async()=>{await refresh();go(4)}),toPage('Scheduler',7));
 let jobs=S.rows.filter(r=>r.state!=='Uploaded');
 section.innerHTML+=card('Processing',row('<b>'+esc(S.phase)+'</b>','<progress id="jobProgress" max="100" value="'+S.progress+'"></progress>',small(S.waiting+' waiting')))+card('Active jobs and drafts',jobs.map(r=>line(r.title||fileName(r.source),r.state+' • '+r.detail,r.video?btn('Play',()=>watchVideo(r.video)):'',r.state==='Ready'&&r.video&&!r.whenAt?btn('Review & upload',()=>review(r),'primary'):'',r.whenAt?cancelBtn(r):'',['Failed','Interrupted'].includes(r.state)?btn('Retry',()=>api('retry',r.digest)):'')).join('')||blank('Queue is clear','Create a Short from your recordings.',toPage('Media library',2)))+toPage('Completed uploads →',10)
}

async function choose(){
 const ids=await api('pick','mp4');if(ids.length===1)load(ids[0]);else if(ids.length){await refresh();go(2)}
}
async function load(key,destination=1){if(key!==id){info=await api('info',key);id=key;ranges=[];current=0;analysis={}}await go(destination)}
window.ondragover=e=>e.preventDefault();window.ondrop=async e=>{
 e.preventDefault();if(!S||introActive||privacyBox.open)return;let files=[...e.dataTransfer.files];if(!files.length||!confirm('Copy dropped MP4 files into the Studio library? Use Add recordings to open in place.'))return;
 for(let f of files){toast('Importing '+f.name);let r=await fetch('drop',{method:'POST',headers:{'X-Studio':'1','X-File':encodeURIComponent(f.name)},body:f});if(!r.ok)throw Error(await r.json())}await refresh();go(2)
};
function library(){
 let picked={};section.innerHTML=card('Recordings',p('Drop MP4s to copy, or use Add recordings to open in place.')+btn('Queue selected • whole clips',()=>batch(Object.keys(picked).filter(k=>picked[k]),[null]),'primary')+S.library.map(f=>item(row(sw('',picked,f.id,()=>{}),'<span class="grow">'+esc(f.name)+small(f.game)+'</span>',btn('Edit',()=>load(f.id))))).join(''))
}
async function batch(ids,spans){
 if(!ids.length)return toast('Select recordings first');
 if(dirty&&!await save())return;
 await api('batch',null,{ids,ranges:spans});await refresh();go(4)
}
function watchVideo(key){modal('<video autoplay controls src="'+key+'"></video>')}
function review(r){
 let d={title:r.title,body:r.body,privacy:r.privacy,audience:audiences[0]},scheduled=page===7, noop=()=>{};
 async function send(op){
 if(op==='plan'){
 if(scheduled&&(!d.date||Date.parse(d.date)<=Date.now()))return alert('Choose a future date and time.');
 d.when=d.date?Date.parse(d.date)/1000:Date.now()/1000;
 if(!S.channel)return alert('Connect and verify your channel first.');
 if(!audiences.slice(1).includes(d.audience))return alert('Choose the audience for this Short.');
 d.channel=S.channel;
 d.confirmed=await approveUpload('YouTube • '+d.channel+'\n'+d.privacy+' • '+d.audience+'\n\n'+d.title+'\n'+d.body+'\n\n'+local(d.when)+' or later, subject to limits.\nAutomatic cleanup '+(C.cleanup?'ON':'OFF')+' • Exit Studio to cancel pending schedules.');
 if(!d.confirmed)return}
 await api(op,r.digest,d);dlg.close();await refresh();go(page)
 }
 modal('<h2>Review Short</h2><video controls src="'+r.video+'"></video>'+field('Title',d,'title','text',noop)+field('Description',d,'body','area',noop)+field('Privacy',d,'privacy',priv,noop)+field('Audience',d,'audience',audiences,noop)+field(scheduled?'Schedule for':'Optional schedule',d,'date','datetime-local',noop)+row(btn('Save draft',()=>send('edit')),btn(scheduled?'Review schedule':'Review upload',()=>send('plan'),'primary')))
}
function exportControls(o){
 return sw('Branding',o,'brand')+sw('Mute audio',o,'mute')+field('Volume %',o,'volume','number',null,'min="0" max="200"')+sw('Normalize',o,'norm')+sw('Local captions',o,'captions')+sw('Reframe facecam',o,'face')+field('Width',o,'size',['1080','720'])+field('FPS',o,'fps',['Source','30','60'])+field('Quality',o,'quality',['High','Standard'])+field('Encoder',o,'gpu',['Auto','CPU','nvenc','qsv','amf'])
}
function editor(){
 if(!id){section.innerHTML=card('Open an MP4',p('Choose a recording to preview, trim and find highlights.')+btn('Browse library',()=>go(2)));return}
 let film=new Image(),o=C.options,stamp=ticket,duration=Math.floor(info.duration*1000),v,strip,vertical,drag=null;
 $('h1').textContent=info.name;
 const seek=t=>{v.currentTime=Math.min(info.duration,Math.max(0,t))};
 function add(t){let a=Math.max(0,Math.min(duration-10000,Math.floor(t*1000)));ranges.push([a,Math.min(duration,a+10000)]);current=ranges.length-1;seek(a/1000);fields()}
 async function analyze(){
 el('marks').textContent='Checking motion and audio locally…';let result=await api('analyze',id);if(stamp!==ticket)return;analysis=result;
 if(ticket!==stamp)return;
 el('marks').innerHTML=small('Review suggestions • audio peaks and motion')+row(...analysis.marks.map(t=>btn('+ '+t+'s',()=>add(Math.max(0,t-5)))));draw()
 }
 function fields(){
 let h=ranges[current];
 el('fields').innerHTML=row(...ranges.map((r,i)=>btn('Clip '+(i+1),()=>{current=i;seek(r[0]/1000);fields()},i===current?'selected':'')))+(h?row(...['Start','End'].map((label,i)=>'<span>'+label+' <input class="range" type="number" step=".001" value="'+h[i]/1000+'" data-change="'+bind(x=>{h[i]=Math.round(Number(x.value)*1000);seek(h[i]/1000);fields()})+'"></span>'),esc(((h[1]-h[0])/1000).toFixed(3))+' s',btn('Remove',()=>{ranges.splice(current,1);current=0;fields()})):small('Whole recording • '+info.duration.toFixed(2)+' s'))+btn('Queue '+(ranges.length||1)+' Short'+(ranges.length>1?'s':''),()=>{
 if(ranges.some(([a,b])=>a<0||b>duration||b<=a||b-a>180000))return alert('Each selection must be within the recording and at most 180 seconds.');
 batch([id],ranges.length?ranges:[null])},'primary');draw()
 }
 function draw(){
 const c=strip.getContext('2d'),w=strip.width,h=strip.height,X=t=>t*w/duration;
 c.clearRect(0,0,w,h);if(film.naturalWidth)c.drawImage(film,0,0,w,71);c.fillStyle='#73989c';let wave=analysis.wave||[];
 wave.forEach((x,i)=>c.fillRect(i*w/wave.length,96-x*23,Math.max(1,w/wave.length-1),2+x*46));
 ranges.forEach(([a,b],i)=>{c.fillStyle=i===current?'#98ff4244':'#00bcff40';c.fillRect(X(a),0,X(b-a),h);c.fillStyle=i===current?C.accent:'#42d2ea';for(let t of [a,b])c.fillRect(X(t)-6,0,12,h);c.font='bold 20px Segoe UI';c.fillText(i+1,X(a)+12,24)});
 c.fillStyle='white';c.fillRect(X(v.currentTime*1000),0,3,h)
 }
 section.innerHTML='<div class="editor">'+card('Source','<video id="source" preload="auto" controls src="'+id+'"></video>'+row(btn('◀ Frame',()=>{v.pause();seek(v.currentTime-1/info.fps)}),btn('Frame ▶',()=>{v.pause();seek(v.currentTime+1/info.fps)}),btn('Smart highlights',analyze))+small(info.w+' × '+info.h+' • '+info.fps.toFixed(2)+' fps • '+info.codec+' • '+(info.offset===null?'No audio':'Audio stream starts '+info.offset+' ms relative to video'))+'<div id="marks"></div>')+card('Short layout','<canvas width="360" height="640" id="vertical"></canvas>'+small('Approximate preview. Play the rendered file in Queue to verify effects.'))+'<div class="card inspector"><h2>Clip settings</h2>'+exportControls(o)+btn('Branding studio',()=>go(9))+saveBtn()+'</div><div class="card timeline">'+row(btn('Whole clip',()=>{ranges=[];current=0;fields()}),btn('＋ Add range',()=>add(v.currentTime)),btn('Mark highlight  M',()=>add(Math.max(0,v.currentTime-5))),btn('Check quality & sync',()=>alert('Stream timestamp difference: '+(info.offset??'no audio')+' ms. This does not measure perceived sync. Review playback before publishing.')))+'<canvas id="strip" width="1100" height="120"></canvas><div id="fields"></div></div></div>';
 v=el('source');strip=el('strip');vertical=el('vertical');let logo=new Image();logo.src='channel-logo.jpg';
 v.onloadedmetadata=()=>{if(v.currentTime===0)v.currentTime=ranges[current]?.[0]/1000||0.025};v.onerror=()=>toast('Preview codec unavailable in Edge. FFmpeg may still convert this MP4.');
 function paint(){
 if(stamp!==ticket||!v.isConnected)return;
 if(v.readyState>=2||film.naturalWidth){
 let ctx=vertical.getContext('2d'),h=Math.min(640,360*info.h/info.w),w=h*info.w/info.h;
 const frame=(...args)=>v.readyState>=2?ctx.drawImage(v,...args):ctx.drawImage(film,0,0,160,90,...args);
 ctx.fillStyle=o.color||'#15252a';ctx.fillRect(0,0,360,640);
 if(!o.background||o.background==='Blur'){ctx.filter='blur(17px) brightness(65%)';frame(-400,-30,1160,700);ctx.filter='none'}
 frame((360-w)/2,(640-h)/2,w,h);
 if(o.brand&&h<300&&logo.naturalWidth){ctx.drawImage(logo,147,70,66,66);ctx.fillStyle='white';ctx.font='bold 21px Segoe UI';ctx.textAlign='center';ctx.fillText(o.name||'Sneaky Squid',180,475);ctx.fillStyle='#ff3131';ctx.fillRect(124,491,112,32);ctx.fillStyle='white';ctx.font='bold 16px Segoe UI';ctx.fillText(o.cta||'Subscribe',180,513)}
 draw()}
 setTimeout(paint,v.paused?250:50)
 }
 const at=e=>Math.max(0,Math.min(duration,Math.round((e.clientX-strip.getBoundingClientRect().left)*duration/strip.clientWidth)));
 strip.onpointerdown=e=>{strip.setPointerCapture(e.pointerId);let t=at(e),best=14*duration/strip.clientWidth;drag=null;ranges.forEach((r,i)=>r.forEach((v,j)=>{if(Math.abs(v-t)<best){best=Math.abs(v-t);current=i;drag=j}}));seek(t/1000)};
 strip.onpointermove=e=>{if(!strip.hasPointerCapture(e.pointerId))return;let t=at(e);seek(t/1000);if(drag!==null)ranges[current][drag]=t;draw()};
 strip.onpointerup=()=>{drag=null;fields()};fields();paint();
 const sourceId=id;
 if(info.duration<301)api('strip',sourceId).then(data=>{if(stamp===ticket&&data){film.onload=()=>{draw();let c=document.createElement('canvas');c.width=160;c.height=90;c.getContext('2d').drawImage(film,0,0,160,90,0,0,160,90);v.poster=c.toDataURL()};film.src='data:image/jpeg;base64,'+data}}).catch(()=>{});
 if(info.duration<=180&&!analysis.wave)analyze()
}
document.onkeydown=e=>{if(!introActive&&e.key.toLowerCase()==='m'&&el('source')&&!/INPUT|TEXTAREA/.test(e.target.tagName))Array.from(document.querySelectorAll('button')).find(b=>b.textContent.startsWith('Mark highlight'))?.click()};
function picker(o,k,label){return row(btn(label,async()=>{let path=await api('pick',k);if(path){o[k]=path;dirty=true;go(page)}}),small(o[k]?.split('\\').pop()||'Default'),btn('Reset',()=>{delete o[k];dirty=true;go(page)}))}
function branding(){
 let o=C.options;o.box??=[0,0,20,20];o.name??='Sneaky Squid';o.handle??='@Sneaky_squid69';o.cta??='Subscribe';
 section.innerHTML=grid(card('Branding studio',sw('Show branding',o,'brand')+picker(o,'logo','Change logo')+field('Channel',o,'name','text',null,'maxlength=16')+field('Handle',o,'handle','text',null,'maxlength=20')+field('Button',o,'cta','text',null,'maxlength=12')+sw('Fade in overlay',o,'animate')+field('Background',o,'background',['Blur','Solid','Gradient','Image'])+field('Color',o,'color','color')+picker(o,'image','Choose image')+saveBtn()),card('Facecam & presets',sw('Copy facecam into upper band',o,'face')+small('Choose source rectangle in percent. Disable branding if the logo overlaps.')+['Left','Top','Width','Height'].map((x,i)=>field(x+' %',o.box,i,'number')).join('')+btn('Detect face in first frame',detect)+item(p('Presets include the current export and overlay options.'))+btn('Save as game preset',async()=>{let n=prompt('Preset name');if(n&&/^[a-z0-9 _-]+$/i.test(n)){C.presets[n]=structuredClone(o);await save();branding()}})+row(...Object.keys(C.presets).map(n=>btn(n,()=>{C.options=structuredClone(C.presets[n]);dirty=true;branding()})))))
}
async function detect(){
 if(!id)return alert('Choose a recording first');
 if(!('FaceDetector' in window))return alert('Face detection unavailable in this browser. Set the rectangle manually.');
 let v=document.createElement('video');v.src=id;await new Promise((resolve,reject)=>{v.onloadeddata=resolve;v.onerror=reject});
 let faces=await new FaceDetector().detect(v);if(!faces.length)return alert('No face found at start of clip');
 let b=faces[0].boundingBox;C.options.box=[b.x/v.videoWidth,b.y/v.videoHeight,b.width/v.videoWidth,b.height/v.videoHeight].map(n=>Math.floor(n*100));dirty=true;branding()
}
function settings(){
 const change=()=>{dirty=true;theme()},themes=['Dark','Liquid Glass Dark','Light','Liquid Glass Light','System'];
 section.innerHTML=master()+'<div class="themes">'+themes.map((t,i)=>'<button class="'+(C.theme===t?'selected':'')+'" data-action="'+bind(()=>{C.theme=t;change();settings()})+'"><div style="background:'+['#171b20','linear-gradient(35deg,#10232a,#138060,#061626)','#fff','linear-gradient(35deg,#fff,#9fe8fa)','linear-gradient(135deg,#181d22 50%,#fff 50%)'][i]+'"></div>'+t+'</button>').join('')+'</div>'+grid(card('Appearance',field('Accent color',C,'accent','color',change)+field('Panel opacity',C,'opacity','range',change,'min="45" max="100"')+field('Blur',C,'blur','range',change,'max="42"')+sw('Animations',C,'animations',change)+sw('Performance mode',C,'performance',change)+item('<h3>Preferences</h3>')+row(btn('Preview welcome page',()=>showIntro(true)),btn('Back up settings',()=>api('backup')),btn('Restore',async()=>{if(confirm('Load only your trusted settings backup. Review before saving.')){let d=await api('restore');if(d){C=d;change();settings()}}}))+picker(C,'model','Local Whisper model')+small('Use a trusted whisper.cpp .bin file. No automatic download.')+saveBtn()),card('Windows integration',sw('Start with Windows',C,'startup')+sw('Right-click MP4 shortcut',C,'menu')+sw('Desktop notifications',C,'notify')+sw('Check GitHub Releases on launch',C,'updates')+row(btn('Check for updates',()=>api('updates')),'<a target="_blank" rel="noreferrer" href="https://github.com/kjsheyamsundar/gaming-shorts-gui/releases">Releases ↗</a>')+'<p id="update">'+esc(S.updates)+'</p>'+small('Squid Studio 0.1.2 preview • Close window to keep running in tray. Exit stops Studio.')+btn('Keyboard shortcuts',()=>alert('M • Mark highlight in the editor. Drag the timeline handles to trim.'))+row(btn('Folder rules',()=>go(6)),saveBtn())))+account()
}
let introActive=false,introPreview=false,introWaiting=false,joining=false;
const introPanel=which=>{
 for(const name of ['options','setup','wait'])el('intro-'+name).hidden=name!==which;
 el('intro-feedback').hidden=true;
};
function showIntro(preview=false){
 introActive=true;introPreview=preview;
 document.body.classList.add('welcoming');
 el('welcome').hidden=false;
 el('intro-skip').textContent=preview?'Back to Settings':'Continue without signing in';
 introPanel('options');
 if(preview){
  el('intro-feedback').hidden=false;
  el('intro-feedback').textContent='Preview only. Your current account and settings will stay unchanged.';
 }
 el('intro-google').focus({preventScroll:true})
}
async function leaveIntro(){
 if(!introActive||joining)return;
 joining=true;
 try{
  if(!introPreview&&S.welcome)await api('welcomeDone');
  introActive=false;introWaiting=false;
  el('welcome').hidden=true;document.body.classList.remove('welcoming');
  if(!introPreview){if(S.open)await load(S.open);else await go(0)}
 }finally{joining=false}
}
function introStatus(){
 if(!introActive||introPreview)return;
 if(S.channel||!S.welcome){leaveIntro();return}
 if(S.connecting){introWaiting=true;introPanel('wait')}
 else if(introWaiting){
  introWaiting=false;introPanel('setup');
  el('intro-feedback').textContent=S.message||'Sign-in did not finish. Try again or go back to edit locally.';
  el('intro-feedback').hidden=false
 }
}
el('intro-google').onclick=()=>{
 introPanel('setup');el('intro-authorize').disabled=introPreview;
 if(introPreview){
  el('intro-feedback').textContent='Sign-in is disabled in this preview.';
  el('intro-feedback').hidden=false
 }
 el('intro-remember').focus()
};
el('intro-back').onclick=()=>{if(!joining)showIntro(introPreview)};
el('intro-skip').onclick=leaveIntro;
el('intro-setup').onsubmit=async event=>{
 event.preventDefault();
 if(introPreview||joining||introWaiting||!introActive||S.connecting)return;
 if(S.revocationPending)return alert('Continue without signing in and review Google permissions on the dashboard first.');
 joining=true;
 const button=el('intro-authorize');button.disabled=true;button.textContent='Opening Google…';
 try{
  const started=await api('connect',null,{remember:el('intro-remember').checked});
  if(!started){el('intro-feedback').hidden=false;el('intro-feedback').textContent='No client selected. Choose your desktop client JSON to continue.';return}
  introWaiting=true;introPanel('wait')
 }finally{
  joining=false;button.disabled=false;button.textContent='Continue to Google'
 }
};
for(let i=0;i<83;i++){
 const bar=document.createElementNS('http://www.w3.org/2000/svg','rect');
 const h=4+34*Math.abs(Math.sin(i*1.84)*Math.cos(i*.24)*Math.sin(i*.47));
 bar.setAttribute('x',55+i*4.35);bar.setAttribute('y',439-h/2);bar.setAttribute('width',2.5);bar.setAttribute('height',h);bar.setAttribute('rx',1.2);
 bar.setAttribute('fill',i>10&&i<67?'#b3fa80':'#5f8a96');el('audio-bars').append(bar)
}

const privacyBox=el('policy-box');
async function showPolicy(required=false){
 const receipt=await api('policy');
 const response=await fetch('privacy.html',{cache:'no-store'});
 if(!response.ok)throw Error('Unable to load privacy policy. Restart Studio.');
 const html=await response.text();
 const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(html)));
 if(Array.from(hash,v=>v.toString(16).padStart(2,'0')).join('')!==receipt.version)throw Error('Policy changed. Restart Studio.');
 el('policy-text').innerHTML=html;
 el('policy-text').scrollTop=0;
 el('consent-fields').hidden=!required;
 el('policy-revoke').hidden=!required||!receipt.remembered;
 el('policy-revoke').onclick=async()=>{
  if(!confirm('Remove the saved sign-in and YouTube links, and revoke all Google permissions for this project? Your local recordings and YouTube videos will stay.'))return;
  const result=await api('disconnect',null,{confirm:true});
  el('policy-revoke').hidden=true;
  alert(result.revoked?'Google revocation confirmed.':'Local sign-in cleared. Verify revocation using the Google permissions link in the policy.')
 };
 el('policy-close').textContent=required?'Decline and exit':'Close';
 el('policy-accept').hidden=!required;
 el('policy-check').checked=false;
 el('policy-accept').disabled=true;
 el('policy-check').onchange=()=>el('policy-accept').disabled=!el('policy-check').checked;
 privacyBox.oncancel=event=>{if(required)event.preventDefault()};
 el('policy-close').onclick=async()=>{
  if(!required){privacyBox.close();return}
  await api('exit');window.close()
 };
 el('policy-accept').onclick=async()=>{
  if(!required||!el('policy-check').checked)return;
  el('policy-accept').disabled=true;
  try{
   await api('accept',null,{version:receipt.version,agree:true});
   privacyBox.close();await boot()
  }catch(err){el('policy-accept').disabled=false;alert(err.message)}
 };
 privacyBox.showModal();
 el('policy-text').focus()
}
for(const button of document.querySelectorAll('.open-policy'))button.onclick=()=>showPolicy();
const audiences=['Choose audience','Not made for kids','Made for kids'];
const permissionsLink='<a href="https://security.google.com/settings/security/permissions" target="_blank" rel="noreferrer">Google permissions ↗</a>';
const warningHTML='<p class="yt-notice">By clicking &apos;upload,&apos; you certify that the content you are uploading complies with the YouTube Terms of Service (including the YouTube Community Guidelines) at <a target="_blank" rel="noreferrer" href="https://www.youtube.com/t/terms">https://www.youtube.com/t/terms</a>. Please be sure not to violate others’ copyright or privacy rights.</p>';
function approveUpload(summary){
 const box=el('upload-box');
 if(box.open)return Promise.resolve(false);
 el('upload-summary').textContent=summary;
 el('upload-notice').innerHTML=warningHTML;
 el('upload-confirmed').checked=false;
 const yes=el('upload-yes');
 yes.disabled=true;
 el('upload-confirmed').onchange=()=>yes.disabled=!el('upload-confirmed').checked;
 return new Promise(resolve=>{
  box.onclose=()=>resolve(box.returnValue==='upload'&&el('upload-confirmed').checked);
  box.returnValue='';
  el('upload-no').onclick=()=>box.close('cancel');
  yes.onclick=()=>{if(!yes.disabled)box.close('upload')};
  box.showModal();box.scrollTop=0
 })
}
async function startAuto(){
 const {settings:c,scope,channel,template}=await api('watchReview');
 const folders=c.folders.filter(f=>f.enabled&&f.auto===true);
 const unattended=c.approval===false;
 const summary=folders.map(f=>[f.path+(f.recursive?' (including subfolders)':''),
  'Visibility • '+f.privacy+'  /  Audience • '+(f.audience||'Review each clip'),
  'Title • '+(f.title||template.title),'Description • '+(f.description||template.description),
  'Recycle confirmed export • '+(c.cleanup&&f.clean?'Yes':'No')].join('\n')).join('\n\n');
 const details=channel+'\n\n'+summary+'\n\nDaily limit '+c.limit+' • '+c.interval+' min between uploads.'+
  (c.first?' Earliest send '+local(c.first)+'.':'')+
  '\nNew recordings only. Existing files need manual approval. Other enabled folders are local only.';
 if(unattended){
  if(!await approveUpload('Allow unattended uploads to YouTube for one hour?\n'+details+
   '\n\nEach new qualifying MP4 will be sent without another prompt. Use only folders where every clip fits the audience above. Stop automatic uploads to cancel waiting automatic sends.'))return
 }else if(!confirm('Monitor for one hour with review required before every upload?\n'+details+'\nLocal monitoring continues afterward.'))return;
 await api('watch','auto',{confirmed:true,scope})
}
async function revokeAccess(){
 if(!confirm('Stop monitoring, cancel all pending uploads, revoke Google access and clear the local sign-in, cached channel data and YouTube links? This can revoke all permissions for apps sharing this Google project. Local recordings, exports, drafts and duplicate protection stay. Nothing is deleted on YouTube.'))return;
 const result=await api('disconnect',null,{confirm:true});
 await refresh();await go(page);
 if(!result.revoked)modal('<h2>Finish in Google Account</h2>'+p('Local sign-in and YouTube data cleared. Google did not confirm revocation. Remove access from your Google account before reconnecting.')+permissionsLink)
}
function reminder(){
 if(!S.revocationPending)return '';
 return p('Google revocation is unconfirmed. Check your permissions before signing in again.')+row(permissionsLink,btn('I checked Google permissions',async()=>{
  if(confirm('Have you checked that Google access is removed?')){await api('clearReminder');await refresh();go(page)}
 }))
}

async function boot(){C=await api('cfg');theme();await refresh();
 if(S.welcome){showIntro();introStatus()}else if(S.open)await load(S.open);else go(0);
 setInterval(async()=>{try{
 let last=S;await refresh();
 if(introActive){introStatus();return}
 if(!dirty&&!dlg.open&&!el('upload-box').open&&!privacyBox.open&&([0,4,8,10,11].includes(page)||(last.connecting!==S.connecting||last.saved!==S.saved||last.channel!==S.channel||last.auto!==S.auto||last.watching!==S.watching||page===7&&last.pending!==S.pending)&&[5,6,7,12].includes(page))&&(last.connecting!==S.connecting||last.saved!==S.saved||last.channel!==S.channel||last.refreshing!==S.refreshing||last.analytics.refreshed!==S.analytics.refreshed||last.analytics.attempt!==S.analytics.attempt||last.message!==S.message||last.phase!==S.phase||last.waiting!==S.waiting||last.rows.length!==S.rows.length||last.auto!==S.auto||last.watching!==S.watching||last.pending!==S.pending)){let scroll=$('main').scrollTop;go(page);$('main').scrollTop=scroll}
 }catch{el('activity').textContent='Studio offline • reopen from launcher'}},1500)}
(async()=>{
 try{
  if((await api('policy')).accepted)await boot();
  else await showPolicy(true);
 }catch(error){alert('Unable to start Squid Studio. '+error.message)}
})();
