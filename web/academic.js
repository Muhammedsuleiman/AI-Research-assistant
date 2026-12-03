'use strict';
headings.academic = ['Academic research', 'Plan, review and compile a source-grounded academic document.'];

const academicOptions = {
  'academic-level': {secondary:'Secondary school',diploma:'Diploma',hnd:'HND',undergraduate:'Undergraduate',
    postgraduate_diploma:'Postgraduate diploma',masters:'Master’s degree',doctoral:'Doctoral',professional:'Professional research'},
  'academic-document-type': {final_year_project:'University final-year project',academic_project:'Academic research project',
    dissertation:'Dissertation',thesis:'Thesis',proposal:'Research proposal',literature_review:'Literature review',
    research_paper:'Research paper',seminar_paper:'Seminar paper',case_study:'Case study',technical_report:'Technical report',
    professional_report:'Professional research report',custom:'Custom research document'}
};
for (const [id, values] of Object.entries(academicOptions)) {
  $(id).replaceChildren(...Object.entries(values).map(([value, label]) => new Option(label, value)));
}
$('academic-level').value = 'undergraduate';

const coverFields = {title:'Document title',institution:'Institution',faculty:'Faculty',department:'Department',
  programme:'Programme',student:'Student name',matriculation:'Matriculation number',supervisor:'Supervisor',
  session:'Academic session',submission_date:'Submission date',acknowledgements:'Acknowledgements',dedication:'Dedication'};
const numberStyles = {font_size:['Body font size',12,10,18,1],heading_size:['Heading size',17,12,26,1],
  line_spacing:['Line spacing',1.5,1,2.5,0.1],paragraph_spacing:['Paragraph spacing',6,0,20,1],margin_mm:['Margin (mm)',25,15,40,1]};
const styleChoices = {paper:['Paper',['A4','Letter']],font:['Font',['serif','sans','monospace']],
  alignment:['Alignment',['justify','left']]};
function addFormat(label, input) {
  const section = el('label',label);
  section.append(input);
  $('academic-format-fields').append(section);
}
for (const [name, label] of Object.entries(coverFields)) {
  const input = el('input');
  input.name = name; input.maxLength = 3000;
  addFormat(label,input);
}
for (const [name, [label, value, min, max, step]] of Object.entries(numberStyles)) {
  const input = el('input');
  Object.assign(input,{name,type:'number',value,min,max,step,required:true});
  addFormat(label,input);
}
for (const [name, [label, choices]] of Object.entries(styleChoices)) {
  const input = el('select');
  input.name = name;
  input.append(...choices.map(choice => new Option(choice,choice)));
  addFormat(label,input);
}
for (const [name, label] of [['page_numbers','Number pages'],['chapter_numbers','Number chapters']]) {
  const field = el('label',undefined,'check');
  const input = el('input');
  Object.assign(input,{name,type:'checkbox',checked:true});
  field.append(input, document.createTextNode(' '+label));
  $('academic-format-fields').append(field);
}

function academicConfig(data) {
  const config = {formatting:{}};
  for (const key of ['depth','level','document_type','citation_style','background','scope','geographic_focus','instructions'])
    config[key] = data.get(key);
  for (const key of ['web','academic','documents','open_access_only','consent','auto_approve'])
    config[key] = data.has(key);
  for (const key of ['target_pages','target_words','year_from','year_to'])
    if (data.get(key)) config[key] = Number(data.get(key));
  config.questions = data.get('questions').split('\n').map(line => line.trim()).filter(Boolean);
  for (const key of [...Object.keys(coverFields), ...Object.keys(styleChoices)])
    config.formatting[key] = data.get(key);
  for (const key of Object.keys(numberStyles)) config.formatting[key] = Number(data.get(key));
  for (const key of ['page_numbers','chapter_numbers']) config.formatting[key] = data.has(key);
  return config;
}
function academicPath(project = selected) { return path(project) + '/academic-jobs'; }
function estimateLine(result) {
  return `${result.requested_pages} requested pages · approximately ${result.estimated_words} words · about ${result.planned_generation_calls} logical generation calls · at most ${result.max_searches} search requests${result.capped ? ' · word budget applied' : ''}`;
}
$('academic-estimate').onclick = () => busy($('academic-estimate'),async () => {
  const config = academicConfig(new FormData($('academic-form')));
  // Estimation does not queue work or send requests to providers.
  const result = await api(academicPath()+'/estimate',{method:'POST',body:{...config,consent:true}});
  $('academic-estimate-result').textContent = estimateLine(result);
});

let academicProject = '', currentAcademicJob = '', lastAcademicState = '', checkingAcademic = false;

submit('academic-form',async data=>{
  const project = selected;
  const config = academicConfig(data);
  const estimate = await api(academicPath(project)+'/estimate',{method:'POST',body:config});
  $('academic-estimate-result').textContent = estimateLine(estimate);
  if (!confirm(`${estimateLine(estimate)}\n\nQueue this academic research plan?`)) return;
  const job = await api(academicPath(project),{method:'POST',body:config});
  if (selected === project) {
    academicProject = project; currentAcademicJob = job.id;
    await updateAcademic(true);
  }
});

