import test from 'node:test';
import assert from 'node:assert/strict';
import {LiveSearchError, searchLive, needsProviderSettings} from './src/discovery/liveApi.ts';

test('empty public search is distinct from an outage and suggests non-location-specific queries', async t=>{
  t.mock.method(globalThis,'fetch',async (path,options)=>{
    if(path==='/api/session')return Response.json({csrf_token:'fixture'});
    assert.deepEqual(JSON.parse(options.body),{query:'Hiring for Software Developers',limit:25});
    return Response.json({status:'failed',reason:'search_no_results',leads:[],detail:'raw provider detail'});
  });
  await assert.rejects(searchLive('Hiring for Software Developers',new AbortController().signal,25),error=>{
    assert.ok(error instanceof LiveSearchError);
    assert.equal(error.message,'Public search returned no matching pages for this run. Try different keywords or a more specific company type, role, or other requirement.');
    assert.equal(needsProviderSettings(error.message),false);
    assert.ok(!error.message.includes('SearXNG')&&!error.message.includes('raw provider detail'));
    return true;
  });
});

test('hiring evidence must support employer and role, not just a generic employer page', async t=>{
  t.mock.method(globalThis,'fetch',async path=>path==='/api/session'?Response.json({csrf_token:'fixture'}):Response.json({status:'failed',reason:'hiring_evidence_missing',leads:[]}));
  await assert.rejects(searchLive('Hiring for Software Developers',new AbortController().signal),error=>{
    assert.ok(error instanceof LiveSearchError);
    assert.equal(error.message,'No employer and matching advertised role could be verified from the returned sources. Try a specific job title, or add a location if relevant.');
    assert.equal(needsProviderSettings(error.message),false);
    return true;
  });
});
