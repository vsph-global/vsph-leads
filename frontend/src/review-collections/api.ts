const record = (v:unknown):v is Record<string,unknown> => typeof v==='object'&&v!==null&&!Array.isArray(v);
const str = (v:unknown,max=2048):v is string => typeof v==='string'&&v.length>0&&v.length<=max;
const num = (v:unknown,max:number):v is number => typeof v==='number'&&Number.isInteger(v)&&v>=0&&v<=max;
const utc = (v:unknown):v is string => typeof v==='string'&&/(?:Z|\+00:00)$/.test(v)&&Number.isFinite(Date.parse(v));
const oneOf = <T extends string>(values:readonly T[],v:unknown):v is T => values.some(x=>x===v);

export interface ReviewRead {id:string;opportunity_id:string;company_id:string;disposition:'saved'|'unsaved'|'approved'|'rejected'|'deferred';reason:string|null;operator:string;created_at:string}
export interface ReviewPage {items:ReviewRead[];total:number;limit:number;offset:number}
const dispositions = ['saved','unsaved','approved','rejected','deferred'] as const;
const reviewRead = (v:unknown,company:string):v is ReviewRead => record(v)&&str(v.id,80)&&str(v.opportunity_id,80)&&v.company_id===company&&
  oneOf(dispositions,v.disposition)&&(v.reason===null||str(v.reason,512))&&str(v.operator,80)&&utc(v.created_at);
const reviewPage = (v:unknown,company:string):v is ReviewPage => record(v)&&Array.isArray(v.items)&&v.items.every(x=>reviewRead(x,company))&&
  num(v.total,100000)&&num(v.limit,100)&&num(v.offset,10000);
const companyPath = (id:string) => '/api/companies/'+encodeURIComponent(id);

export async function listReviews(company:string,signal:AbortSignal):Promise<ReviewPage>{
  const r=await fetch(companyPath(company)+'/reviews?limit=100&offset=0',{signal,redirect:'error'});
  if(!r.ok)throw new Error('Review queue unavailable.');
  const value:unknown=await r.json();
  if(!reviewPage(value,company))throw new Error('Invalid or foreign review data.');
  return value;
}
export async function saveReview(company:string,opportunityId:string,disposition:typeof dispositions[number],reason:string|null,operator:string,signal:AbortSignal):Promise<ReviewRead>{
  const session=await fetch('/api/session',{signal,redirect:'error'});
  if(!session.ok)throw new Error('Session unavailable.');
  const token:unknown=await session.json();
  if(!record(token)||!str(token.csrf_token,200))throw new Error('Invalid local session.');
  const r=await fetch(companyPath(company)+'/opportunities/'+encodeURIComponent(opportunityId)+'/review',{method:'POST',signal,redirect:'error',
    headers:{'Content-Type':'application/json','X-CSRF-Token':token.csrf_token},
    body:JSON.stringify({disposition,reason,operator})});
  if(!r.ok)throw new Error('Review not recorded.');
  const value:unknown=await r.json();
  if(!reviewRead(value,company)||value.opportunity_id!==opportunityId)throw new Error('Invalid or foreign review response.');
  return value;
}
export async function getReview(company:string,opportunityId:string,signal:AbortSignal):Promise<ReviewRead|null>{
  const r=await fetch(companyPath(company)+'/opportunities/'+encodeURIComponent(opportunityId)+'/review',{signal,redirect:'error'});
  if(r.status===404)return null;
  if(!r.ok)throw new Error('Review unavailable.');
  const value:unknown=await r.json();
  if(!reviewRead(value,company)||value.opportunity_id!==opportunityId)throw new Error('Invalid or foreign review response.');
  return value;
}
export {dispositions};
