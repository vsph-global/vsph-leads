const form = document.getElementById('search-form');
const statusEl = document.getElementById('status');
const errorEl = document.getElementById('error');
const resultsEl = document.getElementById('results');
const submitBtn = document.getElementById('submit');

function setStatus(text) {
  statusEl.textContent = text;
  statusEl.hidden = !text;
}

function showError(text) {
  errorEl.textContent = text;
  errorEl.hidden = !text;
}

function link(url, label) {
  if (!url) return document.createTextNode('—');
  const a = document.createElement('a');
  a.href = url;
  a.textContent = label || url;
  a.rel = 'noopener noreferrer';
  a.target = '_blank';
  return a;
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  showError('');
  resultsEl.hidden = true;
  const query = document.getElementById('query').value.trim();
  const provider = document.getElementById('provider').value;
  const mode = document.getElementById('mode').value;
  submitBtn.disabled = true;
  setStatus(`Running ${provider} (${mode})… this can take a minute.`);
  try {
    const session = await fetch('/api/session');
    if (!session.ok) throw new Error(`Session request failed (${session.status})`);
    const { csrf_token: token } = await session.json();
    const response = await fetch('/experiment/agent/api/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': token },
      body: JSON.stringify({ query, provider, mode }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data?.error?.message || `Request failed (${response.status})`);
    }
    render(data);
  } catch (err) {
    showError(err.message || String(err));
  } finally {
    submitBtn.disabled = false;
    setStatus('');
  }
});

function render(data) {
  document.getElementById('summary').textContent =
    `${data.status} · ${data.leads.length} leads · ${data.rejected_leads} rejected · ` +
    `${data.steps} steps · ${data.tool_calls} tool calls · ${data.elapsed_ms} ms` +
    (data.reason ? ` · ${data.reason}` : '');
  const tbody = document.getElementById('leads');
  tbody.replaceChildren();
  for (const lead of data.leads) {
    const tr = document.createElement('tr');
    const name = document.createElement('td');
    name.textContent = lead.name;
    const website = document.createElement('td');
    website.append(link(lead.website));
    const source = document.createElement('td');
    source.append(link(lead.source_url, 'source'));
    const verified = document.createElement('td');
    verified.textContent = Object.keys(lead.field_evidence || {}).join(', ');
    const notes = document.createElement('td');
    notes.textContent = lead.notes || '';
    tr.append(name, website, source, verified, notes);
    tbody.append(tr);
  }
  const evidence = document.getElementById('evidence');
  evidence.replaceChildren();
  for (const item of data.evidence) {
    const li = document.createElement('li');
    li.append(`${item.tool}: `, link(item.source_url, item.source_url || 'no url'));
    if (item.excerpt) li.append(` — ${item.excerpt.slice(0, 160)}`);
    evidence.append(li);
  }
  resultsEl.hidden = false;
}
