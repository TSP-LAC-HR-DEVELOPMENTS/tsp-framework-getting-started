"use strict";

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

let statusTimer;
function announce(message) {
  clearTimeout(statusTimer);
  const status = document.querySelector("#status");
  status.textContent = message;
  statusTimer = setTimeout(() => { status.textContent = ""; }, 4500);
}

async function copyText(text, button) {
  let copied = false;
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      copied = true;
    } catch { /* Try the legacy clipboard path next. */ }
  }
  if (!copied) {
    const previousFocus = document.activeElement;
    const field = element("textarea");
    field.value = text;
    field.setAttribute("aria-label", "Temporary clipboard text");
    field.style.position = "fixed";
    field.style.left = "-9999px";
    document.body.append(field);
    field.select();
    try { copied = document.execCommand("copy"); } catch { copied = false; }
    field.remove();
    previousFocus?.focus({ preventScroll: true });
  }
  if (copied) {
    announce("Copied to clipboard.");
    const original = button.textContent;
    button.textContent = "Copied";
    button.disabled = true;
    setTimeout(() => {
      button.textContent = original;
      button.disabled = false;
    }, 1400);
  } else {
    const dialog = document.querySelector("#copy-dialog");
    const field = document.querySelector("#manual-copy");
    field.value = text;
    dialog.showModal();
    field.focus();
    field.select();
  }
}

function readStore(key) {
  try {
    const stored = localStorage.getItem(key);
    const value = stored ? JSON.parse(stored) : null;
    return value && typeof value === "object" && !Array.isArray(value) ? value : {};
  } catch { return null; }
}

function writeStore(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); return true; }
  catch { return false; }
}

// Platform switch: detected by default; the choice is a per-browser convenience.
const OS_KEY = "tsp-getting-started-os-v1";
function setPlatform(os, remember) {
  document.documentElement.dataset.os = os;
  document.querySelectorAll("[data-os-choice]").forEach(button => button.setAttribute("aria-pressed", String(button.dataset.osChoice === os)));
  if (remember) writeStore(OS_KEY, { os });
}
function initPlatform() {
  const saved = readStore(OS_KEY)?.os;
  const detected = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent) ? "mac" : "win";
  setPlatform(saved === "mac" || saved === "win" ? saved : detected, false);
  document.addEventListener("click", event => {
    const button = event.target.closest("[data-os-choice]");
    if (button) setPlatform(button.dataset.osChoice, true);
  });
}

// Personal confirmations are separate from imported machine observations.
// A new key prevents old installation ticks from becoming sign-in confirmations.
const SETUP_KEY = "tsp-getting-started-setup-v2";
const setupSections = {
  ready: ["codex", "permissions"]
};
let setupState = {};
let reportPassed = false;
function setupBoxes() { return [...document.querySelectorAll("input[data-setup]")]; }
function renderSetup() {
  setupBoxes().forEach(box => { box.checked = setupState[box.dataset.setup] === true; });
  const missing = setupSections.ready.filter(key => !setupState[key]).length;
  const status = document.querySelector("#ready-status");
  status.classList.toggle("is-complete", missing === 0 && reportPassed);
  status.textContent = missing === 0
    ? "Personal confirmations complete. Review automated results separately; SAP access is a separate check."
    : `${missing} of ${setupSections.ready.length} personal confirmations still open. These ticks do not verify your computer.`;
  updateNavigation();
}