$('academic-job').onchange = () => {
  currentAcademicJob = $('academic-job').value;
  lastAcademicState = '';
  updateAcademic(true).catch(error=>notify(error.message,true));
};

async function updateAcademic(force=false) {
  if ($('academic').hidden || !selected || checkingAcademic) return;
  checkingAcademic = true;
  const project = selected;
  try {
    if (academicProject !== project) {
      academicProject = project; currentAcademicJob = ''; lastAcademicState = '';
      $('academic-output').replaceChildren();
    }
    const result = await api(academicPath(project));
    if (selected !== project || $('academic').hidden) return;
    const options = $('academic-job');
    const listing = result.jobs.map(job => job.id+job.status).join('|');
    if (options.dataset.jobs !== listing) {
      options.replaceChildren(new Option('Select a job',''),...result.jobs.map(job => new Option(
        new Date(job.created_at).toLocaleString() + ' · ' + job.status.replaceAll('_',' '),job.id)));
      options.dataset.jobs = listing;
    }
    currentAcademicJob = currentAcademicJob || result.jobs[0]?.id || '';
    options.value = currentAcademicJob;
    if (!currentAcademicJob) return empty($('academic-output'),'No academic jobs yet.');
    const endpoint = academicPath(project)+'/'+encodeURIComponent(currentAcademicJob);
    const job = await api(endpoint);
    if (selected !== project || job.id !== currentAcademicJob || $('academic').hidden) return;
    const signature = job.id+'|'+job.modified_at+'|'+job.status;
    if (force || signature !== lastAcademicState) {
      lastAcademicState = signature;
      renderAcademic(job,endpoint);
    }
  } finally { checkingAcademic = false; }
}

const academicStages = {
  queued:'Queued', planning:'Planning research', awaiting_outline_approval:'Waiting for outline approval',
  searching_sources:'Searching for sources', processing_evidence:'Processing evidence',
  generating_chapters:'Writing sections', reviewing_chapters:'Reviewing sections', validating_citations:'Validating citations',
  compiling_document:'Compiling document', rendering_pdf:'Rendering PDF', rendering_docx:'Rendering DOCX',
  completed:'Completed', failed:'Failed', paused:'Paused', cancelled:'Cancelled'
};

