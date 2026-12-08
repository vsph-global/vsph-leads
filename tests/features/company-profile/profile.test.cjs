const {test} = require('node:test');
const assert = require('node:assert/strict');
const {getCompany, ProfileError, readWorkspace, workspaceUrl} = require(process.env.PROFILE_MODULE);
const fixture = {
  id: '8cfa50e0-19b8-518d-90f4-930801a7d103', business_name: 'Aster Forge (fictional)',
  identity_status: 'unresolved', website_url: 'https://aster.example.test/', website_status: 'candidate_unverified',
  industry: null, city: 'Sample City', region: null, country: null,
  evidence: [{id: '280d681a-4a57-56da-8b3b-d39324e9b8c1', company_id: '8cfa50e0-19b8-518d-90f4-930801a7d103',
    source_type: 'synthetic_seed', source_url: 'https://seed.example.test/aster', attribution: 'Synthetic operator fixture',
    observed_at: '2026-12-07T00:00:00Z', verification_status: 'unverified'}]
};
const signal = new AbortController().signal;
const respond = (data, status=200) => async () => new Response(JSON.stringify(data), {status});
const rejectsCode = (promise, code) => assert.rejects(promise, e => e instanceof ProfileError && e.code === code);

test('reads exact ID from local endpoint; preserves nullable fields and ignores additive fields', async () => {
  const record = {...fixture, future_field: 'ignored'};
  const result = await getCompany(fixture.id, signal, async (url, options) => {
    assert.equal(url, '/api/companies/' + fixture.id);
    assert.equal(options.method, 'GET'); assert.equal(options.signal, signal);
    return new Response(JSON.stringify(record));
  });
  assert.deepEqual(result, record); assert.equal(result.industry, null);
});
test('missing and path-invalid IDs do not fetch; opaque non-UUID ID works', async () => {
  for (const id of ['', ' ', '../bad', '/', '..', 'a/b', '\\', '\ud800']) {
    await rejectsCode(getCompany(id, signal, async () => {assert.fail('fetch');}), 'invalid-id');
  }
  const record = {...fixture, id: 'opaque:42', evidence: []};
  assert.equal((await getCompany(record.id, signal, respond(record))).id, record.id);
});
test('rejects wrong identity, cross-company evidence, duplicate evidence and unrecognized status', async () => {
  for (const data of [
    {...fixture, id:'another'}, {...fixture, evidence:[{...fixture.evidence[0],company_id:'another'}]},
    {...fixture, evidence:[fixture.evidence[0],fixture.evidence[0]]}, {...fixture, identity_status:'invented'},
    {...fixture, evidence:[{...fixture.evidence[0],observed_at:'yesterday'}]}, {...fixture, industry:undefined},
    {...fixture, evidence:[{...fixture.evidence[0],verification_status:'verified'}]},
  ]) await rejectsCode(getCompany(fixture.id, signal, respond(data)), 'invalid-response');
});
test('valid empty evidence, missing site and unavailable records are distinct', async () => {
  const record = {...fixture, website_url:null,website_status:'not_discovered',evidence:[]};
  assert.deepEqual(await getCompany(fixture.id, signal, respond(record)), record);
  await rejectsCode(getCompany(fixture.id, signal, respond({},404)), 'not-found');
  await rejectsCode(getCompany(fixture.id, signal, respond({},503)), 'unavailable');
  await rejectsCode(getCompany(fixture.id, signal, async()=>{throw new TypeError('network');}), 'unavailable');
  await rejectsCode(getCompany(fixture.id, signal, async()=>new Response('bad JSON')), 'invalid-response');
});
test('aborted transport cannot return stale data even if transport ignores the signal', async () => {
  const controller = new AbortController();
  const result = getCompany(fixture.id, controller.signal, async()=>{controller.abort();return new Response(JSON.stringify(fixture));});
  await assert.rejects(result, e=>e.name==='AbortError');
});
test('deep link round trip keeps search and offset; absent selection differs from empty ID', () => {
  const base = new URL('http://127.0.0.1:8765/?unrelated=keep');
  const state = {query:'Aster & Co',offset:25,companyId:fixture.id};
  const url = workspaceUrl(base,state);
  assert.deepEqual(readWorkspace(url),state); assert.equal(url.searchParams.get('unrelated'),'keep');
  assert.equal(readWorkspace(new URL('http://localhost/?company=')).companyId,'');
  assert.equal(readWorkspace(new URL('http://localhost/')).companyId,null);
  assert.equal(readWorkspace(new URL('http://localhost/?offset=-2')).offset,0);
  assert.equal(readWorkspace(new URL('http://localhost/?offset=26')).offset,0);
});
