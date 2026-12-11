const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');
const root = path.resolve(__dirname, '..');
function page() {
  const dom = new JSDOM(fs.readFileSync(path.join(root, 'index.html'), 'utf8'), {
    url: 'https://example.test/guide/', runScripts: 'outside-only', pretendToBeVisual: true,
  });
  vm.runInContext(fs.readFileSync(path.join(root, 'app.js'), 'utf8'), dom.getInternalVMContext());
  return dom;
}
function report() {
  const ids = ['python', 'git', 'gh', 'vscode', 'python_extension', 'codex_extension', 'git_identity', 'github_auth', 'github_org', 'template_clone'];
  return { schema_version: 1, tool: 'tsp-onboarding', generated_at: new Date().toISOString(), repository: null,
    automated_checks_passed: true, checks: ids.map(id => ({ id, label: id, status: 'PASS', required: true, detail: '', fix: '' })) };
}
test('personal confirmations cannot declare the computer ready', () => {
  const dom = page();
  for (const input of dom.window.document.querySelectorAll('[data-setup]')) {
    input.checked = true;
    input.dispatchEvent(new dom.window.Event('change'));
  }
  assert.match(dom.window.document.querySelector('#ready-status').textContent, /Review automated results separately/);
  assert.equal(dom.window.document.querySelector('#ready-status').classList.contains('is-complete'), false);
  assert.match(dom.window.document.querySelector('#report-status').textContent, /has not checked/);
  dom.window.close();
});
test('report renderer recomputes failures and does not trust summary flag', () => {
  const dom = page();
  const data = report();
  data.checks[0].status = 'ACTION_NEEDED';
  data.checks[0].fix = 'Install Python';
  dom.window.loadReadinessReport(data);
  assert.match(dom.window.document.querySelector('#report-status').textContent, /1 required check/);
  assert.match(dom.window.document.querySelector('#report-results').textContent, /Install Python/);
  assert.equal(dom.window.document.querySelector('#report-status').classList.contains('is-complete'), false);
  dom.window.close();
});
test('missing, duplicate, stale and future checks cannot be reported as ready', () => {
  const dom = page();
  for (const change of [
    data => data.checks.pop(),
    data => data.checks.push(data.checks[0]),
    data => { data.generated_at = '2020-01-01T00:00:00Z'; },
    data => { data.generated_at = '2099-01-01T00:00:00Z'; },
    data => { data.repository = 'TSP-LAC-HR-DEVELOPMENTS/demo'; },
    data => { data.checks[0].required = false; },
  ]) {
    const data = report(); change(data);
    dom.window.loadReadinessReport(data);
    assert.equal(dom.window.document.querySelector('#report-status').classList.contains('is-complete'), false);
  }
  dom.window.close();
});
test('report text is never interpreted as HTML or JavaScript', () => {
  const dom = page();
  const data = report();
  data.checks[0].label = '<img src=x onerror="window.injected=true">';
  dom.window.loadReadinessReport(data);
  assert.equal(dom.window.document.querySelector('#report-results img'), null);
  assert.equal(dom.window.injected, undefined);
  assert.match(dom.window.document.querySelector('#report-results').textContent, /<img/);
  dom.window.close();
});
test('successful report leaves Codex and SAP as separate human checks', () => {
  const dom = page();
  dom.window.loadReadinessReport(report());
  assert.match(dom.window.document.querySelector('#report-status').textContent, /Confirm Codex below; SAP access remains separate/);
  assert.equal(dom.window.document.querySelector('[data-setup="codex"]').checked, false);
  dom.window.close();
});
test('links, copy controls and identifiers remain valid after guide changes', () => {
  const dom = page();
  const document = dom.window.document;
  const ids = [...document.querySelectorAll('[id]')].map(el => el.id);
  assert.equal(new Set(ids).size, ids.length);
  for (const link of document.querySelectorAll('a[href^="#"]')) {
    assert.ok(document.querySelector(link.getAttribute('href')), link.getAttribute('href'));
  }
  for (const button of document.querySelectorAll('[data-copy]')) assert.ok(document.getElementById(button.dataset.copy));
  assert.ok(document.querySelector('a[href="downloads/tsp-framework-setup.zip"]'));
  assert.equal(document.querySelector('.manual-setup').open, false);
  assert.match(document.querySelector('meta[http-equiv="Content-Security-Policy"]').content, /connect-src 'none'/);
  dom.window.close();
});
test('repository name builder keeps the shared identity rules', () => {
  const dom = page();
  for (const [selector, value] of [['#client-input', 'RWE'], ['#solution-input', 'INT_TSP_018'], ['#name-input', 'Employee réplication']]) {
    const input = dom.window.document.querySelector(selector);
    input.value = value; input.dispatchEvent(new dom.window.Event('input'));
  }
  assert.equal(dom.window.document.querySelector('#repo-name').textContent, 'RWE_INT_TSP_018_Employee-replication');
  dom.window.close();
});