const CORE_CHECKS = ["python", "git", "gh", "vscode", "python_extension", "codex_extension", "git_identity", "github_auth", "github_org", "template_clone"];
function loadReadinessReport(report, now = Date.now()) {
  reportPassed = false;
  const output = document.querySelector("#report-results");
  const status = document.querySelector("#report-status");
  output.replaceChildren();
  status.classList.remove("is-complete");
  try {
    if (!report || report.schema_version !== 1 || report.tool !== "tsp-onboarding" ||
        !Array.isArray(report.checks) || report.checks.length > 40 || !report.checks.length) {
      throw new Error("Select a JSON report produced by the TSP setup kit.");
    }
    const timestamp = Date.parse(report.generated_at);
    if (!Number.isFinite(timestamp) || timestamp > now + 300000) throw new Error("The report date is invalid. Run Check my setup again.");
    const seen = new Set();
    for (const item of report.checks) {
      if (!item || typeof item.id !== "string" || seen.has(item.id) ||
          typeof item.label !== "string" || item.label.length > 160 ||
          !["PASS", "ACTION_NEEDED"].includes(item.status) || typeof item.required !== "boolean" ||
          typeof item.fix !== "string" || item.fix.length > 1000 ||
          typeof item.detail !== "string" || item.detail.length > 1000) {
        throw new Error("This report has an unsupported format. Run Check my setup again.");
      }
      seen.add(item.id);
    }
    const required = [...CORE_CHECKS];
    if (report.repository !== null && report.repository !== undefined) {
      if (typeof report.repository !== "string" || !/^TSP-LAC-HR-DEVELOPMENTS\/[A-Za-z0-9_.-]{1,100}$/.test(report.repository)) {
        throw new Error("The report's repository is invalid.");
      }
      required.push("repo_write", "repo_private", "repo_clone");
    }
    if (required.some(id => !report.checks.some(item => item.id === id && item.required))) {
      throw new Error("This report is missing required checks. Run Check my setup again.");
    }
    const stale = now - timestamp > 7 * 24 * 60 * 60 * 1000;
    const failures = report.checks.filter(item => item.required && item.status !== "PASS");
    // Recompute from individual checks; do not trust a summary flag in a local file.
    reportPassed = !stale && failures.length === 0;
    status.classList.toggle("is-complete", reportPassed);
    const result = stale ? "Report is over seven days old. Run Check my setup again."
      : failures.length ? `${failures.length} required check(s) need action.` : "Automated checks reported PASS. Confirm Codex below; SAP access remains separate.";
    status.textContent = `${result} Generated ${new Date(timestamp).toLocaleString()}.`;
    if (report.repository) status.append(element("span", ` Project: ${report.repository}.`));
    for (const item of report.checks) {
      const row = element("li", undefined, item.status === "PASS" ? "report-pass" : "report-action");
      row.append(element("strong", `${item.status === "PASS" ? "✓" : "!"} ${item.label}`));
      if (item.detail) row.append(element("p", item.detail));
      if (item.fix) row.append(element("p", `Next: ${item.fix}`));
      output.append(row);
    }
  } catch (error) {
    reportPassed = false;
    output.replaceChildren();
    status.textContent = error.message;
  }
  renderSetup();
}

function initReadinessReport() {
  document.querySelector("#readiness-file").addEventListener("change", async event => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      if (file.size > 128 * 1024) throw new Error("Report is too large.");
      loadReadinessReport(JSON.parse(await file.text()));
    } catch {
      reportPassed = false;
      document.querySelector("#report-results").replaceChildren();
      const status = document.querySelector("#report-status");
      status.classList.remove("is-complete");
      status.textContent = "Could not read this report. Select the readiness.json produced by the setup kit (maximum 128 KB).";
      renderSetup();
    }
  });
}
function initSetup() {
  setupState = readStore(SETUP_KEY) || {};
  setupBoxes().forEach(box => box.addEventListener("change", () => {
    setupState[box.dataset.setup] = box.checked;
    writeStore(SETUP_KEY, setupState);
    renderSetup();
  }));
  document.querySelector("#reset-setup").addEventListener("click", () => {
    setupState = {};
    writeStore(SETUP_KEY, setupState);
    renderSetup();
    announce("Ticks cleared.");
  });
}

