const panelButtons=[...document.querySelectorAll('[data-panel]')];
const panelTitle=document.getElementById('panelTitle');
const panelState=document.getElementById('panelState');
const panelData=document.getElementById('panelData');
const proposalWorkspace=document.getElementById('proposalWorkspace');
const correlationValue=document.getElementById('correlationValue');

const workspaceTitle = document.getElementById('workspaceTitle');
const workspaceRecords = document.getElementById('workspaceRecords');
const workspaceForm = document.getElementById('workspaceForm');
const workspaceFeedback = document.getElementById('workspaceFeedback');
const workspaceAudit = document.getElementById('workspaceAudit');
const workspaceByPanel = {
  markets: ['watchlists', 'Watchlists'],
  orders: ['order-drafts', 'Order drafts'],
  positions: ['position-notes', 'Position notes'],
  risk: ['risk-scenarios', 'Risk scenarios'],
  custody: ['custody-work-items', 'Custody work items'],
  tokenization: ['tokenization-work-items', 'Tokenization work items'],
  'mint-proposals': ['tokenization-work-items', 'Tokenization work items'],
  settlement: ['settlement-work-items', 'Settlement work items'],
  audit: ['audit-notes', 'Audit notes'],
};
let activePanel = 'markets';
let workspaceItems = [];

function escapeHtml(value) {
  return String(value).replace(/[&<>'"]/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;',
  })[character]);
}

