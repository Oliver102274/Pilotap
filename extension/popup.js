'use strict';
const B = globalThis.ApplyPilotBoards;
const statusEl = document.getElementById('status');
const pageEl = document.getElementById('page');
const countEl = document.getElementById('count');
const backend = document.getElementById('backend');

async function connection() {
  statusEl.textContent = 'Checking backend…';
  try {
    const r = await chrome.runtime.sendMessage({type:'API',path:'/api/ext/profile'});
    if (!r?.ok) throw new Error(r?.error || 'No response');
    statusEl.textContent = '● Local backend connected';
  } catch(e) { statusEl.textContent = 'Backend unavailable: '+e.message; }
}
async function currentTab() { return (await chrome.tabs.query({active:true,currentWindow:true}))[0]; }

async function tabUrl(tab) {
  if (tab.url) return tab.url;
  // activeTab normally exposes the active tab's URL; ask the page itself if not.
  try {
    const [result] = await chrome.scripting.executeScript({target:{tabId:tab.id},func:() => location.href});
    return result && result.result;
  } catch (e) { return ''; }
}

function describe(url) {
  if (!url) return {kind:'unknown', label:'This tab’s URL is not visible to the extension'};
  const ctx = B.context(url);
  if (ctx.kind === 'none') return {kind:'none', label:'Not an allowlisted page'};
  return ctx;
}

async function activateOnTab(tab) {
  // The assistant is only injected on pages the allowlist permits.
  const known = describe(await tabUrl(tab));
  if (known.kind === 'none') { statusEl.textContent = 'This page is not on the ApplyPilot allowlist (local demo, ENFOS, DoorDash USA, Notion).'; return; }
  if (known.kind === 'unknown') { statusEl.textContent = 'Chrome did not expose this tab’s URL. Reload the page and try again.'; return; }
  let injected = false;
  try { await chrome.tabs.sendMessage(tab.id,{type:'GET_FIELD_COUNT'}); }
  catch (e) {
    try {
      await chrome.scripting.executeScript({target:{tabId:tab.id},files:['boards.js','detector.js','content.js']});
      injected = true;
    } catch (err) { statusEl.textContent = 'Could not start the assistant here: '+err.message; return; }
  }
  try {
    const r = await chrome.tabs.sendMessage(tab.id,{type:'OPEN_ASSISTANT'});
    countEl.textContent = 'Detected fields: '+r.count;
    pageEl.textContent = 'Page: '+known.label+(injected ? ' (assistant activated)' : ' (assistant already active)');
    statusEl.textContent = 'Assistant activated. Review every value, then submit the application yourself.';
  } catch (e) { statusEl.textContent = 'The assistant could not open on this page: '+e.message; }
}

document.getElementById('save').addEventListener('click',async () => {
  try {
    const url = new URL(backend.value);
    if (!['http://127.0.0.1:8000','http://localhost:8000'].includes(url.origin) || url.pathname !== '/' || url.search || url.hash || url.username || url.password) throw new Error('Use http://127.0.0.1:8000 or http://localhost:8000.');
    await chrome.storage.local.set({backendUrl:url.origin}); await connection();
  } catch(e) { statusEl.textContent = e.message; }
});
document.getElementById('open').addEventListener('click',async () => {
  try {
    const tab = await currentTab();
    if (!tab) { statusEl.textContent = 'No active tab found.'; return; }
    await activateOnTab(tab);
  } catch(e) { statusEl.textContent = e.message; }
});
(async () => {
  const settings = await chrome.storage.local.get({backendUrl:'http://127.0.0.1:8000'}); backend.value = settings.backendUrl;
  await connection();
  try {
    const tab = await currentTab();
    if (!tab) { countEl.textContent = 'Detected fields: —'; return; }
    const known = describe(tab.url);
    pageEl.textContent = 'Page: '+(known.kind === 'none' ? 'not allowlisted' : known.label);
    const r = await chrome.tabs.sendMessage(tab.id,{type:'GET_FIELD_COUNT'});
    countEl.textContent = 'Detected fields: '+r.count;
  } catch(e) { countEl.textContent = 'Detected fields: open the local demo or an allowlisted job page'; }
})();