// Repository name, derived as the Framework's Solution Identity Contract describes:
// <CLIENT>_<SOLUTION-ID>_<SHORT-DESCRIPTION>, case preserved, at most 100 characters.
const IDENTIFIER = /^[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9_-])?$/;
function shortDescription(name) {
  return name.normalize("NFKD").replace(/[^\x00-\x7F]/g, "").replace(/[^A-Za-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
}
function initRepositoryName() {
  const inputs = ["#client-input", "#solution-input", "#name-input"].map(selector => document.querySelector(selector));
  const [clientInput, solutionInput, nameInput] = inputs;
  const output = document.querySelector("#repo-name");
  const status = document.querySelector("#repo-name-status");
  const placeholder = output.textContent;
  const example = status.innerHTML;
  function show(message, state) {
    status.textContent = message;
    status.classList.remove("is-error", "is-ok");
    if (state) status.classList.add(state);
  }
  function update() {
    inputs.forEach(input => input.removeAttribute("aria-invalid"));
    const client = clientInput.value.trim();
    const solution = solutionInput.value.trim();
    const description = shortDescription(nameInput.value);
    output.textContent = placeholder;
    if (!client && !solution && !nameInput.value.trim()) {
      status.innerHTML = example;
      status.classList.remove("is-error", "is-ok");
      return;
    }
    for (const [input, value, label] of [[clientInput, client, "Client"], [solutionInput, solution, "Solution ID"]]) {
      if (value && !IDENTIFIER.test(value)) {
        input.setAttribute("aria-invalid", "true");
        show(`${label}: use only letters, numbers, dots, _ or -. Start with a letter or number. No spaces.`, "is-error");
        return;
      }
    }
    if (!client || !solution || !description) {
      show("Fill in all three fields.", null);
      return;
    }
    const name = `${client}_${solution}_${description}`;
    if (name.length > 100) {
      nameInput.setAttribute("aria-invalid", "true");
      show(`This name has ${name.length} characters. The maximum is 100. Use a shorter solution name.`, "is-error");
      return;
    }
    output.textContent = name;
    show("Use this exact name on GitHub. Give Codex the same Client, Solution ID and solution name.", "is-ok");
  }
  inputs.forEach(input => input.addEventListener("input", update));
  update();
}

// Progress: current step from scroll position; ✓ for ticked setup steps and passed orientation steps.
const visited = new Set();
let navLinks = [];
let navSections = [];
let activeGuidePanel = "get-ready";

function activateGuidePanel(panelId) {
  const panels = [...document.querySelectorAll("[data-guide-panel]")];
  if (!panels.some(panel => panel.id === panelId)) return;
  const focusedPanel = document.activeElement?.closest("[data-guide-panel]");
  activeGuidePanel = panelId;
  panels.forEach(panel => { panel.hidden = panel.id !== panelId; });
  document.querySelectorAll("[data-guide-tab]").forEach(tab => {
    const selected = tab.dataset.guideTab === panelId;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
  });
  document.querySelectorAll("[data-nav-panel]").forEach(group => {
    group.hidden = group.dataset.navPanel !== panelId;
  });
  document.querySelector("#mobile-progress").open = false;
  if (focusedPanel && focusedPanel.id !== panelId) {
    document.getElementById(panelId).focus({ preventScroll: true });
  }
  const selected = document.querySelector(`[data-guide-tab="${panelId}"] strong`);
  document.title = `${selected.textContent} · TSP SAP Framework`;
  updateNavigation();
}

function followGuideHash() {
  let id;
  try { id = decodeURIComponent(window.location.hash.slice(1)); }
  catch { return; }
  if (!id) {
    activateGuidePanel("get-ready");
    return;
  }
  const target = document.getElementById(id);
  const panel = target?.closest("[data-guide-panel]");
  if (!panel) return;
  activateGuidePanel(panel.id);
  // Preserve links into manual instructions nested inside a closed disclosure.
  let disclosure = target.closest("details");
  while (disclosure) {
    disclosure.open = true;
    disclosure = disclosure.parentElement?.closest("details");
  }
  requestAnimationFrame(() => {
    if (panel.hidden) return;
    if (target === panel) window.scrollTo({ top: 0, behavior: "instant" });
    else target.scrollIntoView({ block: "start", behavior: "instant" });
  });
}

function initGuideTabs() {
  const tabs = [...document.querySelectorAll("[data-guide-tab]")];
  document.documentElement.classList.add("has-guide-tabs");
  document.querySelector(".guide-tabs").hidden = false;
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => {
      activateGuidePanel(tab.dataset.guideTab);
      if (window.location.hash === `#${tab.dataset.guideTab}`) window.scrollTo({ top: 0, behavior: "instant" });
      else window.location.hash = tab.dataset.guideTab;
    });
    tab.addEventListener("keydown", event => {
      let next;
      if (event.key === "ArrowRight") next = (index + 1) % tabs.length;
      else if (event.key === "ArrowLeft") next = (index + tabs.length - 1) % tabs.length;
      else if (event.key === "Home") next = 0;
      else if (event.key === "End") next = tabs.length - 1;
      else return;
      event.preventDefault();
      tabs[next].focus();
      tabs[next].click();
    });
  });
  window.addEventListener("hashchange", followGuideHash);
  activateGuidePanel("get-ready");
  followGuideHash();
}
function stepDone(step) {
  if (setupSections[step]) return reportPassed && setupSections[step].every(key => setupState[key]);
  if (step === "welcome" || step === "workflow") return visited.has(step);
  return false;
}
let navUpdatePending = false;
function updateNavigation() {
  if (!navSections.length) return;
  const visibleSections = navSections.filter(section => section.closest("[data-guide-panel]").id === activeGuidePanel);
  if (!visibleSections.length) return;
  let current = visibleSections[0];
  visibleSections.forEach(section => {
    if (section.getBoundingClientRect().top <= window.innerHeight * 0.3) current = section;
  });
  const index = visibleSections.indexOf(current);
  visibleSections.slice(0, index).forEach(section => visited.add(section.id));
  navLinks.forEach(link => {
    const step = link.dataset.step;
    if (step === current.id) link.setAttribute("aria-current", "step");
    else link.removeAttribute("aria-current");
    if (stepDone(step)) link.dataset.state = "done";
    else delete link.dataset.state;
  });
  const active = document.querySelector(`#guide-nav a[data-step="${current.id}"]`);
  const part = active?.closest("[data-nav-panel]")?.querySelector(".nav-label");
  document.querySelector("#mobile-part").textContent = part ? part.firstChild.textContent.trim().toLowerCase() : "";
  document.querySelector("#mobile-step").textContent = active ? active.textContent.trim().replace(/\s+/g, " ") : "";
  navUpdatePending = false;
}
function scheduleNavigationUpdate() {
  if (navUpdatePending) return;
  navUpdatePending = true;
  requestAnimationFrame(updateNavigation);
}
function initNavigation() {
  const mobileNav = document.querySelector("#guide-nav").cloneNode(true);
  mobileNav.id = "guide-nav-mobile";
  mobileNav.setAttribute("aria-label", "Guide progress (compact)");
  const slot = document.querySelector("#mobile-nav-slot");
  slot.append(mobileNav, document.querySelector(".sidebar .os-switch").cloneNode(true));
  slot.addEventListener("click", event => {
    if (event.target.closest("a")) document.querySelector("#mobile-progress").open = false;
  });
  navLinks = [...document.querySelectorAll("#guide-nav a, #guide-nav-mobile a")];
  navSections = [...document.querySelectorAll("#guide-nav a")].map(link => document.querySelector(link.hash));
  window.addEventListener("scroll", scheduleNavigationUpdate, { passive: true });
  window.addEventListener("resize", scheduleNavigationUpdate);
}

initNavigation();
initGuideTabs();
initPlatform();
initSetup();
initReadinessReport();
renderSetup();
initRepositoryName();

document.addEventListener("click", event => {
  const button = event.target.closest("[data-copy]");
  if (button) copyText(document.getElementById(button.dataset.copy).textContent, button);
});
document.querySelector("#close-copy-dialog").addEventListener("click", () => document.querySelector("#copy-dialog").close());
