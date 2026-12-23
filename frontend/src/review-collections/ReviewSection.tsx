import {useCallback,useEffect,useRef,useState} from 'react';
import {dispositions,listReviews,saveReview,type ReviewPage,type ReviewRead} from './api';

const label = (value:string) => value.replaceAll('_',' ');
const decisive = (d:string) => d==='approved'||d==='rejected'||d==='deferred';

export function ReviewSection({companyId}:{companyId:string}) {
  return <ReviewSectionScope key={companyId} companyId={companyId}/>;
}

function ReviewSectionScope({companyId}:{companyId:string}) {
  const [page,setPage]=useState<ReviewPage|null>(null);
  const [current,setCurrent]=useState<ReviewRead|null>(null);
  const [opportunityId,setOpportunityId]=useState<string|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [disposition,setDisposition]=useState<typeof dispositions[number]>('saved');
  const [reason,setReason]=useState('');
  const [busy,setBusy]=useState(false);
  const [attempt,setAttempt]=useState(0);
  const mutation=useRef<AbortController|null>(null);

  const load=useCallback((signal:AbortSignal)=>Promise.all([
    listReviews(companyId,signal),fetch('/api/companies/'+encodeURIComponent(companyId)+'/opportunity',{signal,redirect:'error'})
      .then(async r=>{
        if(r.status===404)return null;
        if(!r.ok)throw new Error('Opportunity lookup failed');
        const v:unknown=await r.json();
        if(!v||typeof v!=='object'||!('opportunity_id' in v)||typeof v.opportunity_id!=='string')throw new Error('Invalid opportunity lookup');
        return v.opportunity_id;
      })
  ]), [companyId]);

  useEffect(()=>{
    const controller=new AbortController();
    setLoading(true);setError('');setPage(null);setCurrent(null);setOpportunityId(null);
    load(controller.signal).then(([reviews,opp])=>{
      if(controller.signal.aborted)return;
      setPage(reviews);setOpportunityId(opp??null);
      setCurrent(reviews.items.find(r=>r.opportunity_id===opp)??null);setLoading(false);
    }).catch(()=>{
      if(controller.signal.aborted)return;
      setError('Review queue could not be loaded.');setLoading(false);
    });
    return ()=>controller.abort();
  },[load,attempt]);
  useEffect(()=>()=>mutation.current?.abort(),[]);

  async function submit(){
    if(busy||mutation.current||!opportunityId)return;
    if(decisive(disposition)&&!reason.trim()){setNotice('A reason is required for approved, rejected or deferred.');return;}
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');setNotice('');
    try{
      const review=await saveReview(companyId,opportunityId,disposition,reason.trim()||null,'operator',controller.signal);
      if(controller.signal.aborted)return;
      setCurrent(review);setPage(previous=>previous?{...reviewsWith(previous,review)}:null);
      setNotice(`Recorded ${label(disposition)}.`);
      setReason(decisive(disposition)?'':reason);
    }catch{
      if(!controller.signal.aborted)setError('Review could not be recorded.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }

  function reviewsWith(previous:ReviewPage,review:ReviewRead):ReviewPage{
    return {items:[review,...previous.items.filter(r=>r.id!==review.id)].slice(0,previous.limit),total:previous.total+(previous.items.some(r=>r.id===review.id)?0:1),limit:previous.limit,offset:previous.offset};
  }

  return <section aria-label="Review queue" aria-busy={loading||busy}>
    <h3>Review queue</h3>
    <p>Human review of the qualified opportunity. A review records a disposition and reason; it does not change the machine classification.</p>
    {loading&&<p role="status">Loading review queue…</p>}
    {error&&<><p role="alert">{error}</p>{!loading&&<button className="secondary" onClick={()=>setAttempt(n=>n+1)}>Retry review queue</button>}</>}
    {!loading&&page&&<>
      {!opportunityId&&<p className="notice">No qualification assessment exists for this company yet. Evaluate stored research first.</p>}
      {opportunityId&&<>
        <div className="evidence profile-source">
          <h4>Current review</h4>
          {current?<dl><dt>Disposition</dt><dd>{label(current.disposition)}</dd>
            {current.reason&&<><dt>Reason</dt><dd>{current.reason}</dd></>}
            <dt>Operator</dt><dd>{current.operator}</dd>
            <dt>Recorded</dt><dd><time dateTime={current.created_at}>{current.created_at}</time></dd></dl>
            :<p>No review recorded yet.</p>}
        </div>
        <h4>Record a review</h4>
        <div className="evidence profile-source">
          <label>Disposition <select disabled={busy||loading||!opportunityId} value={disposition} onChange={e=>{
            const value=dispositions.find(d=>d===e.target.value);
            if(value){setDisposition(value);setNotice('');}}}
            >{dispositions.map(d=><option value={d} key={d}>{label(d)}</option>)}</select></label>
          {decisive(disposition)&&<p><label>Reason (required) <input type="text" disabled={busy} value={reason} onChange={e=>setReason(e.target.value)} placeholder="Why this disposition?"/></label></p>}
          {!decisive(disposition)&&<p><label>Reason (optional) <input type="text" disabled={busy} value={reason} onChange={e=>setReason(e.target.value)} placeholder="Optional reason"/></label></p>}

          <button disabled={busy||loading||!opportunityId||(decisive(disposition)&&!reason.trim())} onClick={submit}>
            {busy?'Recording…':`Record ${label(disposition)[0].toUpperCase()+label(disposition).slice(1)}`}
          </button>
          {notice&&<p role="status">{notice}</p>}
        </div>
        <h4>Review history</h4>
        {page.items.length===0?<p>No reviews recorded for this company.</p>:<ul className="profile-observations">
          {page.items.map((r:ReviewRead)=><li key={r.id}>
            <strong>{label(r.disposition)}</strong>{r.reason?' · '+r.reason:''}
            <span>by {r.operator} · <time dateTime={r.created_at}>{r.created_at}</time> · opportunity {r.opportunity_id}</span>
          </li>)}</ul>}
      </>}
    </>}
  </section>;
}
