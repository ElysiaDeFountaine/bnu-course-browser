'use strict';
// The local library is still backed by the existing IndexedDB. Remote batches are held only in memory.
const shareOrigin='https://bnu-course-share.velvetybike1024.chatgpt.site';
let localLibrary=[], sharedLibrary=new Map(), sharedRead=0, shareAbort=null, sharedBusy=false;
const tokenMemory=new Map();
const publicFields=['kcmc','skbjdm','xf','zxs','kkdw','kclbmc','jsxm','skdd','zc','zj','jcxl','cdmc','skfs','xkrssx','syrs','pkrs','xks','xkmtrs','skbh','dwjc','uuid','jc'];
function tokenPrefix(){return 'course-browser:withdraw:'+shareOrigin+':'+libraryPath+':';}
function ownerToken(id){try{return localStorage.getItem(tokenPrefix()+id)||tokenMemory.get(id);}catch{return tokenMemory.get(id);}}
function setOwnerToken(id,token){
  if(token)tokenMemory.set(id,token);else tokenMemory.delete(id);
  try{
    if(token)localStorage.setItem(tokenPrefix()+id,token);else localStorage.removeItem(tokenPrefix()+id);
    return true;
  }catch{return false;}
}
function combineLibraries(keep=true){
  batches=[...localLibrary,...sharedLibrary.values()];
  refreshData(keep,keep);
}
function sharedStatus(message,problem=false){
  $('sharedNotice').textContent=message;$('sharedNotice').dataset.problem=String(problem);
}
function shareOriginURL(){
  let url;
  try{url=new URL(shareOrigin);}catch{throw new Error('共享服务地址尚未配置。');}
  if(!(/^https:$/.test(url.protocol)||(/^http:$/.test(url.protocol)&&['localhost','127.0.0.1','[::1]'].includes(url.hostname))))throw new Error('共享服务地址无效。');
  return url.origin;
}
async function shareRequest(path,method='GET',body=null,token=null,externalSignal=null){
  const ctrl=new AbortController(), abort=()=>ctrl.abort(), timeout=setTimeout(abort,45000);
  const headers={Accept:'application/json'};
  if(body!==null)headers['Content-Type']='application/json';
  if(token)headers.Authorization='Bearer '+token;
  if(externalSignal){externalSignal.addEventListener('abort',abort,{once:true});if(externalSignal.aborted)abort();}
  try{
    const response=await fetch(shareOriginURL()+'/api/batches'+path,{
      method,headers,credentials:'omit',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer',
      body:body===null?undefined:body,signal:ctrl.signal
    });
    let result;
    try{result=await response.json();}catch{throw new Error('共享服务返回了无法读取的响应（HTTP '+response.status+'）。');}
    if(!response.ok)throw new Error(typeof result?.error==='string'?result.error:'共享服务返回 HTTP '+response.status+'。');
    return result;
  }catch(error){
    if(error.name==='AbortError')throw new Error('共享请求已取消或超时。');
    if(error instanceof TypeError)throw new Error('无法连接共享服务，请检查网络后重试。');
    throw error;
  }finally{
    clearTimeout(timeout);externalSignal?.removeEventListener('abort',abort);
  }
}
function validSharedId(id){return typeof id==='string' && id.length>0 && id.length<=100 && /^[A-Za-z0-9_-]+$/.test(id);}
function toSharedBatch(item){
  if(!validSharedId(item?.id)||typeof item.grade!=='string'||typeof item.major!=='string'||!Array.isArray(item.records))throw new Error('共享课表格式无效。');
  return makeBatch({
    id:'shared:'+item.id,sharedId:item.id,college:typeof item.college==='string'?item.college:'',grade:item.grade,major:item.major,semester:str(item.semester),
    filename:'共享课表',records:item.records
  });
}
function stopSharedRead(){sharedRead++;shareAbort?.abort();shareAbort=null;}
let sharedEnabled=false;
async function refreshShared(prefix=''){
  sharedEnabled=true;
  $('refreshShared').textContent='刷新共享课表';
  stopSharedRead();
  const ver=sharedRead, ctrl=new AbortController();shareAbort=ctrl;
  const action=typeof prefix==='string'&&prefix?prefix+' ':'';
  sharedStatus(action+'正在读取共享课表…');
  try{
    const index=await shareRequest('','GET',null,null,ctrl.signal);
    if(!Array.isArray(index?.batches))throw new Error('共享课表目录格式无效。');
    const ids=[...new Set(index.batches.map(b=>b?.id))];
    if(ids.some(id=>!validSharedId(id)))throw new Error('共享课表目录包含无效的批次编号。');
    const old=sharedLibrary, parts=new Array(ids.length);
    let next=0, missing=0;
    async function load(){
      while(next<ids.length&&ver===sharedRead){
        const pos=next++, id=ids[pos];
        if(old.has(id)){parts[pos]=old.get(id);continue;}
        try{
          const item=await shareRequest('/'+encodeURIComponent(id),'GET',null,null,ctrl.signal);
          if(item?.id!==id)throw new Error('共享批次编号不匹配。');
          parts[pos]=toSharedBatch(item);
        }catch{missing++;}
      }
    }
    await Promise.all(Array.from({length:Math.min(3,ids.length)},load));
    if(ver!==sharedRead)return;
    const updated=new Map(parts.filter(Boolean).map(b=>[b.sharedId,b]));
    const changed=updated.size!==old.size||[...updated].some(([id,b])=>old.get(id)!==b);
    sharedLibrary=updated;
    if(changed)combineLibraries(true);
    sharedStatus(action+(missing?'已读取 '+updated.size+' 份共享课表，另有 '+missing+' 份未能读取。可点击“刷新共享课表”重试。':'当前有 '+updated.size+' 份共享课表。其他人上传后，可点击“刷新共享课表”查看。'),Boolean(missing));
  }catch(error){
    if(ver!==sharedRead)return;
    sharedStatus(action+'未能刷新共享课表。'+error.message+' 本机课表仍可查询。',true);
  }finally{if(ver===sharedRead)shareAbort=null;}
}
function publicBatch(d,college,grade,major){
  const source=d?.data?.jslist;
  if(!Array.isArray(source)||!source.length||source.length>5000)throw new Error('共享文件须含 1 至 5000 条 data.jslist 排课记录。');
  const semester=d.data.xnxq==null?'':d.data.xnxq;
  if(typeof semester!=='string'||Array.from(semester).length>120)throw new Error('学期须为不超过 120 个字符的文字。');
  if(Array.from(college).length>80)throw new Error('学院最多 80 个字符。');
  if(Array.from(grade).length>32||Array.from(major).length>80)throw new Error('年级最多 32 个字符，专业最多 80 个字符。');
  const records=source.map((r,i)=>{
    if(!r||typeof r!=='object'||Array.isArray(r)||typeof r.kcmc!=='string'||!r.kcmc.trim())throw new Error('第 '+(i+1)+' 条记录缺少有效课程名称。');
    const filtered={};
    for(const key of publicFields){
      if(!Object.prototype.hasOwnProperty.call(r,key))continue;
      const v=r[key];
      if(v===null||['string','number','boolean'].includes(typeof v))filtered[key]=v;
      else throw new Error('第 '+(i+1)+' 条记录的 '+key+' 不是标量字段。');
    }
    return filtered;
  });
  return {college,grade,major,semester,records};
}
async function shareSelectedFile(){
  if(sharedBusy||savingImport||(ready&&$('confirmImport').disabled)||!dialog.open)return;
  $('importError').textContent='';
  if(!$('importCollege')){
    $('importError').textContent='页面已更新。请刷新后填写学院，再上传并共享。';return;
  }
  if(!$('file').reportValidity())return;
  const college=$('importCollege').value.trim(), grade=$('importGrade').value.trim(), major=$('importMajor').value.trim();
  if(!college||!grade||!major){
    $('importError').textContent='上传并共享前，请填写学院、年级和专业。';
    $(!college?'importCollege':!grade?'importGrade':'importMajor').focus();return;
  }
  const file=$('file').files[0];
  sharedBusy=true;savingImport=true;
  const ids=['file','importCollege','importGrade','importMajor','confirmImport','shareImport','cancelImport'];
  for(const id of ids)$(id).disabled=true;
  $('shareImport').textContent='正在上传…';
  try{
    const input=JSON.parse((await file.text()).replace(/^\uFEFF/,''));
    const item=publicBatch(input,college,grade,major), body=JSON.stringify(item);
    if(new Blob([body]).size>3*1024*1024)throw new Error('共享数据超过 3 MiB，请分成多个文件后上传。');
    const saved=await shareRequest('','POST',body);
    if(!validSharedId(saved?.id)||typeof saved.duplicate!=='boolean')throw new Error('未能确认上传结果，请先刷新共享课表。');
    stopSharedRead();
    let message;
    if(saved.duplicate){
      message='该课表已被共享，没有重复添加。';
    }else if(typeof saved.removeToken==='string'&&saved.removeToken){
      const persistent=setOwnerToken(saved.id,saved.removeToken);
      message=persistent?'上传成功。可在此浏览器的“课表来源”中撤回，请保留本站的浏览器数据。':'上传成功。浏览器未保存撤回凭证，请在关闭此页前从“课表来源”撤回。';
    }else{message='上传成功，但未获得撤回凭证。';}
    if(!saved.duplicate&&!sharedLibrary.has(saved.id)){
      sharedLibrary.set(saved.id,toSharedBatch({...item,id:saved.id}));combineLibraries(true);
    }
    dialog.close();form.reset();
    void refreshShared(message);
  }catch(error){
    $('importError').textContent='未能确认共享。'+(error instanceof SyntaxError?'请确认文件是有效的 JSON。':error.message);
  }finally{
    sharedBusy=false;savingImport=false;
    for(const id of ids)$(id).disabled=false;
    $('confirmImport').disabled=!ready; $('localImportHint').hidden=ready;
    $('shareImport').textContent='上传并共享';
  }
}
async function withdrawShared(id,button){
  const token=ownerToken(id);
  if(!token){sharedStatus('此浏览器没有该课表的撤回凭证。',true);return;}
  if(!window.confirm('撤回这份共享课表吗？刷新后，所有访问者将无法从共享列表查看它。已另行保存或导出的副本不受影响。'))return;
  button.disabled=true;
  try{
    const removed=await shareRequest('/'+encodeURIComponent(id),'DELETE',null,token);
    if(!removed?.removed)throw new Error('服务未确认撤回。');
    stopSharedRead();
    setOwnerToken(id,null);sharedLibrary.delete(id);
    combineLibraries(true);
    await refreshShared('已撤回这份共享课表。');
  }catch(error){sharedStatus('未能确认撤回。'+error.message+' 可刷新共享课表后重试。',true);}
  finally{button.disabled=false;}
}
function startSharing(){
  $('shareImport').onclick=shareSelectedFile;
  $('refreshShared').onclick=()=>void refreshShared();
  // A change of ownership in another same-origin tab should update action buttons.
  window.addEventListener('storage',e=>{if(e.key===null||e.key.startsWith(tokenPrefix())){if(e.key===null||!e.newValue){if(e.key===null)tokenMemory.clear();else tokenMemory.delete(e.key.slice(tokenPrefix().length));}updateBatchList();}});
  window.addEventListener('pageshow',e=>{if(e.persisted&&sharedEnabled)void refreshShared();});
  // Querying the static catalog never contacts the optional sharing service.
}
