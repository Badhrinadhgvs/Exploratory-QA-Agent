const state = {
  targets: [
    { id: 'storefront', name: 'Storefront staging', url: 'https://staging.ember.shop', domain: 'staging.ember.shop', routes: 38, actions: 25 },
    { id: 'admin', name: 'Admin console', url: 'https://admin-staging.ember.shop', domain: 'admin-staging.ember.shop', routes: 16, actions: 20 },
    { id: 'help', name: 'Help center', url: 'https://help.ember.shop', domain: 'help.ember.shop', routes: 93, actions: 40 },
  ],
  runs: [
    { id: 'run_8f29a', title: 'Storefront exploration', target: 'Storefront staging', status: 'running', progress: 68, actions: '17 / 25 actions', findings: 2, started: '12 min ago' },
    { id: 'run_6c12b', title: 'Admin regression sweep', target: 'Admin console', status: 'running', progress: 35, actions: '7 / 20 actions', findings: 1, started: '7 min ago' },
    { id: 'run_91de4', title: 'Help center navigation', target: 'Help center', status: 'completed', progress: 100, actions: '40 / 40 actions', findings: 0, started: 'Yesterday' },
  ],
  findings: [
    { id: 'find_84c1', title: 'Checkout total does not update after quantity change', target: 'Storefront staging', severity: 'high', confidence: 'high', status: 'Needs review', predicate: 'workflow invariant', summary: 'The cart total stayed unchanged after increasing item quantity; repeated in a fresh browser context.', evidence: '2 screenshots · 1 replay · Console clean' },
    { id: 'find_0a31', title: 'Orders API returns 500 when filter is cleared', target: 'Admin console', severity: 'high', confidence: 'high', status: 'Needs review', predicate: 'same-origin 5xx', summary: 'A GET request to /api/orders returned HTTP 500 after the status filter was cleared.', evidence: '1 screenshot · Network trace · 1 replay' },
    { id: 'find_5b77', title: 'Newsletter form submits twice on Enter', target: 'Storefront staging', severity: 'medium', confidence: 'medium', status: 'Needs review', predicate: 'workflow invariant', summary: 'One Enter key press produced two submission events in the captured trace.', evidence: 'DOM snapshot · 1 replay attempt' },
    { id: 'find_a9c2', title: 'Broken link in delivery policy footer', target: 'Help center', severity: 'low', confidence: 'high', status: 'Validated', predicate: 'broken navigation', summary: 'Footer delivery-policy link routes to a stable 404 response.', evidence: '1 screenshot · Navigation trace' },
  ],
};

const $ = (selector, scope = document) => scope.querySelector(selector);
const $$ = (selector, scope = document) => [...scope.querySelectorAll(selector)];
const prettyStatus = (status) => status[0].toUpperCase() + status.slice(1);

