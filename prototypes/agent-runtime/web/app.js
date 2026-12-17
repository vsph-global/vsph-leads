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

function line(cell, text, cls) {
  const span = document.createElement('span');
  span.textContent = text;
  if (cls) span.className = cls;
  cell.append(span);
}

function render(data) {
  document.getElementById('summary').textContent =
    `${data.status} · ${data.leads.length} leads · ${data.rejected_leads} rejected · ` +
    `${data.steps} steps · ${data.tool_calls} tool calls · ${data.elapsed_ms} ms` +
    (data.reason ? ` · ${data.reason}` : '');
  const tbody = document.getElementById('leads');
  tbody.replaceChildren();
  for (const lead of data.leads) {
    const tr = document.createElement('tr');
    const business = document.createElement('td');
    line(business, lead.name, 'name');
    if (lead.location) line(business, lead.location, 'muted');
    if (lead.size) line(business, `${lead.size} (reported)`, 'muted');
    if (lead.website) {
      const site = document.createElement('div');
      site.append(link(lead.website, 'Website'));
      business.append(site);
    }
    const maps = document.createElement('div');
    const mapsUrl = 'https://www.google.com/maps/search/?api=1&query=' +
      encodeURIComponent(`${lead.name} ${lead.location || ''}`);
    maps.append(link(mapsUrl, 'Maps search'));
    business.append(maps);

    const contacts = document.createElement('td');
    if (lead.phone) line(contacts, lead.phone, 'contact');
    if (lead.email) line(contacts, lead.email, 'contact');
    if (!lead.phone && !lead.email) line(contacts, 'Not found', 'empty');

    const people = document.createElement('td');
    if (lead.person || lead.role) {
      if (lead.person) line(people, lead.person, 'name');
      if (lead.role) line(people, lead.role, 'muted');
    } else {
      line(people, 'Not found', 'empty');
    }

    const profiles = document.createElement('td');
    if (lead.linkedin) profiles.append(link(lead.linkedin, 'LinkedIn'));
    if (lead.instagram) profiles.append(link(lead.instagram, 'Instagram'));
    if (!lead.linkedin && !lead.instagram) line(profiles, 'Not found', 'empty');

    const source = document.createElement('td');
    source.append(link(lead.source_url, 'source'));
    const verified = document.createElement('div');
    verified.className = 'muted';
    verified.textContent = 'Verified: ' + (Object.keys(lead.field_evidence || {}).join(', ') || 'none');
    source.append(verified);
    if (lead.notes) {
      const notes = document.createElement('div');
      notes.className = 'muted';
      notes.textContent = lead.notes;
      source.append(notes);
    }
    tr.append(business, contacts, people, profiles, source);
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
