'use strict';
const $=id=>document.getElementById(id);let projects=[],selected='',editing='',version=0;
const headings={jobs:['Automatic research','Track research progress, sources and generated reports.'],overview:['Overview','Organize documents and turn evidence into insights.'],documents:['Document library','Upload, summarize and index your research PDFs.'],ask:['Ask AI','Find grounded answers across your research documents.'],research:['Research agent','Explore academic publications and internet sources.'],history:['History & reports','Revisit saved research and export a report.']};
function el(tag,text,cls){const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node}
function notify(text,error=false){$('notice').textContent=text;$('notice').className=error?'error':'';$('notice').hidden=!text}
async function api(path,options={}){const opts={...options,headers:{...(options.headers||{})}};if(opts.body&&!(opts.body instanceof FormData)){opts.headers['Content-Type']='application/json';opts.body=JSON.stringify(opts.body)}const res=await fetch('/api/v1'+path,opts);if(!res.ok){let detail;try{detail=(await res.json()).detail}catch{}throw Error(typeof detail==='string'?detail:detail?JSON.stringify(detail):`Request failed (${res.status})`)}return res.json()}
function path(id=selected){if(!id)throw Error('Select a research project first.');return '/projects/'+encodeURIComponent(id)}
function action(label,handler,cls){const b=el('button',label,cls);b.type='button';b.onclick=()=>busy(b,handler);return b}
async function busy(button,handler){const original=button.textContent;button.disabled=true;button.textContent='Working…';notify('');try{await handler()}catch(e){notify(e.message||String(e),true)}finally{button.disabled=false;button.textContent=original}}
function empty(container,text){container.replaceChildren(el('p',text,'muted'))}
function setPanel(panel){document.querySelectorAll('.panel').forEach(x=>x.hidden=x.id!==panel);document.querySelectorAll('.nav').forEach(x=>x.classList.toggle('active',x.dataset.panel===panel));$('heading').textContent=headings[panel][0];$('subtitle').textContent=headings[panel][1]}
document.querySelectorAll('.nav').forEach(b=>b.onclick=()=>{setPanel(b.dataset.panel);if(b.dataset.panel==='jobs')loadJobs(true).catch(e=>notify(e.message,true))});
async function refresh(){const data=await api('/projects');projects=data.projects;if(!projects.some(p=>p.id===selected))selected=projects[0]?.id||'';const select=$('project-select');select.replaceChildren(new Option('Select a project',''),...projects.map(p=>new Option(p.title,p.id)));select.value=selected;$('project-count').textContent=projects.length;renderProjects();await loadSelected()}
function renderProjects(){const root=$('projects');root.replaceChildren();if(!projects.length) return empty(root,'No research projects yet. Create one to get started.');for(const p of projects){const card=el('article',undefined,'card');card.append(el('h3',p.title),el('div',p.topic+' · '+p.status,'meta'),el('p',p.description));const row=el('div',undefined,'actions');row.append(action('Open project',async()=>{selected=p.id;$('project-select').value=selected;await loadSelected();setPanel('documents')}),action('Edit',async()=>openDialog(p)),action('Delete',async()=>{if(!confirm('Delete this project? Saved research jobs, reports and history for this project will also be deleted. Projects containing documents are protected.'))return;await api(path(p.id),{method:'DELETE'});await refresh();notify('Project deleted.')},'danger'));card.append(row);root.append(card)}}
async function loadSelected(){const current=++version;const id=selected;$('job-detail').replaceChildren();$('job-list').replaceChildren();if(!$('jobs').hidden)loadJobs(true).catch(e=>notify(e.message,true));$('ask-output').replaceChildren();$('research-output').replaceChildren();const p=projects.find(p=>p.id===id);$('project-status').textContent=p?.status||'No project selected';if(!id){$('doc-count').textContent='0';$('history-count').textContent='0';empty($('documents-list'),'Select a project.');empty($('history-list'),'Select a project.');return}const [docs,h]=await Promise.all([api(path(id)+'/documents'),api(path(id)+'/history')]);if(current!==version)return;$('doc-count').textContent=docs.total;$('history-count').textContent=h.history.length;renderDocs(docs.documents,id);renderHistory(h.history)}
$('project-select').onchange=async e=>{selected=e.target.value;try{await loadSelected()}catch(e){notify(e.message,true)}};
function renderDocs(docs,id){const root=$('documents-list');root.replaceChildren();if(!docs.length)return empty(root,'Upload a PDF to start researching.');for(const d of docs){const c=el('article',undefined,'card');c.append(el('h3',d.file_name),el('div',`${d.page_count} pages · ${d.author} · ${new Date(d.uploaded_at).toLocaleDateString()}`,'meta'),el('p',d.title));const row=el('div',undefined,'actions');for(const style of ['brief','detailed'])row.append(action(style==='brief'?'Brief summary':'Detailed summary',async()=>{const result=await api(path(id)+'/documents/'+encodeURIComponent(d.id)+'/summary',{method:'POST',body:{style}});if(selected===id){await loadSelected();const out=el('div');$('documents-list').prepend(out);renderResult(out,result,'AI summary')}notify('Summary saved to history.')}));c.append(row);root.append(c)}}
function renderResult(root,result,title){const c=el('article',undefined,'card');c.append(el('h2',title),el('div',result.answer||result.summary||'No text returned.','answer'));if(result.source_pages)c.append(el('p','Supplied PDF pages: '+result.source_pages.join(', '),'meta'));if(result.citation_warning)c.append(el('p','Warning: no inline source labels were supplied. Verify the answer.'));for(const warning of result.warnings||[])c.append(el('p',warning,'meta'));for(const s of result.sources||[]){const row=el('div',undefined,'source');row.append(el('h3',`[${s.label}] ${s.title||s.file_name} ${s.page_number?'· page '+s.page_number:''}`));if(s.evidence||s.type)row.append(el('p',s.evidence||s.type,'meta'));if(s.publisher||s.date)row.append(el('p',[s.publisher,s.date].filter(Boolean).join(' ? '),'meta'));if(s.authors?.length)row.append(el('p',s.authors.join(', '),'meta'));if(s.url&&/^https?:\/\//i.test(s.url)){const link=el('a',s.url);link.href=s.url;link.target='_blank';link.rel='noopener noreferrer';row.append(link)}if(s.excerpt){const details=el('details');details.append(el('summary','View source excerpt'),el('p',s.excerpt));row.append(details)}c.append(row)}root.replaceChildren(c)}
function renderHistory(records){const root=$('history-list');root.replaceChildren();if(!records.length)return empty(root,'No saved results yet. Summarize a PDF, ask a question or run research.');for(const r of records){const c=el('article',undefined,'card');c.append(el('h3',r.prompt),el('div',r.kind+' · '+new Date(r.created_at).toLocaleString(),'meta'));const d=el('div');renderResult(d,r.result,'Saved result');const details=el('details');details.append(el('summary','View result'),d);c.append(details);root.append(c)}}
function openDialog(p){editing=p?.id||'';const form=$('project-form');form.reset();$('dialog-title').textContent=p?'Edit project':'New research project';$('status-field').hidden=!p;$('creation-settings').hidden=!!p;if(p)for(const key of ['title','topic','description','status'])form.elements[key].value=p[key];$('project-dialog').showModal()}
$('new-project').onclick=()=>openDialog();$('cancel-dialog').onclick=()=>$('project-dialog').close();
function submit(id,fn){$(id).onsubmit=e=>{e.preventDefault();const form=e.currentTarget;busy(form.querySelector('button.primary'),()=>fn(new FormData(form),form))}}
submit('project-form',async data=>{const payload={title:data.get('title'),topic:data.get('topic'),description:data.get('description')};if(editing)payload.status=data.get('status');else{payload.research=researchOptions(data);payload.auto_start=data.has('auto_start')}const p=await api(editing?path(editing):'/projects',{method:editing?'PATCH':'POST',body:payload});selected=p.id;$('project-dialog').close();await refresh();if(p.research_job){setPanel('jobs');await loadJobs(true)}notify('Research project saved.')});
submit('upload-form',async(data,form)=>{const id=selected;await api(path(id)+'/documents',{method:'POST',body:data});form.reset();if(selected===id)await loadSelected();notify('Document uploaded successfully.')});
$('index-button').onclick=()=>busy($('index-button'),async()=>{const data=await api(path()+'/index',{method:'POST'});notify(`Indexed ${data.total_chunks} chunks; ${data.new_embeddings} new embeddings.`)});
submit('ask-form',async data=>{const id=selected;const result=await api(path(id)+'/ask',{method:'POST',body:{question:data.get('question'),mode:data.get('mode')}});if(selected===id){await loadSelected();renderResult($('ask-output'),result,'Research answer')}});
submit('research-form',async data=>{const id=selected;const result=await api(path(id)+'/research',{method:'POST',body:{question:data.get('question'),mode:data.get('mode'),agent:data.has('agent')}});if(selected===id){await loadSelected();renderResult($('research-output'),result,'Research findings')}});
$('export-report').onclick=()=>busy($('export-report'),async()=>{const res=await fetch('/api/v1'+path()+'/report');if(!res.ok)throw Error('Could not export report.');const blob=await res.blob();const url=URL.createObjectURL(blob);const a=el('a');a.href=url;a.download='research-report.pdf';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)});
(async()=>{try{const status=await api('/ai/status');$('ai-status').textContent=status.configured?'AI key configured · '+status.model:'AI key not configured';await refresh()}catch(e){notify(e.message,true)}})();

function researchOptions(data) {
  return {mode:data.get('research_mode'), depth:data.get('depth'),
    web:data.has('web'), academic:data.has('academic')};
}

$('project-form').elements.research_mode.onchange = event => {
  $('project-form').elements.auto_start.checked = event.target.value === 'automatic';
};

const jobStages = {
  queued:'Queued', planning:'Understanding topic and planning',
  searching_web:'Searching the internet', searching_academic:'Searching academic publications',
  processing_sources:'Processing sources', analysing:'Analysing evidence and compiling findings',
  generating_report:'Generating PDF', completed:'Research completed', cancelled:'Cancelled', failed:'Failed'
};

function jobPath(projectId, jobId) {
  return path(projectId) + '/research-jobs' + (jobId ? '/' + encodeURIComponent(jobId) : '');
}

async function loadJobs(loadSettings=false) {
  const projectId = selected;
  const root = $('job-list');
  if (!projectId) return empty(root,'Select a project.');
  const [result, settings] = await Promise.all([
    api(jobPath(projectId)),
    loadSettings ? api(path(projectId) + '/research-settings') : null
  ]);
  if (projectId !== selected || $('jobs').hidden) return;
  if (settings) {
    $('job-form').reset();
    const options = settings.options;
    if (options) {
      const fields = $('job-form').elements;
      fields.research_mode.value = options.mode;
      fields.depth.value = options.depth;
      fields.web.checked = options.web;
      fields.academic.checked = options.academic;
    }
  }
  const signature = JSON.stringify(result.jobs);
  if (root.dataset.signature === signature && root.childElementCount) return;
  root.dataset.signature = signature;
  root.replaceChildren();
  if (!result.jobs.length) return empty(root,'No research runs yet.');
  for (const job of result.jobs) {
    const card = el('article',undefined,'card');
    card.append(el('h3',jobStages[job.status]),el('p',job.options.mode + ' / ' + job.options.depth,'meta'),
      el('p',new Date(job.created_at).toLocaleString(),'meta'));
    const controls = el('div',undefined,'actions');
    const endpoint = jobPath(projectId, job.id);
    if (job.status === 'completed') {
      controls.append(action('View report and sources',async()=>{
        const detail = await api(endpoint);
        if (selected === projectId) showJob(detail, endpoint);
      }));
      const link = el('a','Download PDF');
      link.href = '/api/v1' + endpoint + '/pdf';
      controls.append(link);
    } else if (job.status === 'failed' || job.status === 'cancelled') {
      if (job.error) card.append(el('p',job.error));
      controls.append(action('Retry research',async()=>{
        await api(endpoint + '/retry',{method:'POST'});await loadJobs();
      }));
    } else {
      const progress = el('progress');
      progress.setAttribute('aria-label',jobStages[job.status]);
      card.append(progress);
      controls.append(action('Cancel research',async()=>{
        await api(endpoint + '/cancel',{method:'POST'});await loadJobs();
      }));
    }
    card.append(controls);
    root.append(card);
  }
}

function showJob(job, endpoint) {
  const root = $('job-detail');
  renderResult(root,job.result,'AI-assisted research report');
  const form = el('form',undefined,'surface');
  const label = el('label','Ask AI about this report');
  const input = el('textarea');
  input.required = true;
  input.maxLength = 2000;
  label.append(input);
  const button = el('button','Ask AI','primary');
  const answer = el('div');
  form.append(label,button);
  form.onsubmit = event => {
    event.preventDefault();
    busy(button,async()=>{
      const result = await api(endpoint + '/ask',{method:'POST',body:{question:input.value}});
      renderResult(answer,result,'Report answer');
    });
  };
  root.append(form,answer);
  root.scrollIntoView({block:'start'});
}

submit('job-form',async data=>{
  await api(jobPath(selected),{method:'POST',body:researchOptions(data)});
  await loadJobs();
  notify('Research queued.');
});
let pollingJobs = false;
setInterval(async()=>{
  if ($('jobs').hidden || pollingJobs) return;
  pollingJobs = true;
  try { await loadJobs(); }
  catch (error) { notify(error.message,true); }
  finally { pollingJobs = false; }
},2000);
