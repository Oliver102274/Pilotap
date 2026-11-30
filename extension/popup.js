'use strict';
const statusEl = document.getElementById('status');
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
    const r = await chrome.tabs.sendMessage(tab.id,{type:'OPEN_ASSISTANT'});
    document.getElementById('count').textContent = 'Detected fields: '+r.count;
  } catch(e) { statusEl.textContent = 'Open the demo application at http://127.0.0.1:8080/apply.html, then reload it. Login pages are excluded.'; }
});
(async () => {
  const settings = await chrome.storage.local.get({backendUrl:'http://127.0.0.1:8000'}); backend.value = settings.backendUrl;
  await connection();
  try { const tab = await currentTab(); const r = await chrome.tabs.sendMessage(tab.id,{type:'GET_FIELD_COUNT'}); document.getElementById('count').textContent = 'Detected fields: '+r.count; } catch(e) { document.getElementById('count').textContent = 'Detected fields: open the local demo'; }
})();
