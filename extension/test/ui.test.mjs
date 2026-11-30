import assert from 'node:assert/strict';
import fs from 'node:fs';
import {JSDOM} from 'jsdom';
const read = p => fs.readFileSync(new URL(p, import.meta.url), 'utf8');

const dom = new JSDOM('<label for="name">Full Name</label><input id="name"><label for="q">Why this internship?</label><textarea id="q"></textarea>',
  {url: 'http://127.0.0.1:8080/apply.html?source_id=test', runScripts: 'outside-only'});
const w = dom.window;
let shadow, listener, requests = [];
const original = w.Element.prototype.attachShadow;
w.Element.prototype.attachShadow = function(options) {shadow = original.call(this, options); return shadow;};
w.chrome = {storage: {local: {get: async () => ({backendUrl: 'http://127.0.0.1:8000'})}},
  runtime: {getURL: p => 'chrome-extension://test/' + p,
    onMessage: {addListener: fn => {listener = fn;}},
    sendMessage: async m => {
      if (m.type !== 'API') return {ok: true};
      requests.push(m);
      return {ok: true, data: m.path === '/api/ext/profile' ? {full_name: 'Jordan Rivera'}
        : m.path.startsWith('/api/ext/job-context') ? {description: 'Build reliable tools'}
        : {answer: 'I enjoy building reliable tools.', source: 'deterministic'}};
    }}};
w.eval(read('../boards.js'));
w.eval(read('../detector.js'));
w.eval(read('../content.js'));

assert.equal(requests.length, 0, 'No profile fetch before activation');
const find = text => Array.from(shadow.querySelectorAll('button')).find(b => b.textContent === text);
shadow.querySelector('.bubble').click();
assert.equal(find('Fill all supported fields').disabled, true);
find('Activate assistant').click(); await new Promise(resolve => setImmediate(resolve));
assert.equal(requests[0].path, '/api/ext/profile'); assert.equal(find('Fill all supported fields').disabled, false);
find('Fill all supported fields').click(); assert.equal(w.document.getElementById('name').value, 'Jordan Rivera');
find('Suggest answer').click(); await new Promise(resolve => setImmediate(resolve));
assert.equal(requests.at(-1).body.job_description, 'Build reliable tools');
assert.equal(w.document.getElementById('q').value, '', 'Suggestions must not insert automatically');
find('Edit').click(); const editor = shadow.querySelector('textarea'); editor.value = 'Reviewed answer'; editor.dispatchEvent(new w.Event('input'));
find('Insert').click(); assert.equal(w.document.getElementById('q').value, 'Reviewed answer');
listener({type: 'GET_FIELD_COUNT'}, null, r => assert.equal(r.count, 2));

// Employer forms render their controls after load; the assistant must rescan.
w.document.body.insertAdjacentHTML('beforeend', '<label for="late">University</label><input id="late">');
await new Promise(resolve => setTimeout(resolve, 900));
listener({type: 'GET_FIELD_COUNT'}, null, r => assert.equal(r.count, 3, 'late-rendered field must be detected'));
console.log('Assistant DOM integration: activation gate, profile fetch, fill, context-aware suggestion, edit/insert, late-rendered rescan and messaging PASS.');
console.log('No automatic insertion or submission observed. Chrome rendering remains unverified.');

// A page outside the allowlist gets no assistant at all.
const other = new JSDOM('<label for="x">Full Name</label><input id="x">', {url: 'https://example.com/apply', runScripts: 'outside-only'});
other.window.chrome = w.chrome;
other.window.eval(read('../boards.js'));
other.window.eval(read('../detector.js'));
other.window.eval(read('../content.js'));
assert.equal(other.window.document.getElementById('applypilot-root'), null, 'no assistant outside the allowlist');
console.log('Non-allowlisted page: assistant not injected.');
