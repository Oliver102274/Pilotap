'use strict';
const DEFAULT_BACKEND = 'http://127.0.0.1:8000';
const backendOrigins = new Set(['http://127.0.0.1:8000', 'http://localhost:8000']);
chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (message.type === 'FIELDS_DETECTED' && sender.tab?.id) {
    const count = Math.max(0, Number(message.count) || 0);
    chrome.action.setBadgeText({tabId:sender.tab.id,text:count ? String(count) : ''});
    chrome.action.setBadgeBackgroundColor({tabId:sender.tab.id,color:'#6558e8'});
    respond({ok:true});
    return;
  }
  if (message.type !== 'API') return;
  (async () => {
    const settings = await chrome.storage.local.get({backendUrl:DEFAULT_BACKEND});
    const base = new URL(settings.backendUrl).origin;
    if (!backendOrigins.has(base)) throw new Error('Backend must use localhost or 127.0.0.1 on port 8000.');
    const path = String(message.path || '');
    if (!/^\/api\/ext\/(profile|answer|job-context)(\?|$)/.test(path)) throw new Error('Unsupported API route.');
    const method = path === '/api/ext/answer' ? 'POST' : 'GET';
    const response = await fetch(base + path,{method,headers:{'Content-Type':'application/json'},body:method === 'POST' ? JSON.stringify(message.body) : undefined,signal:AbortSignal.timeout(30000)});
    if (!response.ok) throw new Error('Backend returned HTTP ' + response.status);
    return await response.json();
  })().then(data => respond({ok:true,data})).catch(error => respond({ok:false,error:error.message}));
  return true;
});
