import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const require = createRequire(import.meta.url);
const B = require('../boards.js');

// Live provider validation of the board identifiers the extension allows.
// These endpoints are public job-board APIs; nothing here is a fixture.
const TARGETS = [
  {provider: 'greenhouse', token: 'enfos', company: 'ENFOS', posting: '4469165009',
   board: 'https://boards-api.greenhouse.io/v1/boards/enfos',
   jobs: 'https://boards-api.greenhouse.io/v1/boards/enfos/jobs?content=true',
   page: 'https://job-boards.greenhouse.io/enfos/jobs/4469165009'},
  {provider: 'greenhouse', token: 'doordashusa', company: 'DoorDash USA', posting: '8171041',
   board: 'https://boards-api.greenhouse.io/v1/boards/doordashusa',
   jobs: 'https://boards-api.greenhouse.io/v1/boards/doordashusa/jobs?content=true',
   page: 'https://job-boards.greenhouse.io/doordashusa/jobs/8171041'},
  {provider: 'ashby', token: 'notion', company: 'Notion', posting: '27090d0f-07d3-419b-adaa-837b5e22f947',
   board: 'https://api.ashbyhq.com/posting-api/job-board/notion',
   jobs: 'https://api.ashbyhq.com/posting-api/job-board/notion',
   page: 'https://jobs.ashbyhq.com/notion/27090d0f-07d3-419b-adaa-837b5e22f947'}
];

async function getJson(url) {
  const response = await fetch(url, {headers: {'User-Agent': 'ApplyPilot-AI/0.2 (hackathon demo)', 'Accept': 'application/json'}});
  if (!response.ok) throw new Error('HTTP ' + response.status);
  return response.json();
}
function postings(payload) {
  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload.jobs)) return payload.jobs;
  if (payload.data && Array.isArray(payload.data.jobs)) return payload.data.jobs;
  return [];
}

let online = true;
for (const target of TARGETS) {
  let board = null, jobs = null;
  try {
    board = await getJson(target.board);
    jobs = postings(await getJson(target.jobs));
  } catch (error) {
    online = false;
    console.log('SKIP ' + target.token + ': provider API unreachable (' + error.message + ')');
    continue;
  }
  assert.ok(jobs.length > 0, target.token + ' board returned no postings');
  const name = board.name || (jobs[0].company && jobs[0].company.name) || '';
  if (name) assert.match(name.toLowerCase(), new RegExp(target.company.split(' ')[0].toLowerCase()),
    target.token + ' board name mismatch: ' + name);
  const listed = jobs.some(job => String(job.id) === target.posting);
  console.log('OK   ' + target.provider + '/' + target.token + ': board "' + name + '" with ' + jobs.length +
    ' postings; supplied posting ' + target.posting + ' ' + (listed ? 'still listed' : 'NO LONGER LISTED') + '.');
  assert.equal(B.context(target.page).kind, 'board', target.token + ' page must be allowlisted');
  assert.equal(B.context(target.page).token, target.token);
}

// The allowlist must stay narrow: other boards on the same hosts are refused.
for (const url of ['https://job-boards.greenhouse.io/airbnb/jobs/1', 'https://jobs.ashbyhq.com/stripe/abc']) {
  assert.equal(B.context(url).kind, 'none', 'must not allow unrelated boards: ' + url);
}
assert.equal(online, true, 'provider APIs were unreachable during this run');
console.log('PASS: provider board identifiers validated against live provider APIs');