function renderDashboard() {
  $('#live-runs').innerHTML = state.runs.filter(r => r.status === 'running').map(r => `
    <article class="live-run"><div class="target-icon">⌘</div><div><h3>${r.title}</h3><p>${r.target} · ${r.actions}</p><div class="progress"><i style="width:${r.progress}%"></i></div></div><div class="run-stat"><b>${r.progress}%</b><small>explored</small></div></article>`).join('') || '<p class="muted">No explorations are currently running.</p>';
  $('#attention-list').innerHTML = state.findings.filter(f => f.status === 'Needs review').slice(0, 3).map(f => `
    <article class="attention-item"><i class="severity-dot severity-${f.severity}"></i><div><h3>${f.title}</h3><p>${f.target} · ${f.confidence} confidence</p><button data-review="${f.id}">Review finding →</button></div></article>`).join('');
  const days = [['Mon',42],['Tue',31],['Wed',55],['Thu',38],['Fri',47],['Sat',22],['Sun',34]];
  $('#chart').innerHTML = days.map(([day, value]) => `<div class="bar-group"><i style="height:${value * 1.55}px"></i><span>${day}</span></div>`).join('');
}
function renderRuns(filter = '') {
  const lower = filter.toLowerCase();
  const runs = state.runs.filter(r => `${r.title} ${r.target} ${r.id}`.toLowerCase().includes(lower));
  $('#runs-table').innerHTML = runs.map(r => `<tr><td><span class="run-name">${r.title}</span><span class="subtext">${r.id}</span></td><td><span class="badge ${r.status}">${prettyStatus(r.status)}</span></td><td>${r.target}</td><td><div style="min-width:105px"><span class="subtext">${r.actions}</span><div class="progress"><i style="width:${r.progress}%"></i></div></div></td><td>${r.findings ? `<b>${r.findings}</b>` : '—'}</td><td class="subtext">${r.started}</td><td><button class="row-action" title="More actions">•••</button></td></tr>`).join('') || '<tr><td colspan="7" class="muted">No runs match your search.</td></tr>';
}
function renderFindings(filter = '') {
  const lower = filter.toLowerCase();
  const findings = state.findings.filter(f => `${f.title} ${f.target} ${f.status}`.toLowerCase().includes(lower));
  $('#findings-list').innerHTML = findings.map(f => `<article class="finding-row"><i class="severity-dot severity-${f.severity}"></i><div><h3>${f.title}</h3><p>${f.summary}</p><div class="finding-meta"><span>${f.target}</span><span>•</span><span>${f.predicate}</span><span class="confidence ${f.confidence}">${f.confidence} confidence</span></div></div><button class="review-button" data-review="${f.id}">${f.status === 'Needs review' ? 'Review' : 'View evidence'} →</button></article>`).join('') || '<div class="empty-state"><h2>No findings found</h2><p>Try a different search term.</p></div>';
  $('#finding-count').textContent = state.findings.filter(f => f.status === 'Needs review').length;
}
function renderTargets() {
  $('#targets-grid').innerHTML = state.targets.map(t => `<article class="target-card"><div class="target-card-top"><div class="target-icon">⌘</div><span class="status-active">● Active</span></div><h2>${t.name}</h2><a href="${t.url}" target="_blank" rel="noreferrer">${t.url}</a><hr><div class="policy-line"><span>Allowed domain</span><b>${t.domain}</b></div><div class="policy-line"><span>Routes explored</span><b>${t.routes}</b></div><div class="policy-line"><span>Default action budget</span><b>${t.actions} actions</b></div></article>`).join('');
  $('#run-target').innerHTML = state.targets.map(t => `<option value="${t.id}">${t.name} — ${t.url}</option>`).join('');
  updatePolicySummary();
}
function updatePolicySummary() { const target = state.targets.find(t => t.id === $('#run-target').value) || state.targets[0]; $('#policy-summary').textContent = `Allowed: ${target.domain}. Default policy permits only safe, bounded browser actions.`; }
function showToast(message) { const toast = $('#toast'); toast.textContent = message; toast.classList.add('show'); window.clearTimeout(showToast.timer); showToast.timer = setTimeout(() => toast.classList.remove('show'), 3200); }
function navigate(view) {
  $$('.view').forEach(el => el.classList.toggle('active', el.id === `${view}-view`));
  $$('.nav-link[data-view]').forEach(el => el.classList.toggle('active', el.dataset.view === view));
  const titles = { dashboard: ['Overview',''], runs: ['Test runs',''], findings: ['Findings',''], targets: ['Targets',''], settings: ['Settings',''] };
  $('#crumb-primary').textContent = titles[view][0]; $('#crumb-secondary').textContent = titles[view][1];
  $('#sidebar').classList.remove('open'); window.scrollTo({ top: 0, behavior: 'smooth' });
}
function openReview(id) {
  const finding = state.findings.find(f => f.id === id); if (!finding) return;
  $('#review-title').textContent = finding.title;
  $('#review-detail').innerHTML = `<div class="detail-box"><h3>Observed behavior</h3><p>${finding.summary}</p><p><b>Evidence:</b> ${finding.evidence}</p><p><b>Detection rule:</b> ${finding.predicate}</p></div>`;
  $('#review-form').dataset.findingId = id; $('#review-decision').value = finding.status === 'Validated' ? 'accepted' : 'accepted'; $('#review-dialog').showModal();
}
function newRun() { renderTargets(); $('#run-dialog').showModal(); }

document.addEventListener('click', (event) => {
  const close = event.target.closest('[data-close]'); if (close) close.closest('dialog').close();
  const link = event.target.closest('[data-view]'); if (link) { event.preventDefault(); navigate(link.dataset.view); }
  const review = event.target.closest('[data-review]'); if (review) openReview(review.dataset.review);
  const action = event.target.closest('[data-action]'); if (action?.dataset.action === 'new-run') newRun(); if (action?.dataset.action === 'new-target') $('#target-dialog').showModal();
});
$('#menu-toggle').addEventListener('click', () => $('#sidebar').classList.toggle('open'));
$('#run-search').addEventListener('input', e => renderRuns(e.target.value));
$('#finding-search').addEventListener('input', e => renderFindings(e.target.value));
$('#run-target').addEventListener('change', updatePolicySummary);
$('#run-form').addEventListener('submit', (event) => { event.preventDefault(); const target = state.targets.find(t => t.id === $('#run-target').value); const run = { id: `run_${Math.random().toString(36).slice(2, 7)}`, title: `${target.name} exploration`, target: target.name, status: 'queued', progress: 0, actions: '0 / 25 actions', findings: 0, started: 'Just now' }; state.runs.unshift(run); $('#run-dialog').close(); renderDashboard(); renderRuns(); $('#run-count').textContent = state.runs.length; showToast('Exploration queued. It will begin when a worker claims the job.'); navigate('runs'); });
$('#target-form').addEventListener('submit', (event) => { event.preventDefault(); const name = $('#target-name').value.trim(); const url = $('#target-url').value.trim().replace(/\/$/, ''); const domain = $('#target-domain').value.trim(); if (!name || !url || !domain) return; state.targets.push({ id: `target_${Date.now()}`, name, url, domain, routes: 0, actions: 25 }); $('#target-form').reset(); $('#target-dialog').close(); renderTargets(); showToast(`${name} was added as an authorized target.`); navigate('targets'); });
$('#review-form').addEventListener('submit', (event) => { event.preventDefault(); const finding = state.findings.find(f => f.id === $('#review-form').dataset.findingId); const decision = $('#review-decision').value; const labels = { accepted: 'Validated', rejected: 'Rejected', duplicate: 'Duplicate', inconclusive: 'Inconclusive' }; finding.status = labels[decision]; $('#review-dialog').close(); renderFindings(); renderDashboard(); showToast(`Finding marked ${labels[decision].toLowerCase()}.`); });
$('#export-button').addEventListener('click', () => showToast('Select findings for export after API integration is enabled.'));
renderDashboard(); renderRuns(); renderFindings(); renderTargets();
