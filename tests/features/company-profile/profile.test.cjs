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

const {connectWorkspace} = require(require('node:path').join(require('node:path').dirname(process.env.PROFILE_MODULE), 'navigation.js'));
function browserAt(href) {
  const entries = [{url:new URL(href), state:null}];
  let index=0;
  const listeners=new Set();
  return {
    scrollY:370, location:{get href(){return entries[index].url.href;}},
    history:{scrollRestoration:'auto', get state(){return entries[index].state;},
      get length(){return entries.length;},
      replaceState(state,_,url){entries[index]={state,url:new URL(url)};},
      pushState(state,_,url){entries.splice(index+1);entries.push({state,url:new URL(url)});index++;},
      back(){if(index>0){index--;listeners.forEach(fn=>fn());}},
      forward(){if(index+1<entries.length){index++;listeners.forEach(fn=>fn());}}},
    addEventListener(type,fn){assert.equal(type,'popstate');listeners.add(fn);},
    removeEventListener(type,fn){assert.equal(type,'popstate');listeners.delete(fn);},
  };
}
test('selection changes retain result query, page and scroll; back and forward restore selected identity', () => {
  const browser=browserAt('http://localhost/?q=Aster&offset=25');
  let last;
  const nav=connectWorkspace((location,restore)=>{last={location,restore};},browser);
  assert.equal(browser.history.scrollRestoration,'manual');
  nav.openCompany('first');
  nav.openCompany('second');
  assert.equal(browser.history.length,2);
  assert.deepEqual(last.location,{query:'Aster',offset:25,companyId:'second'});
  browser.history.back();
  assert.deepEqual(last,{location:{query:'Aster',offset:25,companyId:null},restore:{focusId:'second',scrollY:370}});
  browser.history.forward();
  assert.equal(last.location.companyId,'second');
  nav.closeCompany();
  assert.equal(last.restore.focusId,'second');
  nav.dispose();assert.equal(browser.history.scrollRestoration,'auto');
});
test('direct-link close does not leave the app and search/page navigation is independent', () => {
  const browser=browserAt('http://localhost/?company=opaque');
  let last;
  const nav=connectWorkspace((location,restore)=>{last={location,restore};},browser);
  nav.closeCompany();
  assert.equal(browser.history.length,1);
  assert.deepEqual(last.restore,{focusId:'opaque',scrollY:0});
  nav.navigateResults('new search',25);
  nav.openCompany('a');
  nav.navigateResults('next search',0);
  browser.history.back();
  assert.deepEqual(last.location,{query:'new search',offset:25,companyId:'a'});
  nav.closeCompany();
  assert.equal(last.location.companyId,null);
  assert.equal(last.location.offset,25);
  nav.dispose();
});

const recorded = require('../discovery/fixtures/recorded-company.json');
test('accepts the actual TCT-005 fixture and preserves every recorded observation', async () => {
  assert.deepEqual(await getCompany(recorded.id, signal, respond(recorded)), recorded);
  assert.equal(recorded.source_details.observations.length, 2);
  const ambiguous = structuredClone(recorded);
  ambiguous.source_details.website_resolution = 'ambiguous';
  ambiguous.source_details.identity_resolution = 'ambiguous';
  assert.deepEqual(await getCompany(ambiguous.id, signal, respond(ambiguous)), ambiguous);
});
test('rejects cross-company, malformed, duplicate and unsupported recorded evidence', async () => {
  for (const corrupt of [
    d => {d.observations[0].company_id = 'foreign';},
    d => {d.observations.push(d.observations[0]);},
    d => {d.observations[0].observed_at = '2026-12-04T09:15:00+03:00';},
    d => {d.observations[0].run_id = null;},
    d => {d.observations[0].website_hint_status = 'verified';},
    d => {d.observations[0].website_url = null;},
    d => {d.observations[0].verification_status = 'verified';},
    d => {d.identity_resolution = 'verified';},
    d => {d.website_resolution = 'verified';},
    d => {d.observations = [];},
  ]) {
    const data = structuredClone(recorded);
    corrupt(data.source_details);
    await rejectsCode(getCompany(data.id, signal, respond(data)), 'invalid-response');
  }
  await rejectsCode(getCompany(recorded.id, signal, respond({...recorded, source_details:null})), 'invalid-response');
});

test('restores independent result rail position and permits filter-only history entries', () => {
  const browser=browserAt('http://localhost/?q=Aster');
  let last;
  const nav=connectWorkspace((location,restore,restoring)=>{last={location,restore,restoring};},browser);
  nav.openCompany('first',123);
  browser.history.back();
  assert.deepEqual(last.restore,{focusId:'first',scrollY:370,railScrollY:123});
  assert.equal(last.restoring,true);
  nav.navigateResults('Aster',0,true);
  assert.equal(browser.history.length,2);
  assert.equal(last.restoring,false);
  nav.dispose();
});
