import assert from 'node:assert/strict';
import fs from 'node:fs';
import {JSDOM} from 'jsdom';
const read = p => fs.readFileSync(new URL(p, import.meta.url), 'utf8');

function build(tabUrl, alreadyInjected) {
  const html = read('../popup.html').replace(/<script[\s\S]*?<\/script>/g, '');
  const dom = new JSDOM(html, {url: 'chrome-extension://test/popup.html', runScripts: 'outside-only'});
  const w = dom.window;
  const calls = {injected: [], messages: []};
  w.chrome = {
    runtime: {sendMessage: async () => ({ok: true, data: {full_name: 'Jordan Rivera'}}), getURL: p => p},
    storage: {local: {get: async d => d, set: async () => {}}},
    tabs: {
      query: async () => [{id: 7, url: tabUrl}],
      sendMessage: async (tabId, message) => {
        calls.messages.push(message);
        if (message.type === 'GET_FIELD_COUNT' && !alreadyInjected) throw new Error('Could not establish connection');
        if (message.type === 'GET_FIELD_COUNT') return {count: 12};
        return {count: 33, page: 'ENFOS (greenhouse board: enfos)'};
      }
    },
    scripting: {executeScript: async details => {calls.injected.push(details); return [{result: tabUrl}];}}
  };
  w.eval(read('../boards.js'));
  w.eval(read('../popup.js'));
  return {dom, w, calls};
}

const settle = () => new Promise(resolve => setTimeout(resolve, 50));

// An allowlisted employer page: the assistant is injected, then opened.
{
  const {dom, w, calls} = build('https://job-boards.greenhouse.io/enfos/jobs/4469165009', false);
  await settle();
  w.document.getElementById('open').dispatchEvent(new w.Event('click'));
  await settle();
  assert.equal(calls.injected.length, 1, 'assistant must be injected on an allowlisted page');
  assert.deepEqual(Array.from(calls.injected[0].files), ['boards.js', 'detector.js', 'content.js']);
  assert.equal(calls.injected[0].target.tabId, 7);
  assert.ok(calls.messages.some(m => m.type === 'OPEN_ASSISTANT'), 'assistant must be opened');
  assert.match(w.document.getElementById('status').textContent, /Assistant activated/);
  assert.match(w.document.getElementById('page').textContent, /ENFOS/);
  assert.match(w.document.getElementById('count').textContent, /33/);
  console.log('Popup activation on an allowlisted employer page: injected and opened (' + calls.injected[0].files.join(', ') + ').');
}

// The local demo keeps its automatic content script: no injection needed.
{
  const {dom, w, calls} = build('http://127.0.0.1:8080/apply.html', true);
  await settle();
  w.document.getElementById('open').dispatchEvent(new w.Event('click'));
  await settle();
  assert.equal(calls.injected.length, 0, 'the local demo must not need an injection');
  assert.ok(calls.messages.some(m => m.type === 'OPEN_ASSISTANT'));
  console.log('Popup activation on the local demo: reused the existing content script, no injection.');
}

// A page outside the allowlist is refused before anything is injected.
{
  const {dom, w, calls} = build('https://job-boards.greenhouse.io/airbnb/jobs/1', false);
  await settle();
  w.document.getElementById('open').dispatchEvent(new w.Event('click'));
  await settle();
  assert.equal(calls.injected.length, 0, 'nothing may be injected on a non-allowlisted page');
  assert.equal(calls.messages.filter(m => m.type === 'OPEN_ASSISTANT').length, 0);
  assert.match(w.document.getElementById('status').textContent, /not on the ApplyPilot allowlist/);
  console.log('Popup activation on a non-allowlisted page: refused, nothing injected.');
}
console.log('PASS: popup activation flow');