function renderValue(value) {
  if (Array.isArray(value) && value.length && value.every(item => item && typeof item === 'object' && !Array.isArray(item))) {
    const columns = [...new Set(value.flatMap(Object.keys))];
    return `<table><thead><tr>${columns.map(column => `<th>${escapeHtml(column)}</th>`).join('')}</tr></thead><tbody>${value.map(row => `<tr>${columns.map(column => `<td>${escapeHtml(row[column] ?? '')}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  }
  if (value && typeof value === 'object') {
    const records = value.records || value.items || value.data;
    if (Array.isArray(records)) return renderValue(records);
  }
  return `<pre class="json-view">${escapeHtml(JSON.stringify(value, null, 2))}</pre>`;
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {headers: {Accept: 'application/json', ...(options.headers || {})}, ...options});
  const body = await response.json();
  if (body.correlationId) correlationValue.textContent = body.correlationId;
  if (!response.ok) throw new Error(body.error || body.reason || `HTTP_${response.status}`);
  return body;
}

function idempotencyKey(operation) {
  const random = globalThis.crypto && globalThis.crypto.randomUUID ? globalThis.crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
  return `${operation}-${random}`;
}

function activeWorkspace() {
  return workspaceByPanel[activePanel];
}

function renderWorkspaceRecords() {
  if (!workspaceItems.length) {
    workspaceRecords.innerHTML = '<div class="workspace-empty">No active records</div>';
    return;
  }
  workspaceRecords.innerHTML = `<table><thead><tr><th>Title</th><th>Status</th><th>Version</th><th>Updated</th><th>Orchestrate</th><th>Actions</th></tr></thead><tbody>${workspaceItems.map(item => `<tr><td>${escapeHtml(item.title)}</td><td>${escapeHtml(item.status)}</td><td>${item.version}</td><td>${escapeHtml(item.updated_at)}</td><td><div class="orchestration-control"><select data-command-for="${item.record_id}" aria-label="Orchestration command for ${escapeHtml(item.title)}"><option value="activate">Activate</option><option value="validate">Validate</option><option value="request-review">Request review</option><option value="cancel">Cancel</option><option value="reopen">Reopen</option></select><button type="button" data-action="orchestrate" data-id="${item.record_id}" title="Run orchestration command" aria-label="Run orchestration command">▶</button></div></td><td><div class="record-actions"><button type="button" data-action="edit" data-id="${item.record_id}" title="Edit" aria-label="Edit">✎</button><button type="button" data-action="audit" data-id="${item.record_id}" title="Audit trail" aria-label="Audit trail">≡</button><button type="button" data-action="archive" data-id="${item.record_id}" title="Archive" aria-label="Archive">×</button></div></td></tr>`).join('')}</tbody></table>`;
}

function showWorkspaceFeedback(message, error = false) {
  workspaceFeedback.hidden = false;
  workspaceFeedback.className = `workspace-feedback${error ? ' error' : ''}`;
  workspaceFeedback.textContent = message;
}

function closeWorkspaceForm() {
  workspaceForm.hidden = true;
  workspaceForm.reset();
  document.getElementById('workspaceRecordId').value = '';
  document.getElementById('workspaceVersion').value = '';
  document.getElementById('workspaceRecordData').value = '{}';
}

function openWorkspaceForm(record = null) {
  workspaceAudit.hidden = true;
  workspaceFeedback.hidden = true;
  workspaceForm.hidden = false;
  document.getElementById('workspaceRecordId').value = record ? record.record_id : '';
  document.getElementById('workspaceVersion').value = record ? record.version : '';
  document.getElementById('workspaceRecordTitle').value = record ? record.title : '';
  document.getElementById('workspaceRecordStatus').value = record ? record.status : 'DRAFT';
  document.getElementById('workspaceRecordData').value = JSON.stringify(record ? record.data : {}, null, 2);
  document.getElementById('workspaceRecordTitle').focus();
}

async function loadWorkspace() {
  const [resource, label] = activeWorkspace();
  workspaceTitle.textContent = label;
  workspaceRecords.innerHTML = '<div class="workspace-empty">Loading records</div>';
  workspaceAudit.hidden = true;
  closeWorkspaceForm();
  try {
    const body = await requestJson(`/api/workspace/${encodeURIComponent(resource)}`);
    workspaceItems = body.items || [];
    renderWorkspaceRecords();
  } catch (error) {
    workspaceItems = [];
    workspaceRecords.innerHTML = '';
    showWorkspaceFeedback(`Workspace unavailable · ${error.message}`, true);
  }
}

async function loadPanel() {
  panelState.hidden = false;
  panelState.className = 'panel-state';
  panelState.innerHTML = '<div class="loading-line"></div><p>Loading verified upstream records</p>';
  panelData.hidden = true;
  proposalWorkspace.hidden = activePanel !== 'mint-proposals' && activePanel !== 'settlement';
  await loadWorkspace();
  try {
    const body = await requestJson(`/api/panels/${encodeURIComponent(activePanel)}`);
    panelState.hidden = true;
    panelData.hidden = false;
    panelData.innerHTML = renderValue(body.data);
  } catch (error) {
    panelState.classList.add('unavailable');
    panelState.innerHTML = `<strong>Panel unavailable</strong><p>${escapeHtml(error.message)}</p>`;
  }
}

panelButtons.forEach(button => button.addEventListener('click', () => {
  panelButtons.forEach(item => item.classList.remove('active'));
  button.classList.add('active');
  activePanel = button.dataset.panel;
  panelTitle.textContent = button.textContent.trim().replace(/^\d+/, '').trim();
  loadPanel();
}));

document.getElementById('refreshPanel').addEventListener('click', loadPanel);
document.getElementById('newWorkspaceRecord').addEventListener('click', () => openWorkspaceForm());
document.getElementById('cancelWorkspaceEdit').addEventListener('click', closeWorkspaceForm);

workspaceRecords.addEventListener('click', async event => {
  const button = event.target.closest('button[data-action]');
  if (!button) return;
  const record = workspaceItems.find(item => item.record_id === button.dataset.id);
  if (!record) return;
  const [resource] = activeWorkspace();
  if (button.dataset.action === 'edit') {
    openWorkspaceForm(record);
    return;
  }
  if (button.dataset.action === 'audit') {
    try {
      const body = await requestJson(`/api/workspace/${encodeURIComponent(resource)}/${record.record_id}/audit`);
      workspaceAudit.hidden = false;
      workspaceAudit.innerHTML = `<h3>${escapeHtml(record.title)} · audit trail</h3><pre>${escapeHtml(JSON.stringify(body.events, null, 2))}</pre>`;
    } catch (error) {
      showWorkspaceFeedback(`Audit unavailable · ${error.message}`, true);
    }
    return;
  }
  if (button.dataset.action === 'orchestrate') {
    const command = workspaceRecords.querySelector(`select[data-command-for="${record.record_id}"]`).value;
    try {
      await requestJson(`/api/orchestration/${encodeURIComponent(resource)}/${record.record_id}/commands/${encodeURIComponent(command)}`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'Idempotency-Key': idempotencyKey(`orchestrate-${command}`)},
        body: JSON.stringify({expectedVersion: record.version}),
      });
      showWorkspaceFeedback(`Command completed · ${command}`);
      await loadWorkspace();
    } catch (error) {
      showWorkspaceFeedback(`Orchestration failed · ${error.message}`, true);
    }
    return;
  }
  if (button.dataset.action === 'archive') {
    try {
      await requestJson(`/api/workspace/${encodeURIComponent(resource)}/${record.record_id}`, {
        method: 'DELETE',
        headers: {'Content-Type': 'application/json', 'Idempotency-Key': idempotencyKey('archive')},
        body: JSON.stringify({expectedVersion: record.version}),
      });
      showWorkspaceFeedback('Record archived');
      await loadWorkspace();
    } catch (error) {
      showWorkspaceFeedback(`Archive failed · ${error.message}`, true);
    }
  }
});

workspaceForm.addEventListener('submit', async event => {
  event.preventDefault();
  const [resource] = activeWorkspace();
  const recordId = document.getElementById('workspaceRecordId').value;
  let data;
  try {
    data = JSON.parse(document.getElementById('workspaceRecordData').value);
  } catch (_error) {
    showWorkspaceFeedback('Record data must be valid JSON', true);
    return;
  }
  const payload = {
    title: document.getElementById('workspaceRecordTitle').value,
    status: document.getElementById('workspaceRecordStatus').value,
    data,
  };
  if (recordId) payload.expectedVersion = Number(document.getElementById('workspaceVersion').value);
  try {
    await requestJson(`/api/workspace/${encodeURIComponent(resource)}${recordId ? `/${recordId}` : ''}`, {
      method: recordId ? 'PATCH' : 'POST',
      headers: {'Content-Type': 'application/json', 'Idempotency-Key': idempotencyKey(recordId ? 'update' : 'create')},
      body: JSON.stringify(payload),
    });
    closeWorkspaceForm();
    showWorkspaceFeedback(recordId ? 'Record updated' : 'Record created');
    await loadWorkspace();
  } catch (error) {
    showWorkspaceFeedback(`Save failed · ${error.message}`, true);
  }
});

document.getElementById('proposalForm').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const action = document.getElementById('proposalAction').value;
  const payload = Object.fromEntries(new FormData(form));
  const target = document.getElementById('proposalResult');
  target.hidden = false;
  target.textContent = 'Submitting approval proposal';
  try {
    const body = await requestJson(`/api/proposals/${encodeURIComponent(action)}`, {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload),
    });
    target.textContent = `${body.status} · ${body.proposalId} · not executed`;
  } catch (error) {
    target.textContent = `Proposal rejected · ${error.message}`;
  }
});

fetch('/readyz').then(response => response.json()).then(body => {
  const configured = Array.isArray(body.configuredPanels) ? body.configuredPanels.length : 0;
  const durable = body.workspace && body.workspace.durable ? 'durable' : body.workspace?.backend || 'unknown';
  document.getElementById('systemState').textContent = body.ready === true ? `${configured}/${panelButtons.length} upstreams · ${durable} writes` : 'Service unavailable';
}).catch(() => {
  document.getElementById('systemState').textContent = 'Readiness unavailable';
});

loadPanel();
