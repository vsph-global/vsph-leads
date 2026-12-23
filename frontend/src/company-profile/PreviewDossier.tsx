import type {ReactNode} from 'react';
import type {Company} from '../discovery/api';
import type {CompanySummary} from '../search-compare/api';
import type {Opportunity} from '../qualification/api';
import type {ReviewRead} from '../review-collections/api';
import {Icon} from '../ui/Icon';
import {formatObservedAt} from './intelligence';

// Read-only presentation fixtures. These never enter a production request, database
// or export; use reserved example.test references as plain text, not hyperlinks.
type Props = {company:Company; summary?:CompanySummary; assessment?:Opportunity};
type Check = {name:string;detail:string;status:'Observed'|'Review'|'Not measured'};
const date=(value:string)=>formatObservedAt(value);
function auditChecks(summary?:CompanySummary):Check[] {
  const measured=summary?.latest_audit?.measured_checks??0;
  const labels=['Homepage response','Page metadata','Search visibility','Redirect path','Navigation sample','Enquiry path'];
  const healthy=summary?.id==='preview-discover-5';
  const findings=['Recorded homepage responds successfully.',healthy?'Recorded title, description and heading are present.':'Recorded homepage lacks a meta description.','No noindex directive in the recorded metadata.','Recorded same-origin redirect is consistent.','Recorded sample of public navigation is reachable.','Recorded enquiry path is present.'];
  return labels.map((name,i)=>({
    name,detail:i<measured?findings[i]:'No measurement in this example.',
    status:i>=measured?'Not measured':i===1&&!healthy?'Review':'Observed',
  }));
}
function exampleTarget(company:Company,summary?:CompanySummary){
  if(summary?.website_resolution==='ambiguous'||!company.website_url)return null;
  try {
    const url=new URL(company.website_url);
    return url.protocol==='https:'&&url.hostname.endsWith('.example.test')?url.href:null;
  } catch {return null;}

}
function sourceReference(company:Company){
  return company.source_details?.observations[0]?.source_url??company.evidence[0]?.source_url??null;
}
function Snapshot({items}:{items:readonly {label:string;value:ReactNode}[]}){
  return <div className="intelligence-snapshot preview-dossier-snapshot">{items.map(item=><div key={item.label}>
    <span>{item.label}</span><strong>{item.value}</strong>
  </div>)}</div>;
}
function Section({title,label,description,children}:{title:string;label:string;description:string;children:ReactNode}){
  return <section className="preview-dossier" aria-label={label}>
    <header><h3>{title}</h3><p>{description}</p></header>{children}
  </section>;
}
function FixtureSource({url}:{url:string|null}){
  return <span className="preview-dossier-source">{url??'No source reference recorded'}</span>;
}
function CheckRows({checks,source}:{checks:Check[];source:string|null}){
  return <ul className="preview-dossier-rows" aria-label="Website checks">{checks.map(check=><li key={check.name}>
    <div className="preview-dossier-row-heading"><strong>{check.name}</strong><span className="preview-dossier-state" data-state={check.status}>{check.status}</span></div>
    <p>{check.detail}</p>{check.status!=='Not measured'&&<FixtureSource url={source}/>}
  </li>)}</ul>;
}
function DisabledAction({children}:{children:ReactNode}){
  return <div className="preview-dossier-actions"><button type="button" disabled>{children}</button><small>Unavailable in preview</small></div>;
}
export function PreviewAudit({company,summary}:Props){
  const audit=summary?.latest_audit;
  const target=exampleTarget(company,summary);
  const checks=auditChecks(summary);
  return <Section title="Website audit" label="Website audit" description="Sample observations demonstrate how website findings appear. No website has been checked here.">
    <Snapshot items={[{label:'Audit status',value:audit?(audit.status==='partial'?'Partial':audit.status[0].toUpperCase()+audit.status.slice(1)):'Not run'},{label:'Checks measured',value:(audit?.measured_checks??0)+' / '+(audit?.intended_checks??checks.length)},{label:'Review findings',value:checks.filter(c=>c.status==='Review').length}]}/>
    <dl className="profile-facts"><dt>Website</dt><dd>{target??'No unambiguous website recorded'}</dd><dt>Recorded</dt><dd>{audit?date(audit.completed_at):'Not yet measured'}</dd></dl>
    <h4>Check results</h4><CheckRows checks={checks} source={target}/>
    {audit?.limitations.length?<details className="profile-technical"><summary>Audit limitations</summary><ul>{audit.limitations.map(l=><li key={l}>{l}</li>)}</ul></details>:null}
    <DisabledAction>Run website audit</DisabledAction>
  </Section>;
}
export function PreviewContacts({company,summary,assessment}:Props){
  const target=exampleTarget(company,summary);
  const domain=target?new URL(target).hostname:null;
  const source=target?new URL('/contact',target).href:sourceReference(company);
  const entries=domain&&(!assessment||assessment.contact_availability==='supported_channel')?[{label:'Business email',value:'hello@'+domain,detail:'General enquiries published on the fictional contact page.'},
    {label:'Public role',value:'Office / enquiries',detail:'No named decision-maker or private address is implied.'}]:[];
  return <Section title="Public business contacts" label="Contact research" description="Illustrative public channels from the fictional record. These are not verified contacts.">
    <Snapshot items={[{label:'Contact channels',value:entries.length?1:0},{label:'Public roles',value:entries.length?1:0},{label:'Unknown',value:entries.length?2:4}]}/>
    <h4>Supported example contacts</h4>
    {entries.length?<ul className="preview-dossier-rows">{entries.map(entry=><li key={entry.label}><span className="preview-dossier-label">{entry.label}</span><div className="preview-dossier-row-heading"><strong>{entry.value}</strong><span className="preview-dossier-state">Example</span></div><p>{entry.detail}</p><FixtureSource url={source}/></li>)}</ul>:<p>No supported public channel has been recorded for this example.</p>}
    <h4>Not established</h4><dl className="profile-facts"><dt>Phone</dt><dd>Unknown</dd><dt>Named decision-maker</dt><dd>Unknown</dd>{!entries.length&&<><dt>Email</dt><dd>Unknown</dd><dt>Public business role</dt><dd>Unknown</dd></>}</dl>
    <DisabledAction>Run contact research</DisabledAction>
  </Section>;
}
export function PreviewInvestigation({company,summary}:Props){
  const audit=summary?.latest_audit;
  const checks=auditChecks(summary);
  const entries=checks.filter(check=>check.status==='Review');
  const target=exampleTarget(company,summary);
  const unresolved=checks.filter(check=>check.status==='Not measured').length;
  return <Section title="Deep investigation" label="Adaptive investigation" description="Recorded example analysis of the fictional source evidence, not an AI run or live inference.">
    <Snapshot items={[{label:'Run status',value:audit?'Partial example':'Awaiting evidence'},{label:'Measured findings',value:entries.length},{label:'Unknown checks',value:unresolved}]}/>
    <h4>Evidence considered</h4><ul className="preview-dossier-rows"><li><div className="preview-dossier-row-heading"><strong>Business identity</strong><span className="preview-dossier-state">Unverified</span></div><p>Directory information names this business; ownership still needs confirmation.</p><FixtureSource url={sourceReference(company)}/></li>
      {entries.map(check=><li key={check.name}><div className="preview-dossier-row-heading"><strong>{check.name}</strong><span className="preview-dossier-state" data-state="Review">Review</span></div><p>{check.detail}</p><FixtureSource url={target}/></li>)}
      <li><div className="preview-dossier-row-heading"><strong>Commercial relevance</strong><span className="preview-dossier-state">Unknown</span></div><p>Public evidence does not establish purchase intent or willingness to engage.</p></li>
    </ul>
    <details className="profile-technical"><summary>Limitations and next evidence</summary><ul><li>Confirm the business and website identity.</li><li>Inspect unmeasured checks before drawing conclusions.</li><li>No model calls or live requests were made in this preview.</li></ul></details>
    <DisabledAction>Start investigation</DisabledAction>
  </Section>;
}
export function previewReview(companyId:string,assessment?:Opportunity):ReviewRead|null{
  if(!assessment||assessment.company_id!==companyId)return null;
  const disposition=companyId==='preview-discover-4'&&assessment.outcome==='qualified'?'approved'
    :companyId==='preview-discover-5'&&assessment.outcome==='rejected'?'rejected'
    :companyId==='preview-discover-6'?'deferred':null;
  if(!disposition)return null;
  const reason=disposition==='approved'?'Example criteria support further research; commercial intent remains unknown.':disposition==='rejected'?'Example criteria do not support the selected service.':'Confirm website ownership and unresolved evidence before progressing.';
  return {id:companyId+'-preview-review',company_id:companyId,opportunity_id:assessment.id,disposition,reason,operator:'Preview reviewer',created_at:assessment.evaluated_at};
}
export function PreviewReview({company,assessment}:Props){
  const review=previewReview(company.id,assessment);
  return <Section title="Review queue" label="Review queue" description="Fictional human review of the assessment. Changes and downloads are disabled in preview.">
    {review?<><Snapshot items={[{label:'Disposition',value:review.disposition[0].toUpperCase()+review.disposition.slice(1)},{label:'Assessment',value:assessment?.outcome??'Not assessed'},{label:'Reviewed',value:'Example'}]}/><h4>Current review</h4><dl className="profile-facts"><dt>Reason</dt><dd>{review.reason}</dd><dt>Recorded by</dt><dd>{review.operator}</dd><dt>Recorded</dt><dd>{date(review.created_at)}</dd></dl>
      <h4>Review history</h4><ul className="preview-dossier-rows"><li><div className="preview-dossier-row-heading"><strong>{review.disposition[0].toUpperCase()+review.disposition.slice(1)}</strong><Icon name="history"/></div><p>{review.reason}</p><time dateTime={review.created_at}>{date(review.created_at)}</time></li></ul></>:<><Snapshot items={[{label:'Disposition',value:'Pending'},{label:'Assessment',value:assessment?.outcome??'Not assessed'},{label:'Reviewed',value:'Not yet'}]}/><h4>Current review</h4><p>{assessment?'The recorded example assessment is ready for human review. No disposition has been recorded.':'No assessment has been recorded for this fictional company.'}</p><h4>Review history</h4><p>No previous review in this example.</p></>}
    <div className="preview-dossier-actions"><button type="button" disabled>Record review</button><button className="secondary" type="button" disabled>Export opportunities</button></div>
  </Section>;
}
