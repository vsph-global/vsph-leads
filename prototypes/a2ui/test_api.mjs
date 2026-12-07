import assert from 'node:assert/strict';
const base='http://127.0.0.1:8766';
async function post(path,data,origin=base){
 const res=await fetch(base+path,{method:'POST',headers:{'content-type':'application/json',origin},body:JSON.stringify(data)});
 return [res.status,await res.json()];
}
let [status,plan]=await post('/api/view',{scenario:'plan',mode:'generated'});
assert.equal(status,200);assert.equal(plan.mode,'generated');
const event={surfaceId:plan.surfaceId,action:'confirmDraft',draftRef:'draft-1',confirmed:true,candidateLimit:2,eventId:'e1'};
let [code,reply]=await post('/api/confirm',event);assert.equal(code,200);assert.equal(reply.researchStarted,false);
assert.equal((await post('/api/confirm',event))[0],409);
assert.equal((await post('/api/confirm',{...event,eventId:'e2'}))[0],409);
assert.equal((await post('/api/view',{scenario:'plan',mode:'generated'},'https://example.invalid'))[0],403);
for(const scenario of ['plan','compare'])for(const mode of ['disabled','invalid','unsupported','interrupted','generation-failed','assistant-unavailable','stale']){
 const [code,result]=await post('/api/view',{scenario,mode});assert.equal(code,200);assert.equal(result.mode,'static');assert.equal(result.view.scenario,scenario);
}
const [,first]=await post('/api/view',{scenario:'plan',mode:'generated'});
await post('/api/view',{scenario:'compare',mode:'generated',previous:first.surfaceId});
assert.equal((await post('/api/confirm',{...event,surfaceId:first.surfaceId}))[0],409);
const [,compare]=await post('/api/view',{scenario:'compare',mode:'generated'});
assert.equal((await post('/api/confirm',{...event,surfaceId:compare.surfaceId}))[0],409);
console.log('PASS loopback API: valid confirmation, replay/duplicate/origin rejection, 14 fallback cases, stale and comparison actions rejected');
