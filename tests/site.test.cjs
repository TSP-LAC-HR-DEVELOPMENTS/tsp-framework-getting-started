const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');
const root = path.resolve(__dirname, '..');
function page(hash = '') {
  const dom = new JSDOM(fs.readFileSync(path.join(root, 'index.html'), 'utf8'), {
    url: 'https://example.test/guide/' + hash, runScripts: 'outside-only', pretendToBeVisual: true,
  });
  dom.window.scrollTo = () => {};
  dom.window.HTMLElement.prototype.scrollIntoView = function () {};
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

function assertPanel(dom, expected) {
  const document = dom.window.document;
  assert.deepEqual([...document.querySelectorAll('[data-guide-panel]')].filter(panel => !panel.hidden).map(panel => panel.id), [expected]);
  const selected = [...document.querySelectorAll('[data-guide-tab]')].filter(tab => tab.getAttribute('aria-selected') === 'true');
  assert.equal(selected.length, 1);
  assert.equal(selected[0].getAttribute('aria-controls'), expected);
  assert.equal(selected[0].tabIndex, 0);
  for (const tab of document.querySelectorAll('[data-guide-tab]')) {
    assert.equal(document.getElementById(tab.getAttribute('aria-controls')).getAttribute('aria-labelledby'), tab.id);
    if (tab !== selected[0]) assert.equal(tab.tabIndex, -1);
  }
  for (const group of document.querySelectorAll('[data-nav-panel]')) {
    assert.equal(group.hidden, group.dataset.navPanel !== expected);
  }
  for (const current of document.querySelectorAll('[aria-current="step"]')) {
    assert.equal(current.closest('[data-nav-panel]').dataset.navPanel, expected);
  }
}

function navigate(dom, hash) {
  return new Promise(resolve => {
    dom.window.addEventListener('hashchange', resolve, { once: true });
    dom.window.location.hash = hash;
  });
}

test('guide opens on Get ready and exposes three accessible tabs', () => {
  const dom = page();
  assertPanel(dom, 'get-ready');
  assert.deepEqual([...dom.window.document.querySelectorAll('[role="tab"] strong')].map(tab => tab.textContent), ['Get ready', 'New project', 'Help']);
  assert.equal(dom.window.document.querySelector('.guide-tabs').hidden, false);
  dom.window.document.querySelector('#tab-new-project').click();
  assertPanel(dom, 'new-project');
  assert.equal(dom.window.location.hash, '#new-project');
  assert.match(dom.window.document.title, /^New project/);
  dom.window.document.querySelector('#tab-support').click();
  assertPanel(dom, 'support');
  dom.window.close();
});

test('existing deep links open the correct tab and nested manual instructions', () => {
  for (const [hash, expected] of [['#workflow', 'get-ready'], ['#identity', 'new-project'], ['#status-page', 'new-project'], ['#abap', 'support'], ['#help', 'support'], ['#support', 'support'], ['#project-packages', 'new-project'], ['#tool-codex', 'get-ready']]) {
    const dom = page(hash);
    assertPanel(dom, expected);
    let disclosure = dom.window.document.getElementById(hash.slice(1)).closest('details');
    while (disclosure) {
      assert.equal(disclosure.open, true);
      disclosure = disclosure.parentElement?.closest('details');
    }
    dom.window.close();
  }
});

test('cross-tab anchors and browser Back/Forward follow the URL', async () => {
  const dom = page('#workflow');
  dom.window.document.querySelector('.act-exercise').focus();
  await navigate(dom, '#identity');
  assertPanel(dom, 'new-project');
  assert.equal(dom.window.document.activeElement.id, 'new-project');
  await navigate(dom, '#help');
  assertPanel(dom, 'support');
  let changed = new Promise(resolve => dom.window.addEventListener('hashchange', resolve, { once: true }));
  dom.window.history.back(); await changed;
  assertPanel(dom, 'new-project');
  assert.equal(dom.window.location.hash, '#identity');
  changed = new Promise(resolve => dom.window.addEventListener('hashchange', resolve, { once: true }));
  dom.window.history.forward(); await changed;
  assertPanel(dom, 'support');
  dom.window.close();
});

test('tab keyboard navigation supports arrows, Home and End with focus', () => {
  const dom = page();
  const document = dom.window.document;
  const press = (id, key, expected) => {
    document.getElementById(id).dispatchEvent(new dom.window.KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
    assertPanel(dom, expected);
    assert.equal(document.activeElement.dataset.guideTab, expected);
  };
  press('tab-get-ready', 'ArrowRight', 'new-project');
  press('tab-new-project', 'End', 'support');
  press('tab-support', 'ArrowRight', 'get-ready');
  press('tab-get-ready', 'ArrowLeft', 'support');
  press('tab-support', 'Home', 'get-ready');
  dom.window.close();
});

test('changing tabs preserves readiness, project inputs and OS choice', () => {
  const dom = page();
  const document = dom.window.document;
  dom.window.loadReadinessReport(report());
  const confirmation = document.querySelector('[data-setup="codex"]');
  confirmation.checked = true;
  confirmation.dispatchEvent(new dom.window.Event('change'));
  document.querySelector('[data-os-choice="mac"]').click();
  document.querySelector('#tab-new-project').click();
  document.querySelector('#client-input').value = 'DEMO';
  document.querySelector('#tab-support').click();
  document.querySelector('#tab-new-project').click();
  assert.equal(document.querySelector('#client-input').value, 'DEMO');
  document.querySelector('#tab-get-ready').click();
  assert.equal(confirmation.checked, true);
  assert.equal(document.documentElement.dataset.os, 'mac');
  assert.match(document.querySelector('#report-status').textContent, /reported PASS/);
  dom.window.close();
});

test('invalid hashes are harmless and the guide remains readable without JavaScript', () => {
  const dom = page('#%invalid');
  assertPanel(dom, 'get-ready');
  dom.window.close();
  const fallback = new JSDOM(fs.readFileSync(path.join(root, 'index.html'), 'utf8'));
  assert.equal([...fallback.window.document.querySelectorAll('[data-guide-panel]')].filter(panel => !panel.hidden).length, 3);
  assert.equal(fallback.window.document.querySelector('.guide-tabs').hidden, true);
  fallback.window.close();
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
  assert.ok(document.querySelector('a[href="downloads/tsp-framework-setup.zip?v=0.1.1"]'));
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
