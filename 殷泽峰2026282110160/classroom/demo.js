// 殷泽峰 2026282110160 · 武汉大学开源软件与技术课程 2026
'use strict';
const $ = id => document.getElementById(id);
const paths = {
 book:'M12 6Q7 3 2 5V19Q7 17 12 20Q17 17 22 19V5Q17 3 12 6V20',
 full:'M3 9V3H9M15 3H21V9M21 15V21H15M9 21H3V15',
 external:'M14 3H21V10M21 3L10 14M9 5H4V20H19V15',
 play:'M7 4L20 12L7 20Z',pause:'M7 5V19M17 5V19',reset:'M3 4V10H9M3 10A9 9 0 1 1 5 18',
 upload:'M4 15V20H20V15M12 16V3M6 9L12 3L18 9',download:'M4 15V20H20V15M12 3V16M6 10L12 16L18 10',
 search:'M18 10A7.5 7.5 0 1 1 3 10A7.5 7.5 0 1 1 18 10M16 16L21 21',
 trash:'M3 6H21M9 6V3H15V6M6 6L7 21H17L18 6M10 10V17M14 10V17',
 save:'M4 4H16L20 8V20H4ZM8 4V10H15V4M8 20V14H16V20',
 close:'M6 6L18 18M6 18L18 6',check:'M4 12L10 18L20 6',
 good:'M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12M7 12L11 16L17 9',
 info:'M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12M12 11V17M12 7V7.5',
 arrow:'M4 12H20M14 6L20 12L14 18'
};
function icon(k){
 const ns='http://www.w3.org/2000/svg',s=document.createElementNS(ns,'svg'),p=document.createElementNS(ns,'path');
 for(const [a,b] of Object.entries({viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':k==='pause'?4:1.8,'stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':true}))s.setAttribute(a,b);
 p.setAttribute('d',paths[k]);s.append(p);return s;
}
document.querySelectorAll('[data-i]').forEach(el=>el.prepend(icon(el.dataset.i)));
function node(tag,text,cls=''){const e=document.createElement(tag);e.textContent=text;e.className=cls;return e}
const guided=location.search==='?demo';
$('tools').hidden=$('manage').hidden=guided;
$('guided').hidden=document.querySelector('.steps').hidden=$('notes').hidden=!guided;
let libraries=[],editing=false;
const steps=[
 ['文件级查重','上传改名副本','先导入借阅须知，再只改文件名。两份文件的 SHA-256 完全一致，系统自动拒绝重复原件。'],
 ['正文级查重','上传 HTML 版','把原文改成 HTML。文件字节不同，提取正文、统一 Unicode 并移除空白后内容一致。这里选择跳过，也可以在工作台保留两份。'],
 ['相似度检测','把借期改为 31 天','只改一个数字。系统按连续三个字符统计词频，再计算余弦相似度。达到 80% 就提示，保留两份供人工核对。']
];
const fmtNames={txt:'文本解码',md:'保留 Markdown 标记',html:'HTMLParser',htm:'HTMLParser',json:'JSON 解析',csv:'CSV 解析',docx:'Word XML 解析',pdf:'pypdf 文本层'};
let files=[],cid=null,rows=[],all=[],doc=null,step=0,busy=false,auto=false,timer=0,dirty=false,baseline,previewIndex=0;
const hasLib=()=>cid!==null;
function notice(msg,mode='good'){
 $('notice').classList.toggle('bad',mode==='bad');
 $('notice').replaceChildren(icon(mode==='good'?'good':'info'),node('span',msg));
}
const docURL=id=>'/api/documents/'+id;
const listURL=()=>'/api/corpora/'+cid+'/documents';
async function api(path,method='GET',body){
 const r=await fetch(path,{method,cache:'no-store',headers:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
 const data=await r.json();
  if (data.duplicate === 'text' && !guided && !body.keep_text) {
    if (confirm(body.filename+' · '+data.error+'。原文件不同。\n确定：保留两份原件\n取消：跳过本次导入'))
      return api(path,method,{...body,keep_text:true});
    throw new Error('正文重复，已跳过');
  }
 if(!r.ok){const e=new Error(data.error||'请求失败，请重试');e.duplicate=data.duplicate;e.status=r.status;throw e}
 return data;
}
async function sampleBytes(i){
 const r=await fetch('/samples/'+i,{cache:'no-store'});if(!r.ok)throw Error('样例读取失败');return new Uint8Array(await r.arrayBuffer());
}
function bytes(s){return Uint8Array.from(atob(s),v=>v.charCodeAt(0))}
function b64(arr){let s='';for(let i=0;i<arr.length;i+=8192)s+=String.fromCharCode(...arr.subarray(i,i+8192));return btoa(s)}
async function importOne(name,arr){return api(listURL(),'POST',{filename:name,data:b64(arr)})}
function badge(format){return node('span',format.toUpperCase(),'doc '+format)}
const plainName=n=>n.replace(/^\d\d-/,'').replace(/\.[^.]+$/,'');
const isSample=(r)=>files.some(f=>f.name===r.title);
function paintSteps(){
 const list=document.querySelector('.steps');list.replaceChildren();
 steps.forEach(([label],i)=>{
  const li=node('li','',i===step?'now':i<step?'done':'');
  const n=node('i',i<step?'':i+1);if(i<step)n.append(icon('check'));
  if(i===step)li.setAttribute('aria-current','step');
  li.append(n,label);list.append(li);
 });
 $('next').replaceChildren(step===steps.length?icon('reset'):icon('arrow'),step===steps.length?'再演示一轮':steps[step][1]);
 $('auto').replaceChildren(icon(auto?'pause':'play'),auto?'暂停演示':step>0&&step<steps.length?'继续自动演示':'自动演示');
 $('next').disabled=busy||!files.length;
 $('auto').disabled=!files.length||(busy&&!auto);
 for(const id of ['upload','search','again'])$(id).disabled=busy;
 $('q').disabled=busy;
 $('remove').hidden=!doc?.id;
 $('remove').disabled=busy;
 $('download').disabled=busy||!doc;
 $('save').disabled=busy||!dirty||!doc?.id;
 $('title').readOnly=$('content').readOnly=busy||!doc?.id;
 $('save').hidden=!doc?.id||!dirty;
 $('rows').inert=busy;

 for(const id of ['local','create','libraries','verify'])$(id).disabled=busy;
 $('rename').disabled=$('drop').disabled=busy||!cid;
 $('verify').hidden=!doc?.id;
 if(!guided)$('save').hidden=!doc?.id;
}
function stop(){auto=false;clearTimeout(timer);paintSteps()}
function allowChange(){return !dirty||confirm('还有未保存的修改，确认放弃这些修改吗？')}
async function run(action,manual=true,guard=true){
 if(busy)return;
 if(manual)stop();
 if(guard&&!allowChange()){stop();return}
 busy=true;paintSteps();
 try{await action()}
 catch(e){stop();if(guided)$('summary').textContent=e.message;notice(e.message==='Failed to fetch'?'服务未连接，请确认启动窗口仍在运行。':e.message,'bad')}
 finally{busy=false;paintSteps()}
}
function renderRows(){
 $('total').textContent=($('q').value?rows.length+' / '+all.length:all.length)+' 份';
 $('rows').replaceChildren();
 if(!rows.length)$('rows').append(node('div',all.length?'没有匹配的资料，清空关键词可查看全部。':'暂无文档，可导入本地文件。','empty'));
 for(const r of rows){
  const btn=node('button','','item'+((doc?.id?r.id===doc.id:r.filename===doc?.filename)?' active':''));
  btn.type='button';btn.title=r.title;btn.setAttribute('aria-pressed',btn.classList.contains('active'));
  btn.append(badge(r.format),node('span',isSample(r)?plainName(r.title):r.title,'name'),node('span',r.id?r.characters+' 字符':(r.bytes/1024).toFixed(1)+' KB','size'));
  btn.onclick=()=>run(async()=>{await show(r);if(r.id)notice('已从 SQLite 读取「'+r.title+'」，可直接编辑标题和正文。','info');else notice('入库前预览 · 已用原项目解析器读取文件，尚未写入数据库。','info')});
  $('rows').append(btn);
 }
 const list=$('rows'),active=list.querySelector('.active');
 if(active){
  const offset=active.getBoundingClientRect().top-list.getBoundingClientRect().top;
  if(offset<0||offset+active.offsetHeight>list.clientHeight)list.scrollTop+=offset;
 }
}
async function show(r){
 doc=!r?null:r.id?await api(docURL(r.id)):await api('/samples/'+r.index+'?preview=true');
 dirty=false;
 $('body').hidden=!doc;$('blank').hidden=!!doc;
 $('match').hidden=$('proof').hidden=true;
 if(doc){
  if(!doc.id)previewIndex=r.index;
  $('fileIcon').replaceChildren(badge(doc.format));$('title').value=doc.title;$('content').value=doc.content;
  $('content').scrollTop=0;
  $('meta').textContent=(doc.id?'来源 '+doc.filename:'样例预览')+'　·　'+fmtNames[doc.format];
  $('flag').textContent=doc.id?(doc.edited?'已修订 · 原件保留':'已入库 · 可编辑'):'入库前预览';
  $('count').textContent=Array.from(doc.content).length+' 字符';
  const q=$('q').value,ix=doc.content.toLowerCase().indexOf(q.toLowerCase());
  if(q&&ix>=0){
   const a=doc.content.slice(Math.max(0,ix-12),ix),b=doc.content.slice(ix+q.length,ix+q.length+30);
   $('match').replaceChildren('命中正文　'+a,node('mark',doc.content.slice(ix,ix+q.length)),b);$('match').hidden=false;
  }
 }
 renderRows();
}
async function refresh(query='',preferred=null){
 $('q').value=query;
 all=await api(listURL());rows=query?await api(listURL()+'?q='+encodeURIComponent(query)):all;
 await show(rows.find(r=>r.id===preferred)||rows[0]);
}
async function newLibrary(base='图书馆资料'){
 const libs=await api('/api/corpora');
 let name=base,k=1;while(libs.some(c=>c.name===name))name=base+' '+(++k);
 const c=await api('/api/corpora','POST',{name,description:'多格式数据抽取课堂演示'});
 cid=c.id;$('lib').textContent=c.name;
}
function highlightText(container,text,key){
 const pos=text.indexOf(key);
 if(pos<0){container.textContent=text;return}
 container.replaceChildren(text.slice(0,pos),node('mark',key),text.slice(pos+key.length));
}
function compareFiles(i,title,input){
 const right=$('incoming'),left=$('reference'),toggle=$('toggleHtml');
 $('originalName').textContent=files[0].name;
 $('incomingName').textContent=title;
 $('sideLabel').textContent=input?'本次上传':'待上传';
 const text=input?new TextDecoder().decode(input):baseline.content;
 left.textContent=baseline.content;
 right.textContent=text;
 toggle.hidden=i!==1;
 if(i===1){
  let source=true;
  function draw(){
   toggle.textContent=source?'查看正文':'查看源码';
   if(source)right.replaceChildren(node('mark','<p>'),text.slice(3,-4),node('mark','</p>'));
   else right.textContent=new DOMParser().parseFromString(text,'text/html').body.textContent;
  }
  toggle.onclick=()=>{source=!source;draw()};
  draw();
 }else if(i===2){
  highlightText(left,baseline.content,'30 天');
  highlightText(right,text,'31 天');
 }
 $('verdict').textContent=input?['仅文件名不同 · 原件相同','格式不同 · 抽取正文相同','借期变更 · 仅一处数字不同'][i]:'文件内容对照';
}
async function reset(){
 step=0;cid=null;
 baseline=await api('/samples/0?preview=true');
 if(!baseline.content.includes('30 天'))throw Error('请检查借阅须知中的借期。');
 compareFiles(0,'借阅须知副本.txt');
 $('trials').replaceChildren();
 for(const [i,title] of ['借阅须知副本.txt','借阅须知.html','借阅须知修订版.txt'].entries()){
  const row=node('div','','trial');
  row.append(node('small',steps[i][0]),node('strong',title),node('span',['只改文件名，原始字节不变','TXT 转为 HTML，正文不变','借期 30 天 → 31 天'][i]),node('b','待上传'));
  $('trials').append(row);
 }
 $('balance').textContent='原文预览';
 $('summary').textContent='每轮使用一个新库。首次点击将先导入原文，再上传改名副本。';
}
async function advance(){
 if(step===steps.length){await reset();return}
 const row=$('trials').children[step],title=row.querySelector('strong').textContent;
 const raw=await sampleBytes(0);
 if(!cid){
  await newLibrary('查重实验');
  await importOne(files[0].name,raw);
 }
 const before=(await api(listURL())).length;
 const encoded=new TextEncoder();
 const input=[raw,encoded.encode('<p>'+baseline.content+'</p>'),encoded.encode(baseline.content.replace('30 天','31 天'))][step];
 let result;
 try{
  const saved=await importOne(title,input);
  if(step!==2||!saved.comparison.includes('相似度'))throw Error('结果不符合预期，请确认已启动新版服务。');
  result=saved.comparison.match(/[0-9.]+%/)[0]+' · 两份均保留';
 }catch(e){
  if(!e.duplicate||e.duplicate!==['file','text'][step])throw e;
  result=step===0?'原件相同 · 自动拒绝':'正文相同 · 本次选择跳过';
 }
 const after=(await api(listURL())).length;
 if(after!==before+Number(step===2))throw Error('库内数量异常，请重来。');
 compareFiles(step,title,input);
 if(step===2)$('verdict').textContent+=' · '+result.split(' · ')[0]+' 相似';
 row.classList.add('tested');
 row.querySelector('b').textContent=result+'　'+before+' → '+after+' 份';
 $('balance').textContent='库内 '+after+' 份';
 $('summary').textContent=steps[step][2];
 step++;
 if(step===steps.length)stop();
}
async function tick(){
 await run(advance,false);
 if(auto)timer=setTimeout(tick,6500);
}
function review(names,action){
 stop();
 $('destination').textContent=(hasLib()?'目标库：'+$('lib').textContent:(guided?'将新建图书馆资料库':'将新建「我的资料」库'))+' · 共 '+names.length+' 份，确认后抽取正文并保存原件。';
 $('pending').replaceChildren(...names.map(name=>node('li',name)));
 $('commitImport').onclick=()=>{$('review').close();run(action)};
 $('review').showModal();
 $('cancelImport').focus();
}
$('cancelImport').onclick=()=>$('review').close();
$('next').onclick=()=>run(advance);
$('again').onclick=()=>run(reset);
$('auto').onclick=async()=>{
 if(auto){stop();return}
 if(busy)return;
 if(step===steps.length)await run(reset);
 auto=true;await tick();
};
$('query').onsubmit=e=>{
 e.preventDefault();
 run(async()=>{
  const term=$('q').value.trim();
  if(!hasLib()){notice('请先导入本地文件或新建语料库。','info');return}
  await refresh(term);notice(term?'检索“'+term+'” · 找到 '+rows.length+' 份文档。':'已显示全部 '+all.length+' 份文档。');
 });
};
$('q').oninput=()=>{stop();if(!$('q').value&&hasLib()&&!dirty)run(()=>refresh())};
for(const id of ['content','title'])$(id).oninput=()=>{
 stop();dirty=$('content').value!==doc.content||$('title').value!==doc.title;
 $('flag').textContent=dirty?'修改未保存':doc.edited?'已修订 · 原件保留':'已入库 · 可编辑';
 $('count').textContent=Array.from($('content').value).length+' 字符';
 $('match').hidden=$('proof').hidden=true;paintSteps();
};
$('save').onclick=()=>run(async()=>{
 const r=await api(docURL(doc.id),'PUT',{title:$('title').value,content:$('content').value});
 await refresh('',r.id);notice('保存成功，已从数据库重新读取。下载原件可查看修订前的文件。');
},true,false);
$('remove').onclick=()=>run(async()=>{
 if(!confirm('确认删除演示库中的「'+doc.title+'」？'))return;
 await api(docURL(doc.id),'DELETE');await refresh();notice('文档已删除。若要重新开始演示，请点击「重来」。');
},true,false);
$('download').onclick=()=>run(async()=>{
 const raw=doc.id?bytes((await api(docURL(doc.id)+'/source')).data):await sampleBytes(previewIndex);
 const url=URL.createObjectURL(new Blob([raw],{type:'application/octet-stream'}));
 const a=document.createElement('a');a.download=doc.filename;a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
 notice('原文件已交给浏览器下载 · '+doc.filename);
},true,false);
$('upload').onclick=()=>{stop();$('file').click()};

async function loadLibraries(id){
 libraries=await api('/api/corpora');
 const lib=libraries.find(x=>x.id===id)||libraries.find(x=>x.id===Number(sessionStorage.getItem('library')))||libraries[0];
 cid=lib?.id??null;
 $('libraries').replaceChildren(...libraries.map(x=>new Option(x.name,x.id)));
 if(lib){
  $('libraries').value=cid;sessionStorage.setItem('library',cid);
  await refresh();
 }else{
  $('libraries').add(new Option('暂无语料库',''));all=rows=[];$('q').value='';await show(null);
 }
 $('description').textContent=lib?.description||'';
 $('blank').textContent='点击「导入本地文件」，选择文件并确认导入。';
 notice(lib?'当前库共 '+all.length+' 份文档，可直接打开或搜索。':'直接导入将自动创建「我的资料」库，也可以先新建语料库。','info');
}
$('libraries').onchange=()=>{
 const id=Number($('libraries').value);$('libraries').value=cid;
 run(()=>loadLibraries(id));
};
function libraryForm(edit){
 editing=edit;
 const current=edit?libraries.find(x=>x.id===cid):null;
 $('heading').textContent=edit?'编辑库信息':'新建语料库';
 $('libName').value=current?.name||'';$('desc').value=current?.description||'';
 $('library').showModal();
}
$('create').onclick=()=>libraryForm(false);
$('rename').onclick=()=>libraryForm(true);
$('cancelLib').onclick=()=>$('library').close();
$('libraryForm').onsubmit=e=>{
 e.preventDefault();$('library').close();
 run(async()=>{
  const lib=await api('/api/corpora'+(editing?'/'+cid:''),editing?'PUT':'POST',{name:$('libName').value.trim(),description:$('desc').value});
  await loadLibraries(lib.id);notice(editing?'库信息已更新。':'语料库已创建。');
 });
};
$('drop').onclick=()=>run(async()=>{
 const lib=libraries.find(x=>x.id===cid);
 if(!confirm('确定删除「'+lib.name+'」及其中的 '+all.length+' 份文档？无法撤销。'))return;
 await api('/api/corpora/'+cid,'DELETE');await loadLibraries();notice('已删除语料库。');
});
$('verify').onclick=()=>run(async()=>{
 const source=await api(docURL(doc.id)+'/source');
 const data=bytes(source.data);
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),x=>x.toString(16).padStart(2,'0')).join('');
 if(hash!==source.sha256)throw Error('原件校验失败。');
 $('proof').hidden=false;$('proof').replaceChildren(node('strong','原件校验通过 · '+data.length+' 字节'),node('code',hash));
 notice('下载内容与入库时的 SHA-256 一致。');
},true,false);
$('local').onclick=()=>$('upload').click();
$('file').onchange=()=>{
 const batch=Array.from($('file').files);$('file').value='';if(!batch.length)return;
 review(batch.map(f=>f.name+' · '+f.size+' 字节'),async()=>{
  if(!cid){
   await newLibrary(guided?'图书馆资料':'我的资料');
   if(!guided){await loadLibraries(cid);$('lib').textContent='文档'}
  }
  const errors=[],hints=[];let last=doc?.id;
  for(const [i,f] of batch.entries()){
   notice('导入中 '+(i+1)+' / '+batch.length+' · '+f.name,'info');
   try{
    if(!f.size||f.size>5*1024*1024)throw Error('文件为空或超过 5 MiB');
    const imported=await importOne(f.name,new Uint8Array(await f.arrayBuffer()));
    last=imported.id;
    if(imported.comparison)hints.push(f.name+' · '+imported.comparison);
   }catch(e){errors.push(f.name+'：'+e.message)}
  }
  await refresh('',last);
  notice('已导入 '+(batch.length-errors.length)+' / '+batch.length+' 份。'+[...errors,...hints].join('；'),errors.length?'bad':'good');
 });
};
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=true}});
$('original').onclick=stop;
$('notes').onclick=()=>{
 stop();$('talks').replaceChildren();
 steps.forEach(([title,,line],i)=>{
  const p=node('p','',i===step?'here':'');p.append(node('strong',(i+1)+'　'+title+'　'),line);$('talks').append(p);
 });$('talk').showModal();
};
$('close').onclick=()=>$('talk').close();
$('full').onclick=async()=>{
 try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}
 catch{notice('浏览器没有允许全屏，可按 F11。','info')}
};
document.onfullscreenchange=()=>$('full').replaceChildren(icon('full'),document.fullscreenElement?'退出全屏':'全屏');
document.onvisibilitychange=()=>{if(document.hidden)stop()};
window.onkeydown=e=>{
 if(!guided||document.querySelector('dialog[open]')||e.target.closest('input,textarea,button,a,dialog')||$('review').open||$('talk').open||e.ctrlKey||e.altKey||e.metaKey)return;
 if(e.key==='ArrowRight'){e.preventDefault();$('next').click()}
 if(e.key===' '){e.preventDefault();$('auto').click()}
};
run(async()=>{
 const env=await api('/runtime');
 if(guided){
 document.querySelector('.desk').hidden=true;
 document.querySelector('h1').textContent='同一份资料，三种查重结果';
 $('experiment').hidden=false;
 files=await api('/samples');await reset()}else await loadLibraries();$('runtime').textContent=env.os+' · Python '+env.python+' · 临时演示库';$('light').className='on';
});
