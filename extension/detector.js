(function () {
  'use strict';
  const categories = [
    ['email', ['email','e-mail']], ['phone',['phone','mobile','telephone']],
    ['linkedin',['linkedin','linked in']], ['github',['github','git hub']],
    ['portfolio',['portfolio','personal website']], ['gpa',['gpa','grade point average']],
    ['graduation_date',['graduation','grad date']], ['major',['major','field of study','concentration']],
    ['degree',['degree']], ['university',['university','college','institution','school']],
    ['location',['location','city','address','country']], ['skills',['skill','tech stack','technologies']],
    ['work_experience',['work experience','work history','employment history','professional experience']],
    ['full_name',['full name','applicant name','candidate name','your name']]
  ];
  const sensitive = ['authorized to work','work authorization','legally authorized','eligible to work','sponsorship','visa','disability','disabled','gender','race','veteran','ethnicity','citizenship','security clearance','willing to relocate','background check','salary','compensation','demographic','disclosure'];
  const secret = ['password','ssn','social security'];
  const norm = s => String(s ?? '').toLowerCase().replace(/[_-]/g,' ').replace(/\s+/g,' ').trim();
  const matchesAny = (s, keys) => keys.some(k => norm(s).includes(k));
  const text = n => (n?.textContent || '').replace(/\s+/g,' ').trim();
  function getLabel(el, doc = el.ownerDocument) {
    const associated = Array.from(doc.querySelectorAll('label[for]')).find(l => l.htmlFor === el.id && el.id);
    if (text(associated)) return text(associated);
    if (text(el.closest('label'))) return text(el.closest('label'));
    if (el.getAttribute('aria-label')) return el.getAttribute('aria-label');
    const refs = (el.getAttribute('aria-labelledby') || '').split(/\s+/).map(id => text(doc.getElementById(id))).filter(Boolean).join(' ');
    if (refs) return refs;
    for (const key of ['name','id','placeholder','title']) if (el.getAttribute(key)) return el.getAttribute(key);
    let node = el;
    for (let level = 0; node && level < 3; level++, node = node.parentElement) {
      let prev = node.previousElementSibling;
      while (prev) { if (text(prev) && text(prev).length < 180) return text(prev); prev = prev.previousElementSibling; }
    }
    return '(unlabelled field)';
  }
  function classify(label, el) {
    if (el.type === 'file') return 'resume';
    if (el.tagName === 'TEXTAREA' && !matchesAny(label,['technical skills','skills','work experience','work history','professional experience'])) return 'question';
    return categories.find(([, keys]) => matchesAny(label, keys))?.[0] || 'unknown';
  }
  function suggestedValue(category, p = {}) {
    if (category === 'skills') return (p.skills_technical || []).join(', ');
    if (category === 'work_experience') return (p.work_experience || []).map(j => [ [j.role,j.company].filter(Boolean).join(' at '),j.description,...(j.bullets || []) ].filter(Boolean).join('\n')).join('\n\n');
    if (['resume','question','unknown'].includes(category)) return '';
    return String(p[category] ?? '');
  }
  function currentValue(el) {
    if (el.type === 'file') return el.files?.length ? '[file selected]' : '';
    if (el.type === 'checkbox' || el.type === 'radio') return el.checked ? 'Selected' : '';
    return String(el.value ?? '');
  }
  function detectFields(root, doc = root.ownerDocument || root) {
    return Array.from(root.querySelectorAll('input,textarea,select')).flatMap((el, i) => {
      if (el.closest('#applypilot-root') || ['password','hidden','submit','button','reset','image'].includes(el.type) || el.disabled || el.readOnly || el.hidden || el.getAttribute('aria-hidden') === 'true') return [];
      const label = getLabel(el,doc);
      // Exclude secrets before accessing their values.
      if (matchesAny(label,secret)) return [];
      const category = classify(label,el), manual = matchesAny(label,sensitive);
      const value = currentValue(el), hasValue = !!value.trim();
      return [{ id:'apf_'+i, el, label, type:el.type || el.tagName.toLowerCase(), category,
        required:el.required || /\*|\brequired\b/i.test(label), value, hasValue,
        sensitive:manual, manualOnly:manual || ['resume','question','unknown'].includes(category) || ['checkbox','radio','file'].includes(el.type),
        suggested_value:'', fillable:false,
        reason:manual ? 'Requires your confirmation — fill manually' : hasValue ? 'Already filled — will not overwrite' : '' }];
    });
  }
  function applyProfile(fields,profile) {
    for (const f of fields) {
      f.suggested_value = f.sensitive ? '' : suggestedValue(f.category,profile);
      f.fillable = !f.manualOnly && !f.hasValue && !!f.suggested_value.trim();
      if (f.hasValue && !f.sensitive) f.reason = 'Already filled — will not overwrite';
    }
    return fields;
  }
  function setNativeValue(el,value) {
    const w = el.ownerDocument.defaultView;
    const label = getLabel(el);
    if (['file','password','checkbox','radio'].includes(el.type) || matchesAny(label,secret) || matchesAny(label,sensitive) || currentValue(el).trim() || el.disabled || el.readOnly) return false;
    const proto = el.tagName === 'TEXTAREA' ? w.HTMLTextAreaElement.prototype : el.tagName === 'SELECT' ? w.HTMLSelectElement.prototype : w.HTMLInputElement.prototype;
    if (el.tagName === 'SELECT') {
      const opt = Array.from(el.options).find(o => norm(o.value) === norm(value) || norm(o.textContent) === norm(value));
      if (!opt) return false;
      value = opt.value;
    }
    Object.getOwnPropertyDescriptor(proto,'value').set.call(el,value);
    el.dispatchEvent(new w.Event('input',{bubbles:true})); el.dispatchEvent(new w.Event('change',{bubbles:true}));
    return !!currentValue(el).trim();
  }
  function progress(fields) {
    const supported = fields.filter(f => !f.sensitive && !['unknown','resume','question'].includes(f.category) && !['checkbox','radio'].includes(f.type));
    const filled = supported.filter(f => f.hasValue).length;
    return {total:supported.length,filled,percent:supported.length ? Math.round(filled / supported.length * 100) : 0};
  }
  const api = {getLabel,classify,detectFields,applyProfile,suggestedValue,currentValue,setNativeValue,progress,matchesAny};
  if (typeof module !== 'undefined') module.exports = api;
  globalThis.ApplyPilotDetector = api;
})();
