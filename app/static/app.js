'use strict';
const $ = s => document.querySelector(s);
let state = {status:'all', q:'', priority:'', page:0}, tasks=[], editing=null, deleting=null, sequence=0;
const pageSize=20;
async function api(path, options={}) {
  const response=await fetch(path,{...options,headers:{'Content-Type':'application/json',...options.headers}});
  $('#pod').textContent=response.headers.get('X-Serving-Pod') || 'Pod unavailable';
  if(!response.ok){let data;try{data=await response.json();}catch{}throw new Error(typeof data?.detail==='string'?data.detail:`Request failed (${response.status}). Check your connection and try again.`);}
  return response.status===204?null:response.json();
}
function notify(message){$('#toast').textContent=message;$('#toast').hidden=false;clearTimeout(notify.timer);notify.timer=setTimeout(()=>$('#toast').hidden=true,3500);}
function node(tag,cls,text){const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el;}
function showError(error){$('#error').textContent=error.message;$('#error').hidden=false;}
async function refresh(){
 const request=++sequence;$('#error').hidden=true;
 const query=new URLSearchParams({status:state.status,q:state.q,limit:pageSize,offset:state.page*pageSize});if(state.priority)query.set('priority',state.priority);
 try{const [list,stats]=await Promise.all([api('/api/tasks?'+query),api('/api/stats')]);if(request!==sequence)return;
 tasks=list;$('#tasks').replaceChildren(...list.map(renderTask));$('#empty').hidden=list.length!==0;$('#empty h3').textContent=state.q||state.priority||state.status!=='all'?'No matching tasks':'A fresh start awaits';$('#empty p').textContent=state.q||state.priority||state.status!=='all'?'Try a different search or filter.':'Create a task and turn your plans into progress.';
 for(const key of ['total','active','completed'])$('#stat-'+key).textContent=stats[key];$('#stat-high').textContent=stats.high_priority;$('#nav-count').textContent=stats.total;$('#result-count').textContent=list.length;$('#page-info').textContent=`Page ${state.page+1}`;$('#previous').disabled=state.page===0;$('#next').disabled=list.length<pageSize;
 }catch(error){if(request===sequence)showError(error);}
}
function renderTask(task){
 const row=node('article','task-row'+(task.completed?' completed':''));
 const check=node('button','check'+(task.completed?' done':''),task.completed?'✓':'');check.setAttribute('aria-label',(task.completed?'Reopen ':'Complete ')+task.title);check.setAttribute('aria-pressed',task.completed);
 check.onclick=async()=>{check.disabled=true;try{await api('/api/tasks/'+task.id,{method:'PATCH',body:JSON.stringify({completed:!task.completed})});await refresh();}catch(e){showError(e);check.disabled=false;}};
 const copy=node('div','task-copy');copy.append(node('div','task-name',task.title));if(task.description)copy.append(node('p','',task.description));
 const meta=node('div','task-meta');meta.append(node('span','badge '+task.priority,task.priority+' priority'));if(task.due_date)meta.append(node('span','',new Date(task.due_date+'T12:00:00').toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'})));
 const actions=node('div','row-actions');const edit=node('button','icon','✎');edit.setAttribute('aria-label','Edit '+task.title);edit.onclick=()=>openEditor(task);const del=node('button','icon','×');del.setAttribute('aria-label','Delete '+task.title);del.onclick=()=>{deleting=task.id;$('#delete-dialog').showModal();};actions.append(edit,del);row.append(check,copy,meta,actions);return row;
}
function openEditor(task=null){editing=task?.id??null;$('#task-form').reset();$('#title').value=task?.title??'';$('#description').value=task?.description??'';$('#priority').value=task?.priority??'medium';$('#due-date').value=task?.due_date??'';$('#dialog-title').textContent=task?'Edit task':'Create a task';$('#save').textContent=task?'Save changes':'Create task';$('#form-error').hidden=true;$('#editor').showModal();$('#title').focus();}
$('#new-task').onclick=()=>openEditor();$('#empty-new').onclick=()=>openEditor();$('#close-dialog').onclick=$('#cancel').onclick=()=>$('#editor').close();
$('#task-form').onsubmit=async event=>{event.preventDefault();const data={title:$('#title').value.trim(),description:$('#description').value,priority:$('#priority').value,due_date:$('#due-date').value||null};if(!data.title){$('#title').focus();return;}$('#save').disabled=true;try{await api('/api/tasks'+(editing?'/'+editing:''),{method:editing?'PATCH':'POST',body:JSON.stringify(data)});$('#editor').close();notify(editing?'Task updated':'Task created');state.page=0;await refresh();}catch(e){$('#form-error').textContent=e.message;$('#form-error').hidden=false;}finally{$('#save').disabled=false;}};
$('#delete-cancel').onclick=()=>$('#delete-dialog').close();$('#delete-confirm').onclick=async()=>{const btn=$('#delete-confirm');btn.disabled=true;try{await api('/api/tasks/'+deleting,{method:'DELETE'});$('#delete-dialog').close();notify('Task deleted');await refresh();}catch(e){$('#delete-dialog').close();showError(e);}finally{btn.disabled=false;}};
document.querySelectorAll('[data-status]').forEach(button=>button.onclick=()=>{state.status=button.dataset.status;state.page=0;document.querySelectorAll('[data-status]').forEach(b=>b.classList.toggle('selected',b===button));refresh();});
let debounce;$('#search').oninput=()=>{clearTimeout(debounce);debounce=setTimeout(()=>{state.q=$('#search').value;state.page=0;refresh();},250);};$('#priority-filter').onchange=()=>{state.priority=$('#priority-filter').value;state.page=0;refresh();};$('#next').onclick=()=>{state.page++;refresh();};$('#previous').onclick=()=>{state.page=Math.max(0,state.page-1);refresh();};$('#nav-all').onclick=()=>{state={status:'all',q:'',priority:'',page:0};$('#search').value='';$('#priority-filter').value='';document.querySelectorAll('[data-status]').forEach(b=>b.classList.toggle('selected',b.dataset.status==='all'));refresh();};
$('#today').textContent=new Date().toLocaleDateString(undefined,{weekday:'long',month:'long',day:'numeric'}).toUpperCase();refresh();
