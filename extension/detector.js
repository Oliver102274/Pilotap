(function () {
  'use strict';
  // Shared detection + profile-mapping rules. Loaded by content.js and by the
  // headless tests so both exercise exactly the same logic.
  const MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];
  const CATEGORY_RULES = [
    ['email', ['email','e-mail']],
    ['phone', ['phone','mobile','telephone']],
    ['linkedin', ['linkedin','linked in']],
    ['github', ['github','git hub']],
    ['portfolio', ['portfolio','personal website']],
    ['gpa', ['gpa','grade point average']],
    ['graduation_date', ['graduation','grad date','expected graduation','completion date','end date month','end date year']],
    ['first_name', ['first name','given name','firstname']],
    ['last_name', ['last name','surname','family name','lastname']],
    ['major', ['major','field of study','concentration','discipline']],
    ['degree', ['degree']],
    ['university', ['university','college','institution','school']],
    ['country', ['country']],
    ['location', ['location','city','address','located','based in']],
    ['skills', ['skill','tech stack','technologies']],
    ['work_experience', ['work experience','work history','employment history','professional experience']],
    ['full_name', ['full name','applicant name','candidate name','your name']]
  ];
  const SENSITIVE = [
    'authorized to work','work authorization','legally authorized','eligible to work','sponsorship','visa',
    'disability','disabled','gender','race','racial','ethnicity','ethnic background','ethnic','hispanic','latino',
    'sexual orientation','transgender','veteran','citizenship','security clearance','willing to relocate',
    'background check','salary','compensation','expected hourly pay','hourly pay','pay rate','desired pay',
    'expected pay','demographic','disclosure'
  ];
  const SECRET = ['password','ssn','social security'];
  const SKILL_LABELS = ['technical skills','skills','work experience','work history','professional experience'];
  const norm = s => String(s ?? '').toLowerCase().replace(/[_-]/g,' ').replace(/\s+/g,' ').trim();
  const matchesAny = (s, keys) => keys.some(k => norm(s).includes(k));
  const raw = n => (n?.textContent || '').replace(/\s+/g,' ').trim();
  const labelText = s => String(s || '').replace(/\s*\*+\s*$/,'').trim();

  // Label resolution order: label[for] -> wrapping label -> aria-label ->
  // aria-labelledby -> name/id/placeholder/title -> nearest sibling text.
  // `strip` removes the trailing "*" marker used for display; the raw text is
  // kept so the required-marker check still sees it.
  function getLabel(el, doc = el.ownerDocument, strip = true) {
    const finish = t => strip ? labelText(t) : String(t || '').trim();
    if (el.type === 'file') {
      // Employer upload widgets label the group, not the input (e.g. "Resume/CV").
      const group = el.closest('[role="group"][aria-labelledby]');
      if (group) {
        const t = raw(doc.getElementById(group.getAttribute('aria-labelledby')));
        if (t) return finish(t);
      }
    }
    const associated = Array.from(doc.querySelectorAll('label[for]')).find(l => l.htmlFor === el.id && el.id);
    if (raw(associated)) return finish(raw(associated));
    if (raw(el.closest('label'))) return finish(raw(el.closest('label')));
    if (el.getAttribute('aria-label')) return finish(el.getAttribute('aria-label'));
    const refs = (el.getAttribute('aria-labelledby') || '').split(/\s+/).map(id => raw(doc.getElementById(id))).filter(Boolean).join(' ');
    if (refs) return finish(refs);
    for (const key of ['name','id','placeholder','title']) if (el.getAttribute(key)) return finish(el.getAttribute(key));
    let node = el;
    for (let level = 0; node && level < 3; level++, node = node.parentElement) {
      let prev = node.previousElementSibling;
      while (prev) { if (raw(prev) && raw(prev).length < 180) return finish(raw(prev)); prev = prev.previousElementSibling; }
    }
    return '(unlabelled field)';
  }

  // React-style comboboxes and multi-selects cannot be driven by setting .value.
  function isCustomControl(el) {
    return el.getAttribute('role') === 'combobox' || el.hasAttribute('aria-haspopup') ||
      (el.getAttribute('aria-autocomplete') && el.getAttribute('aria-autocomplete') !== 'off');
  }

  function classify(label, el) {
    if (el.type === 'file') return /resume|\bcv\b/i.test(label) ? 'resume' : 'document';
    if (/enter manually|paste/i.test(label)) return 'document';
    if (el.tagName === 'TEXTAREA' && !matchesAny(label, SKILL_LABELS)) return 'question';
    if (/preferred|nickname|middle name/i.test(label)) return 'unknown';
    return CATEGORY_RULES.find(([, keys]) => matchesAny(label, keys))?.[0] || 'unknown';
  }

  function splitName(full) {
    const parts = String(full || '').trim().split(/\s+/).filter(Boolean);
    return {first: parts[0] || '', last: parts.slice(1).join(' ')};
  }

  function dateForLabel(value, label) {
    const s = String(value || '').trim();
    if (!s) return '';
    const parts = s.match(/^(\d{4})[-/](\d{1,2})/);
    const year = parts ? parts[1] : (s.match(/\b(?:19|20)\d{2}\b/) || [''])[0];
    const l = norm(label);
    if (l.includes('year')) return year;
    if (l.includes('month') && parts) return MONTHS[Number(parts[2]) - 1] || '';
    return s;
  }

  function suggestedValue(category, p = {}, label = '') {
    if (category === 'skills') return (p.skills_technical || []).join(', ');
    if (category === 'work_experience') {
      return (p.work_experience || [])
        .map(j => [[j.role, j.company].filter(Boolean).join(' at '), j.description, ...(j.bullets || [])].filter(Boolean).join('\n'))
        .join('\n\n');
    }
    if (category === 'first_name') return splitName(p.full_name).first;
    if (category === 'last_name') return splitName(p.full_name).last;
    if (category === 'graduation_date') return dateForLabel(p.graduation_date, label);
    if (['resume','question','unknown','document','country'].includes(category)) return '';
    return String(p[category] ?? '');
  }

  function currentValue(el) {
    if (el.type === 'file') return el.files?.length ? '[file selected]' : '';
    if (el.type === 'checkbox' || el.type === 'radio') return el.checked ? 'Selected' : '';
    return String(el.value ?? '');
  }

  function detectFields(root, doc = root.ownerDocument || root) {
    return Array.from(root.querySelectorAll('input,textarea,select')).flatMap((el, i) => {
      if (el.closest('#applypilot-root') || ['password','hidden','submit','button','reset','image'].includes(el.type) ||
          el.disabled || el.readOnly || el.hidden || el.getAttribute('aria-hidden') === 'true') return [];
      const rawLabel = getLabel(el, doc, false);
      const label = labelText(rawLabel);
      // Secrets are excluded before their values are ever read.
      if (matchesAny(label, SECRET)) return [];
      const category = classify(label, el);
      const sensitive = matchesAny(label, SENSITIVE);
      const custom = isCustomControl(el);
      const value = currentValue(el), hasValue = !!value.trim();
      const manualOnly = sensitive || custom || ['resume','question','unknown','document'].includes(category) ||
        ['checkbox','radio','file'].includes(el.type);
      let reason = '';
      if (sensitive) reason = 'Requires your confirmation — fill manually';
      else if (custom) reason = 'Custom dropdown — choose manually';
      else if (hasValue) reason = 'Already filled — will not overwrite';
      else if (category === 'resume' || category === 'document') reason = 'Manual upload only';
      else if (category === 'question') reason = 'Suggestion available';
      else if (manualOnly) reason = 'No profile value — fill manually';
      return [{id: 'apf_' + i, el, label, type: el.type || el.tagName.toLowerCase(), category, custom,
        required: el.required || el.getAttribute('aria-required') === 'true' || /\*|\brequired\b/i.test(rawLabel),
        value, hasValue, sensitive, manualOnly, suggested_value: '', fillable: false, reason}];
    });
  }

  function applyProfile(fields, profile) {
    for (const f of fields) {
      f.suggested_value = f.sensitive ? '' : suggestedValue(f.category, profile, f.label);
      f.fillable = !f.manualOnly && !f.hasValue && !!f.suggested_value.trim();
      if (f.hasValue && !f.sensitive && !f.custom) f.reason = 'Already filled — will not overwrite';
    }
    return fields;
  }

  function setNativeValue(el, value) {
    const w = el.ownerDocument.defaultView;
    const label = getLabel(el);
    if (['file','password','checkbox','radio'].includes(el.type) || isCustomControl(el) ||
        matchesAny(label, SECRET) || matchesAny(label, SENSITIVE) || currentValue(el).trim() ||
        el.disabled || el.readOnly) return false;
    const proto = el.tagName === 'TEXTAREA' ? w.HTMLTextAreaElement.prototype
      : el.tagName === 'SELECT' ? w.HTMLSelectElement.prototype : w.HTMLInputElement.prototype;
    if (el.tagName === 'SELECT') {
      const opt = Array.from(el.options).find(o => norm(o.value) === norm(value) || norm(o.textContent) === norm(value));
      if (!opt) return false;
      value = opt.value;
    }
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, value);
    el.dispatchEvent(new w.Event('input', {bubbles: true}));
    el.dispatchEvent(new w.Event('change', {bubbles: true}));
    return !!currentValue(el).trim();
  }

  function progress(fields) {
    const supported = fields.filter(f => !f.sensitive && !f.custom && !['unknown','resume','question','document'].includes(f.category) &&
      !['checkbox','radio'].includes(f.type));
    const filled = supported.filter(f => f.hasValue).length;
    return {total: supported.length, filled, percent: supported.length ? Math.round(filled / supported.length * 100) : 0};
  }

  const api = {getLabel, classify, detectFields, applyProfile, suggestedValue, currentValue, setNativeValue, progress, matchesAny, isCustomControl, splitName, dateForLabel};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  globalThis.ApplyPilotDetector = api;
})();
