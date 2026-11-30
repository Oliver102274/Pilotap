import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createRequire} from 'node:module';
import {JSDOM} from 'jsdom';
const require = createRequire(import.meta.url);
const D = require('../detector.js');
const B = require('../boards.js');

// Real employer form markup captured from the live posting pages.
const FIXTURES = new URL('./fixtures/', import.meta.url);
const PROFILE = {full_name:'Jordan Rivera', email:'jordan.rivera@university.edu', phone:'+1 (305) 555-0142',
  location:'Miami, FL', university:'University of Miami', degree:'Bachelor of Science', major:'Data Science',
  gpa:'3.85', graduation_date:'2027-05-15', linkedin:'https://linkedin.com/in/jordan',
  github:'https://github.com/jordan', portfolio:'https://jordan.dev',
  skills_technical:['Python','SQL'], work_experience:[{role:'Data Analyst Intern', company:'Acme Corp', description:'Built dashboards'}]};

function load(fixture, url) {
  const html = fs.readFileSync(new URL(fixture, FIXTURES), 'utf8');
  return new JSDOM('<!doctype html><html><body>' + html + '</body></html>', {url});
}
function analyze(fixture, url) {
  const dom = load(fixture, url);
  return {dom, fields: D.applyProfile(D.detectFields(dom.window.document), PROFILE)};
}
const exact = (fields, label) => fields.find(f => f.label === label);
const like = (fields, needle) => fields.find(f => f.label.toLowerCase().includes(needle.toLowerCase()));

// ---------------------------------------------------------------- ENFOS
{
  const {dom, fields} = analyze('enfos-greenhouse-form.html', 'https://job-boards.greenhouse.io/enfos/jobs/4469165009');
  assert.ok(fields.length >= 30, 'ENFOS form should expose many controls, got ' + fields.length);

  const first = exact(fields, 'First Name');
  const last = exact(fields, 'Last Name');
  assert.equal(first.category, 'first_name'); assert.equal(first.fillable, true); assert.equal(first.suggested_value, 'Jordan');
  assert.equal(last.category, 'last_name'); assert.equal(last.fillable, true); assert.equal(last.suggested_value, 'Rivera');
  assert.equal(exact(fields, 'Preferred First Name').fillable, false, 'preferred name must not be auto-filled');
  assert.equal(exact(fields, 'Email').fillable, true);
  assert.equal(exact(fields, 'Phone').fillable, true);

  const country = exact(fields, 'Country');
  assert.equal(country.category, 'country');
  assert.equal(country.fillable, false, 'country has no profile value');
  assert.equal(country.suggested_value, '', 'country must not fall back to the city');

  for (const label of ['Location (City)', 'School', 'Degree', 'Discipline', 'End date month']) {
    const f = exact(fields, label);
    assert.ok(f, 'missing control: ' + label);
    assert.equal(f.custom, true, label + ' is a custom dropdown');
    assert.equal(f.fillable, false, label + ' must not be filled by setting .value');
  }
  const year = exact(fields, 'End date year');
  assert.equal(year.category, 'graduation_date');
  assert.equal(year.fillable, true);
  assert.equal(year.suggested_value, '2027', 'graduation year must be the year part only');

  assert.equal(exact(fields, 'LinkedIn Profile').fillable, true);
  assert.equal(like(fields, 'GitHub or portfolio link').fillable, true);
  assert.equal(like(fields, 'Tell us about a project you built').category, 'question');

  for (const needle of ['legally authorized to work', 'require visa sponsorship', 'expected hourly pay',
                        'gender identity', 'racial/ethnic background', 'sexual orientation', 'transgender',
                        'veteran', 'Hispanic/Latino']) {
    const f = like(fields, needle);
    assert.ok(f, 'missing sensitive control: ' + needle);
    assert.equal(f.sensitive, true, needle + ' must be sensitive');
    assert.equal(f.manualOnly, true);
    assert.equal(f.fillable, false);
    assert.equal(f.suggested_value, '');
  }

  const resume = exact(fields, 'Resume/CV');
  assert.equal(resume.type, 'file');
  assert.equal(resume.fillable, false, 'resume upload stays manual');
  assert.equal(exact(fields, 'Cover Letter').fillable, false);

  // Fill: only the safe text fields change.
  let inputs = 0, changes = 0;
  dom.window.document.addEventListener('input', () => inputs++);
  dom.window.document.addEventListener('change', () => changes++);
  let filled = 0;
  for (const f of fields) if (f.fillable && D.setNativeValue(f.el, f.suggested_value)) filled++;
  assert.ok(filled >= 6, 'expected several safe fields to fill, got ' + filled);
  assert.equal(dom.window.document.getElementById('first_name').value, 'Jordan');
  assert.equal(dom.window.document.getElementById('last_name').value, 'Rivera');
  assert.equal(dom.window.document.getElementById('email').value, PROFILE.email);
  assert.equal(dom.window.document.getElementById('end-year--0').value, '2027');
  assert.equal(inputs, filled); assert.equal(changes, filled);
  for (const id of ['country', 'candidate-location', 'school--0', 'degree--0', 'discipline--0', 'end-month--0']) {
    assert.equal(dom.window.document.getElementById(id).value, '', 'custom dropdown must stay empty: ' + id);
  }
  for (const needle of ['legally authorized to work', 'require visa sponsorship', 'expected hourly pay', 'gender identity']) {
    assert.equal(like(fields, needle).el.value, '', 'sensitive control must stay empty: ' + needle);
  }
  assert.equal(dom.window.document.getElementById('resume').files.length, 0, 'no document may be uploaded');
  assert.equal(dom.window.document.getElementById('cover_letter').files.length, 0);
  console.log('ENFOS Greenhouse form: ' + fields.length + ' controls detected; ' + filled + ' safe fields filled; ' +
    fields.filter(f => f.sensitive).length + ' sensitive fields left untouched; custom dropdowns left empty.');
}

