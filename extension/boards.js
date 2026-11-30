(function () {
  'use strict';
  // Allowlist of employer job boards the assistant may be activated on.
  // Only these exact host + board-token pairs are permitted; no wildcard access.
  // Verified live: the Greenhouse application form renders inline on
  // job-boards.greenhouse.io/<token>/jobs/<id>; boards.greenhouse.io/<token>/embed/job_app
  // returned 404, so it is deliberately not allowlisted.
  const BOARDS = [
    {provider: 'greenhouse', host: 'job-boards.greenhouse.io', token: 'enfos', company: 'ENFOS'},
    {provider: 'greenhouse', host: 'job-boards.greenhouse.io', token: 'doordashusa', company: 'DoorDash USA'},
    {provider: 'ashby', host: 'jobs.ashbyhq.com', token: 'notion', company: 'Notion'}
  ];
  const LOCAL_ORIGINS = ['http://127.0.0.1:8080', 'http://localhost:8080'];

  function context(href) {
    let url;
    try { url = new URL(String(href || '')); } catch (e) { return {kind: 'none', reason: 'unreadable-url'}; }
    const origin = url.origin.toLowerCase();
    if (LOCAL_ORIGINS.includes(origin)) {
      return {kind: 'local', origin, label: 'Local demo application', sourceId: null};
    }
    if (url.protocol !== 'https:') return {kind: 'none', reason: 'not-https'};
    const segments = url.pathname.split('/').filter(Boolean);
    const segment = (segments[0] || '').toLowerCase();
    const board = BOARDS.find(b => b.host === url.host.toLowerCase() && b.token.toLowerCase() === segment);
    if (!board) return {kind: 'none', reason: 'board-not-allowlisted'};
    // Greenhouse paths read /<board>/jobs/<id>; Ashby paths read /<board>/<uuid>.
    const jobId = board.provider === 'greenhouse' && (segments[1] || '').toLowerCase() === 'jobs'
      ? (segments[2] || '')
      : (segments[1] || '');
    return {
      kind: 'board',
      origin,
      board,
      provider: board.provider,
      company: board.company,
      token: board.token,
      label: board.company + ' (' + board.provider + ' board: ' + board.token + ')',
      // Discovery source_id format used by the backend for live postings.
      sourceId: jobId ? board.provider + '-' + board.token + '-' + jobId : null
    };
  }

  function isAllowed(href) { return context(href).kind !== 'none'; }

  const api = {BOARDS, LOCAL_ORIGINS, context, isAllowed};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  globalThis.ApplyPilotBoards = api;
})();
