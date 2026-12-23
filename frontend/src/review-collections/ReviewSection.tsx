import {useCallback,useEffect,useRef,useState} from 'react';
import {formatObservedAt} from '../company-profile/intelligence';
import {dispositions,listReviews,saveReview,type ReviewPage,type ReviewRead} from './api';

const label = (value:string) => value.replaceAll('_',' ');
const title = (value:string) => {const text=label(value);return text[0].toUpperCase()+text.slice(1);};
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

  return <section className="profile-review" aria-label="Review queue" aria-busy={loading||busy}>
    <h3>Review queue</h3>
    <p className="profile-review-intro">Record your decision and reason. Reviewing does not change the machine assessment.</p>
    {loading&&<p role="status">Loading review queue…</p>}
    {error&&<><p role="alert">{error}</p>{!loading&&<button className="secondary" onClick={()=>setAttempt(n=>n+1)}>Retry review queue</button>}</>}
    {!loading&&page&&<>
      {!opportunityId&&<p className="notice">No qualification assessment exists for this company yet. Evaluate stored research first.</p>}
      {opportunityId&&<>
        <div className="profile-review-current">
          <h4>Current review</h4>
          {current?<dl className="profile-facts"><dt>Disposition</dt><dd><strong>{title(current.disposition)}</strong></dd>
            {current.reason&&<><dt>Reason</dt><dd>{current.reason}</dd></>}
            <dt>Operator</dt><dd>{current.operator}</dd>
            <dt>Recorded</dt><dd><time dateTime={current.created_at} title={current.created_at}>{formatObservedAt(current.created_at)}</time></dd></dl>
            :<p>No review recorded yet.</p>}
        </div>
        <div className="profile-review-form"><h4>Record a review</h4>
          <label className="profile-review-field">Disposition <select disabled={busy||loading||!opportunityId} value={disposition} onChange={e=>{
            const value=dispositions.find(d=>d===e.target.value);
            if(value){setDisposition(value);setNotice('');}}}
            >{dispositions.map(d=><option value={d} key={d}>{title(d)}</option>)}</select></label>
          <label className="profile-review-field">Reason {decisive(disposition)?'(required)':'(optional)'} <input type="text" disabled={busy} value={reason} onChange={e=>setReason(e.target.value)} placeholder={decisive(disposition)?'Why this disposition?':'Optional reason'}/></label>

          <button disabled={busy||loading||!opportunityId||(decisive(disposition)&&!reason.trim())} onClick={submit}>
            {busy?'Recording…':`Record ${title(disposition)}`}
          </button>
          {notice&&<p role="status">{notice}</p>}
        </div>
        <h4>Review history</h4>
        {page.items.length===0?<p>No reviews recorded for this company.</p>:<ul className="profile-review-history">
          {page.items.map((r:ReviewRead)=><li key={r.id}>
            <div className="profile-review-history-heading"><strong>{title(r.disposition)}</strong><time dateTime={r.created_at} title={r.created_at}>{formatObservedAt(r.created_at)}</time></div>{r.reason&&<p>{r.reason}</p>}
            <small>Recorded by {r.operator}</small><details className="profile-source-provenance"><summary>Opportunity reference</summary><p>{r.opportunity_id}</p></details>
          </li>)}</ul>}
      </>}
    </>}
  </section>;
}