function renderAcademic(job, endpoint) {
  const root = $('academic-output');
  const state = job.checkpoint;
  const usage = state.usage;
  const complete = job.status === 'completed';
  const stopped = ['completed','failed','cancelled','paused','awaiting_outline_approval'].includes(job.status);
  const panel = el('article',undefined,'surface');
  const sections = Object.values(state.chapters).flatMap(chapter=>Object.values(chapter)).filter(row=>row.length);
  const sourceCount = new Set(Object.values(state.evidence).flat().map(source=>source.id)).size;
  panel.append(el('h2', academicStages[job.status]),
    el('p', `${sections.length} sections · ${sections.reduce((words,row)=>words+row.at(-1).words,0)} section words · ${sourceCount} sources`),
    el('p', `${usage.generation_calls || 0} generation calls · ${usage.web_requests || 0} web requests · ${usage.academic_requests || 0} academic requests`,'meta'));
  if (!stopped) {
    const progress = el('progress');
    progress.setAttribute('aria-label',academicStages[job.status]);
    panel.append(progress);
    if (state.current_chapter) panel.append(el('p',`Chapter ${state.current_chapter} · Section ${state.current_section || 1}`));
  }
  if (job.error) panel.append(el('p',job.error));
  const actions = el('div',undefined,'actions');
  for (const [label,value,enabled] of [
    ['Approve outline','approve',job.status==='awaiting_outline_approval'],
    ['Regenerate outline','replan',job.status==='awaiting_outline_approval'],
    ['Pause','pause',!stopped],['Resume','resume',['paused','failed'].includes(job.status)],
    ['Cancel','cancel',!['completed','failed','cancelled'].includes(job.status)]]) {
    if (enabled) actions.append(action(label,async()=>{
      if (['replan','cancel','approve'].includes(value) && !confirm(label+'?')) return;
      await api(endpoint+'/actions/'+value,{method:'POST'});
      await updateAcademic(true);
    }));
  }
  panel.append(actions);
  if (job.summary) {
    panel.append(el('p',`${job.summary.pdf_pages} PDF pages (target ${job.summary.requested_pages}) · ${job.summary.actual_words} words · ${job.summary.references} references`));
    if (job.summary.length_note) panel.append(el('p',job.summary.length_note,'muted'));
    if (job.summary.abstract_adjusted) panel.append(el('p','The exported abstract was shortened or replaced to remove repetition.','muted'));
    if (job.summary.section_review?.length || job.summary.abstract_review?.length) {
      const review = el('details');
      review.append(el('summary','Evidence and outline review flags'));
      if (job.summary.abstract_review?.length) {
        review.append(el('h4','Abstract claims to review'));
        for (const finding of job.summary.abstract_review) review.append(el('p',finding.excerpt));
      }
      for (const section of job.summary.section_review || []) {
        review.append(el('h4',`Section ${section.chapter}.${section.section} ? ${section.count} flags`));
        for (const finding of section.findings)
          review.append(el('p',`${finding.code.replaceAll('_',' ')} ? ${finding.excerpt}`));
      }
      panel.append(review);
    }
    const downloads = el('div',undefined,'actions');
    for (const kind of ['pdf','docx']) {
      const link = el('a','Download '+kind.toUpperCase());
      link.href = '/api/v1'+endpoint+'/exports/'+kind;
      downloads.append(link);
    }
    panel.append(downloads);
  }
  root.replaceChildren(panel);
  if (job.outline) {
    const outline = el('details',undefined,'surface');
    outline.open = job.status === 'awaiting_outline_approval';
    outline.append(el('summary','Research outline'));
    outline.append(el('p',job.outline.methodology));
    if (job.status === 'awaiting_outline_approval') {
      const editor = el('textarea');
      editor.setAttribute('aria-label','Academic outline JSON');
      editor.value = JSON.stringify(job.outline,null,2);
      outline.append(el('p','Edit the JSON to revise objectives and chapter budgets, add or remove sections, or change their order. Save before approving.'),
        editor,action('Save outline',async()=>{
          await api(endpoint+'/outline',{method:'PUT',body:JSON.parse(editor.value)});
          await updateAcademic(true);
        }));
    } else for (const chapter of job.outline.chapters) outline.append(el('p',chapter.title));
    root.append(outline);
  }
  for (const [chapterNo, chapter] of Object.entries(state.chapters)) {
    const display = el('details',undefined,'surface');
    display.append(el('summary',job.outline.chapters[Number(chapterNo)-1].title));
    for (const [sectionNo, versions] of Object.entries(chapter)) {
      if (!versions.length) continue;
      const latest = versions.at(-1);
      display.append(el('h3',job.outline.chapters[Number(chapterNo)-1].sections[Number(sectionNo)-1].title));
      const editor = el('textarea');
      editor.setAttribute('aria-label','Section content');
      editor.value = latest.text; editor.readOnly = !complete;
      display.append(editor,el('p',`Version ${latest.version} · ${latest.words} words · ${latest.citations.join(', ')}`,'meta'));
      if (complete) {
        const sectionPath = endpoint+'/chapters/'+chapterNo+'/sections/'+sectionNo;
        const controls = el('div',undefined,'actions');
        controls.append(action('Save section',async()=>{
          await api(sectionPath,{method:'PATCH',body:{text:editor.value,expected_version:latest.version}});
          await updateAcademic(true);
        }),action('Regenerate section',async()=>{
          if (!confirm('Regenerate this section using the current evidence?')) return;
          await api(sectionPath,{method:'PATCH',body:{expected_version:latest.version}});
          await updateAcademic(true);
        }));
        display.append(controls);
      }
      if (versions.length > 1) {
        const history = el('details');
        history.append(el('summary','Previous versions'));
        for (const previous of versions.slice(0,-1))
          history.append(el('h4','Version '+previous.version),el('p',previous.text,'answer'));
        display.append(history);
      }
    }
    root.append(display);
  }
  if (sourceCount) {
    const evidence = el('details',undefined,'surface');
    evidence.append(el('summary','Chapter evidence'));
    for (const [number, sources] of Object.entries(state.evidence)) {
      evidence.append(el('h3','Chapter '+number));
      for (const item of sources) {
        evidence.append(el('p',`${item.id} · ${item.title} · ${item.evidence || item.type}`,'meta'));
        if (/^https?:\/\//i.test(item.url || '')) {
          const link = el('a','Open source');
          link.href = item.url; link.target = '_blank'; link.rel = 'noopener noreferrer';
          evidence.append(link);
        }
      }
    }
    root.append(evidence);
  }
  if (complete) {
    const form = el('form',undefined,'surface');
    const input = el('textarea'), label = el('label','Ask about this document or request defence questions');
    const response = el('div');
    input.required = true; input.maxLength = 2000;
    label.append(input);
    const ask = el('button','Ask AI','primary');
    form.append(label,ask);
    form.onsubmit=event=>{
      event.preventDefault();
      busy(ask,async()=>{
        const result = await api(endpoint+'/ask',{method:'POST',body:{question:input.value,mode:'keyword'}});
        renderResult(response,result,'Academic research answer');
      });
    };
    root.append(form,response);
  }
}
document.querySelector('[data-panel="academic"]').addEventListener('click',()=>
  updateAcademic(true).catch(error=>notify(error.message,true)));
setInterval(()=>updateAcademic().catch(error=>notify(error.message,true)),3000);

submit('academic-preview-form',async data=>{
  const kind = data.get('kind');
  data.delete('kind');
  const result = await api(academicPath()+'/preview/'+kind,{method:'POST',body:data});
  $('academic-preview').textContent = kind === 'guidelines'
    ? 'Review these suggestions and enter the applicable settings in the cover form.\n\n'
      + result.possible_requirements.join('\n') + '\n\n' + result.excerpt
    : JSON.stringify(result,null,2);
});
