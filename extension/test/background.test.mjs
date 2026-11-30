import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
let listener, badge, badgeColor;
const calls = [];
const context = {
 URL, AbortSignal,
 chrome: {
  runtime:{onMessage:{addListener:fn=>{listener=fn;}}},
  storage:{local:{get:async defaults=>defaults}},
  action:{setBadgeText:value=>{badge=value;},setBadgeBackgroundColor:value=>{badgeColor=value;}}
 },
 fetch:async (url,options)=>{calls.push({url,options});return {ok:true,json:async()=>({answer:'Verified draft',source:'deterministic'})};}
};
vm.runInNewContext(fs.readFileSync(new URL('../background.js',import.meta.url),'utf8'),context);
const send = (message,sender={})=>new Promise(resolve=>listener(message,sender,resolve));
await send({type:'FIELDS_DETECTED',count:21},{tab:{id:7}});
assert.equal(badge.tabId,7);assert.equal(badge.text,'21');assert.equal(badgeColor.color,'#6558e8');
await send({type:'API',path:'/api/ext/profile'});
assert.equal(calls.at(-1).url,'http://127.0.0.1:8000/api/ext/profile');assert.equal(calls.at(-1).options.method,'GET');
const body={question:'Why this role?',job_description:'Build software',profile:{full_name:'Jordan'}};
await send({type:'API',path:'/api/ext/answer',body});
assert.equal(calls.at(-1).options.method,'POST');assert.deepEqual(JSON.parse(calls.at(-1).options.body),body);
await send({type:'API',path:'/api/ext/job-context?source_id=demo-google-ai-001'});
assert.equal(calls.at(-1).options.method,'GET');
const before=calls.length;
assert.equal((await send({type:'API',path:'/api/applications'})).ok,false);assert.equal(calls.length,before);
context.chrome.storage.local.get=async()=>({backendUrl:'https://example.com'});
assert.equal((await send({type:'API',path:'/api/ext/profile'})).ok,false);assert.equal(calls.length,before);
context.chrome.storage.local.get=async defaults=>defaults;
context.fetch=async()=>({ok:false,status:503});
assert.match((await send({type:'API',path:'/api/ext/profile'})).error,/HTTP 503/);
console.log('Background messaging: badge 21; profile/context GET; answer POST; request body preservation PASS.');
console.log('Background safety: unsupported routes and remote origins blocked; HTTP errors surfaced PASS.');