// ---------------------------------------------------------------- DOORDASH
{
  const {dom, fields} = analyze('doordash-greenhouse-form.html', 'https://job-boards.greenhouse.io/doordashusa/jobs/8171041');
  assert.ok(fields.length >= 40, 'DoorDash form should expose many controls, got ' + fields.length);
  assert.equal(exact(fields, 'First Name').fillable, true);
  assert.equal(exact(fields, 'Last Name').fillable, true);
  assert.equal(exact(fields, 'Email').fillable, true);
  assert.equal(exact(fields, 'Phone').fillable, true);
  assert.equal(exact(fields, 'LinkedIn Profile').fillable, true);
  for (const needle of ['legally authorized to work', 'how would you describe your gender', 'Race (', 'veteran', 'disability']) {
    const f = like(fields, needle);
    assert.ok(f, 'missing sensitive control: ' + needle);
    assert.equal(f.sensitive, true, needle + ' must be sensitive');
    assert.equal(f.fillable, false);
  }
  assert.equal(fields.filter(f => f.type === 'checkbox').every(f => !f.fillable), true, 'checkboxes stay manual');
  assert.equal(fields.filter(f => f.type === 'file').every(f => !f.fillable), true, 'uploads stay manual');
  const gpa = like(fields, 'most recent GPA');
  assert.ok(gpa, 'DoorDash GPA control missing');
  assert.equal(gpa.fillable, false, 'custom GPA dropdown must not be filled');
  console.log('DoorDash Greenhouse form: ' + fields.length + ' controls detected; ' +
    fields.filter(f => f.sensitive).length + ' sensitive fields left untouched; ' +
    fields.filter(f => f.custom).length + ' custom dropdowns left empty.');
}

// -------------------------------------------------- dynamically rendered form
{
  // Ashby renders its form client-side, so controls appear after load.
  const dom = new JSDOM('<!doctype html><html><body><div id="root"></div></body></html>',
    {url: 'https://jobs.ashbyhq.com/notion/27090d0f-07d3-419b-adaa-837b5e22f947/application'});
  const before = D.detectFields(dom.window.document).length;
  dom.window.document.getElementById('root').innerHTML =
    '<label for="af_full">Full Name</label><input id="af_full"><label for="af_email">Email</label><input id="af_email">';
  const after = D.detectFields(dom.window.document);
  assert.equal(before, 0);
  assert.equal(after.length, 2, 'late-rendered controls must be detected on a rescan');
  assert.deepEqual(after.map(f => f.category).sort(), ['email', 'full_name']);
  console.log('Client-rendered form: controls added after load are detected on rescan (2 found).');
}

// ------------------------------------------------------------- page allowlist
{
  const allowed = ['https://job-boards.greenhouse.io/enfos/jobs/4469165009',
                   'https://job-boards.greenhouse.io/doordashusa/jobs/8171041',
                   'https://jobs.ashbyhq.com/notion/27090d0f-07d3-419b-adaa-837b5e22f947/application',
                   'http://127.0.0.1:8080/apply.html'];
  for (const url of allowed) assert.equal(B.context(url).kind !== 'none', true, 'should be allowed: ' + url);
  const refused = ['https://job-boards.greenhouse.io/airbnb/jobs/1', 'https://jobs.ashbyhq.com/stripe/123',
                   'https://example.com/apply', 'https://boards.greenhouse.io/enfos/other', 'http://127.0.0.1:8080.evil.com/x'];
  for (const url of refused) assert.equal(B.context(url).kind, 'none', 'must be refused: ' + url);
  assert.equal(B.context('https://job-boards.greenhouse.io/enfos/jobs/4469165009').sourceId, 'greenhouse-enfos-4469165009');
  assert.equal(B.context('https://jobs.ashbyhq.com/notion/27090d0f-07d3-419b-adaa-837b5e22f947/application').sourceId,
    'ashby-notion-27090d0f-07d3-419b-adaa-837b5e22f947');
  console.log('Page allowlist: 4 permitted URLs accepted, 5 unrelated URLs refused.');
}
console.log('PASS: employer form regression');
