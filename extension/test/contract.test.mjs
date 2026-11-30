import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = p => fs.readFileSync(new URL(p, import.meta.url), 'utf8');
const manifest = JSON.parse(read('../manifest.json'));
const content = read('../content.js');

assert.equal(manifest.manifest_version, 3, 'manifest must stay Manifest V3');
assert.equal(manifest.name, 'ApplyPilot AI — Application Assistant');
const forbidden = new Set(['tabs', 'cookies', 'webRequest', 'webRequestBlocking', 'debugger', 'history', '<all_urls>']);
for (const permission of [...(manifest.permissions || []), ...(manifest.host_permissions || [])]) {
  assert.equal(forbidden.has(permission), false, 'forbidden permission requested: ' + permission);
}
for (const host of manifest.host_permissions || []) {
  assert.match(host, /127\.0\.0\.1|localhost/, 'host permission must stay local-only: ' + host);
}
// Employer pages are reached with activeTab on explicit activation, not with a
// standing host permission, so the content script only auto-loads on the demo.
for (const script of manifest.content_scripts || []) {
  for (const match of script.matches || []) {
    assert.match(match, /127\.0\.0\.1|localhost/, 'content script must stay local-only: ' + match);
  }
}
const forbiddenCalls = ['.submit()', 'requestSubmit(', 'click()', "dispatchEvent(new MouseEvent('click'"];
for (const call of forbiddenCalls) {
  for (const line of content.split('\n')) {
    if (line.includes(call)) {
      assert.ok(line.trim().startsWith('//') || line.trim().startsWith('*'), 'submit-like call outside a comment: ' + line.trim());
    }
  }
}
assert.ok(content.includes('password'), 'password guard must be present');
assert.ok(content.includes('file'), 'file-input guard must be present');
assert.ok(content.includes('Never auto-submit'), 'the never-submit statement must stay in the content script');
console.log('Extension contract: MV3 manifest, local-only host permissions, no dangerous permissions, no submit/click code path PASS.');
