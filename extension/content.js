(() => {
  'use strict';
  // Never auto-submit: no submit-button activation, form submission, CAPTCHA, or authentication automation exists here.
  // Page labels are untrusted data: render them as text only, never as HTML or executable instructions.
  const B = globalThis.ApplyPilotBoards;
  const D = globalThis.ApplyPilotDetector;
  const ctx = B ? B.context(location.href) : {kind: 'none'};
  if (ctx.kind === 'none') return;                       // only the local demo and allowlisted employer boards
  if (/(?:^|\/)(?:login|signin|sign-in|auth|signup)(?:\/|\.|$)/i.test(location.pathname)) return;
  if (document.querySelector('input[type=password]')) return;

  let active = false, profile = null, fields = [], guidance = 'Activate to load your verified profile. Nothing is filled automatically.';
  const drafts = new Map();
  const host = document.createElement('div'); host.id = 'applypilot-root'; document.documentElement.append(host);
  const shadow = host.attachShadow({mode: 'closed'});
  const style = document.createElement('link'); style.rel = 'stylesheet'; style.href = chrome.runtime.getURL('assistant.css'); shadow.append(style);
  const bubble = document.createElement('button'); bubble.className = 'bubble'; bubble.textContent = '✦ ApplyPilot'; shadow.append(bubble);
  const panel = document.createElement('aside'); panel.className = 'panel'; panel.hidden = true; shadow.append(panel);
  function node(tag, text, parent, cls) { const n = document.createElement(tag); if (text) n.textContent = text; if (cls) n.className = cls; if (parent) parent.append(n); return n; }
  function button(text,parent,fn) { const b = node('button',text,parent); b.type = 'button'; b.addEventListener('click',fn); return b; }
  async function api(path,body) {
    const r = await chrome.runtime.sendMessage({type:'API',path,body});
    if (!r?.ok) throw new Error(r?.error || 'Backend unavailable');
    return r.data;
  }
  function scan() {
    fields = D.detectFields(document,document);
    if (profile) D.applyProfile(fields,profile);
    chrome.runtime.sendMessage({type:'FIELDS_DETECTED',count:fields.length}).catch(() => {});
    return fields;
  }
  function highlight(f, filled = false) {
    f.el.classList.add(f.sensitive ? 'ap-manual' : filled ? 'ap-filled' : 'ap-focus');
    if (filled) {
      let badge = document.querySelector('[data-ap-badge="'+f.id+'"]');
      if (!badge) { badge = document.createElement('span'); badge.dataset.apBadge = f.id; badge.className = 'ap-check'; badge.textContent = '✓'; badge.setAttribute('aria-label','Filled by ApplyPilot'); document.body.append(badge); }
      const r = f.el.getBoundingClientRect(); badge.style.left = (r.right + scrollX - 22)+'px'; badge.style.top = (r.top + scrollY + 4)+'px';
    }
  }
  function clear() { document.querySelectorAll('.ap-focus,.ap-filled,.ap-manual').forEach(e => e.classList.remove('ap-focus','ap-filled','ap-manual')); document.querySelectorAll('[data-ap-badge]').forEach(e => e.remove()); }
  async function activate() {
    active = true; render();
    try {
      profile = await api('/api/ext/profile'); scan();
      guidance = ctx.kind === 'board'
        ? ctx.label + ' application detected. Profile loaded — review every proposed value, then choose Fill.'
        : 'Profile loaded. Review the proposed values, then choose Fill. Existing values are protected.';
    } catch (e) { guidance = e.message + '. Start the local backend and retry activation.'; }
    render();
  }
  function fill() {
    if (!active || !profile) return;
    scan(); let count = 0, skipped = 0, manual = 0;
    for (const f of fields) {
      if (f.hasValue) { skipped++; continue; }
      if (f.sensitive || f.custom) { manual++; highlight(f); continue; }
      if (f.fillable && D.setNativeValue(f.el, f.suggested_value)) { highlight(f, true); count++; }
    }
    scan();
    guidance = `Filled ${count} fields. Skipped ${skipped} existing values and left ${manual} dropdown or sensitive fields for you. Review every entry before submitting yourself.`;
    render();
  }
  async function suggest(f) {
    if (!active || !profile || f.sensitive) return;
    guidance = 'Drafting from your profile and job context…'; render();
    try {
      const source = new URL(location.href).searchParams.get('source_id') || ctx.sourceId;
      let description = '';
      if (source) {
        try { description = (await api('/api/ext/job-context?source_id='+encodeURIComponent(source))).description || ''; } catch (e) { description = ''; }
      }
      const result = await api('/api/ext/answer',{question:f.label,job_description:description,profile});
      drafts.set(f.el,{answer:String(result.answer || ''),source:String(result.source || 'unknown')});
      guidance = 'Draft ready — review its accuracy, edit, then explicitly insert.';
    } catch(e) { guidance = e.message; }
    render();
  }
  function resume(parent) {
    node('p','Your resume is ready to download — upload it manually.',parent);
    button('Open tailored resume PDF',parent,async () => {
      const {backendUrl = 'http://127.0.0.1:8000'} = await chrome.storage.local.get('backendUrl');
      const raw = new URL(location.href).searchParams.get('resume_url');
      if (!raw) { guidance = 'Generate a tailored resume in Resume Studio first. Download the PDF there, then upload it manually.'; render(); return; }
      try {
        const url = new URL(raw,backendUrl);
        if (url.origin !== new URL(backendUrl).origin || !/^\/api\/resume\/download\/[a-zA-Z0-9_-]+$/.test(url.pathname)) throw new Error('Invalid resume URL');
        window.open(url.href,'_blank','noopener,noreferrer');
      } catch(e) { guidance = 'Only a local tailored-resume PDF URL is accepted.'; render(); }
    });
  }
  function render() {
    panel.replaceChildren();
    const header = node('header','',panel); node('strong','✦ ApplyPilot AI',header); button('×',header,() => {panel.hidden = true; bubble.hidden = false;}); drag(header,panel);
    const body = node('div','',panel,'body');
    const p = D.progress(fields);
    node('p',active ? '● Assistant active' : '○ Assistant inactive',body,'status');
    node('p',ctx.kind === 'board' ? ctx.label : 'Local demo application',body,'board');
    node('p',`${fields.length} detected · ${p.filled}/${p.total} supported fields filled · ${p.percent}%`,body);
    const progress = node('progress','',body); progress.max = 100; progress.value = p.percent;
    button(profile ? 'Refresh profile & rescan' : 'Activate assistant',body,activate);
    const fillButton = button('Fill all supported fields',body,fill); fillButton.disabled = !active || !profile;
    button('Clear highlights',body,clear); button('Rescan page',body,() => {scan();render();});
    node('p',guidance,body,'guidance').setAttribute('role','status');
    node('h2','Detected Fields',body);
    for (const f of fields) {
      const row = node('article','',body,'field'); node('strong',f.label+(f.required ? ' *' : ''),row);
      node('small',`${f.type} · ${f.category}`,row);
      node('p',f.reason || (f.fillable ? 'Ready to fill' : 'Manual review'),row,f.sensitive ? 'amber' : '');
      if (f.suggested_value && !f.sensitive) node('p','Proposed: '+f.suggested_value,row,'value');
      row.addEventListener('mouseenter',() => highlight(f)); row.addEventListener('mouseleave',() => f.el.classList.remove('ap-focus'));
      button('Highlight',row,() => {highlight(f);f.el.scrollIntoView({behavior:'smooth',block:'center'});});
      if (f.category === 'resume') resume(row);
    }
    node('h2','Open Questions',body);
    for (const f of fields.filter(f => f.category === 'question')) {
      const row = node('article','',body,'field'); node('strong',f.label,row);
      if (f.sensitive) { node('p','Requires your confirmation — fill manually',row,'amber'); continue; }
      const b = button('Suggest answer',row,() => suggest(f)); b.disabled = !active || !profile;
      const draft = drafts.get(f.el);
      if (!draft) continue;
      node('small','Draft source: '+draft.source+(draft.source === 'deterministic' ? ' (fallback, not AI-generated)' : ''),row);
      const editor = node('textarea','',row); editor.value = draft.answer; editor.readOnly = true; editor.setAttribute('aria-label','Suggested answer for '+f.label);
      editor.addEventListener('input',() => {draft.answer = editor.value;});
      button('Edit',row,() => {editor.readOnly = false; editor.focus();});
      button('Insert',row,() => {
        if (!active || !D.setNativeValue(f.el,editor.value)) guidance = 'Skipped: already filled or protected. Confirm and edit this answer manually.';
        else {highlight(f,true);guidance = 'Answer inserted. Review it on the application.';}
        scan();render();
      });
      button('Regenerate',row,() => suggest(f)); button('Skip',row,() => {drafts.delete(f.el);render();});
    }
    node('p','Never auto-submit. You review, upload documents, and submit manually. Sensitive questions always require your confirmation.',body,'privacy');
  }
  function drag(handle,target) {
    let start;
    handle.addEventListener('pointerdown',e => {if (e.target.closest('button') && handle !== bubble) return; start = {x:e.clientX,y:e.clientY,left:target.getBoundingClientRect().left,top:target.getBoundingClientRect().top,moved:false};handle.setPointerCapture(e.pointerId);});
    handle.addEventListener('pointermove',e => {if (!start) return; const dx = e.clientX-start.x, dy = e.clientY-start.y;if (Math.abs(dx)+Math.abs(dy)>4) start.moved = true;target.style.right = 'auto';target.style.bottom = 'auto';target.style.left = Math.max(0,Math.min(innerWidth-target.offsetWidth,start.left+dx))+'px';target.style.top = Math.max(0,Math.min(innerHeight-target.offsetHeight,start.top+dy))+'px';});
    handle.addEventListener('pointerup',() => {if (start?.moved) handle.dataset.dragged = 'true';start = null;});
    handle.addEventListener('pointercancel',() => {start = null;});
  }
  function open() {panel.hidden = false;bubble.hidden = true;scan();render();}
  bubble.addEventListener('click',() => {if (bubble.dataset.dragged) {delete bubble.dataset.dragged;return;} open();}); drag(bubble,bubble);
  window.addEventListener('resize',() => {for (const el of [bubble,panel]) {if (el.hidden) continue;const r = el.getBoundingClientRect();el.style.left = Math.max(0,Math.min(r.left,innerWidth-el.offsetWidth))+'px';el.style.top = Math.max(0,Math.min(r.top,innerHeight-el.offsetHeight))+'px';el.style.right = 'auto';el.style.bottom = 'auto';}});
  chrome.runtime.onMessage.addListener((m,_s,reply) => {
    if (m.type === 'OPEN_ASSISTANT') {open();activate();reply({ok:true,count:fields.length,page:ctx.label});}
    else if (m.type === 'GET_FIELD_COUNT') {scan();reply({ok:true,count:fields.length,page:ctx.label});}
    else reply({ok:false});
    return true;
  });
  document.addEventListener('change',e => {if (panel.hidden || !fields.some(f => f.el === e.target)) return;scan();render();});

  // Employer forms render late and asynchronously (React/Remix hydration, Ashby
  // SPA), so keep watching for new controls instead of a single pass.
  let lastSignature = '';
  const signature = list => list.map(f => f.id + ':' + f.label).join('|');
  let timer = null;
  const observer = new MutationObserver(() => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => {
      const list = scan();
      const next = signature(list);
      if (next !== lastSignature) { lastSignature = next; if (!panel.hidden) render(); }
    }, 600);
  });
  observer.observe(document.documentElement, {childList: true, subtree: true});
  scan(); render();
})();
