const {test} = require('node:test');
const assert = require('node:assert/strict');
const {isPlan, loadSkills, previewDraft} = require(process.env.SKILL_API_MODULE);
const fixtures = require('./fixtures/research-draft-v1.json');

test('wire contract accepts representative valid, invalid and unavailable plans', () => {
  for (const {request, response} of fixtures) assert.equal(isPlan(response, request), true);
});

test('rejects stale, unsafe and inconsistent preview responses', () => {
  const {request, response} = fixtures[0];
  assert.equal(isPlan(response, {...request, skill_id: 'website_audit'}), false);
  assert.equal(isPlan(response, {...request, inputs: {query: 'changed'}}), false);
  assert.equal(isPlan({...response, execution_eligible: true}, request), false);
  assert.equal(isPlan({...response, authorized_external_requests: 1}, request), false);
  assert.equal(isPlan({...response, effective: null}, request), false);
  assert.equal(isPlan({...response, errors: {query: 'bad'}}, request), false);
});

test('preview client uses only local session and preview endpoints and forwards abort signal', async () => {
  const original = global.fetch;
  const calls = [];
  const controller = new AbortController();
  const {request, response} = fixtures[0];
  global.fetch = async (url, options) => {
    calls.push([url, options]);
    return {ok: true, json: async () => url === '/api/session' ? {csrf_token: 'test-token'} : response};
  };
  try {
    assert.deepEqual(await previewDraft(request, controller.signal), response);
    assert.deepEqual(calls.map(c => c[0]), ['/api/session', '/api/research-skills/preview']);
    assert.equal(calls[1][1].method, 'POST');
    assert.equal(calls[1][1].headers['X-CSRF-Token'], 'test-token');
    assert.equal(calls[1][1].signal, controller.signal);
    assert.deepEqual(JSON.parse(calls[1][1].body), request);
  } finally {global.fetch = original;}
});

test('registry client rejects malformed and duplicate skill definitions', async () => {
  const original = global.fetch;
  const skill = {skill_id:'test_skill', version:1, label:'Test', description:'Synthetic', workflow_id:'fixture',
    result_view:'fixture', fields:[], capabilities:[], policy_refs:[], source_requirements:[], model_requirements:[],
    evidence_requirements:[], availability:'preview_only', reason:'No runs'};
  try {
    global.fetch = async () => ({ok:true,json:async()=>[skill]});
    assert.deepEqual(await loadSkills(new AbortController().signal), [skill]);
    global.fetch = async () => ({ok:true,json:async()=>[skill,skill]});
    await assert.rejects(loadSkills(new AbortController().signal), /Invalid skill registry/);
    global.fetch = async () => ({ok:true,json:async()=>[{...skill,version:2}]});
    await assert.rejects(loadSkills(new AbortController().signal), /Invalid skill registry/);
  } finally {global.fetch = original;}
});
