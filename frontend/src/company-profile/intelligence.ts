import type {CompanySummary,WebsiteResolution,IdentityResolution} from '../search-compare/api';
import type {Outcome} from '../qualification/api';
export type ResearchSkill='business_discovery'|'website_audit'|'contact_research'|'deep_investigation';
export function initials(name:string){return name.split(/[^\p{L}\p{N}]+/u).filter(Boolean).slice(0,2).map(word=>Array.from(word)[0]?.toUpperCase()).join('')||'?';}
export function formatObservedAt(value:string){return new Date(value).toLocaleString(undefined,{year:'numeric',month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZoneName:'short'});}
export const websiteLabel=(site:WebsiteResolution)=>site==='ambiguous'?'Conflicting hints':site==='not_discovered'?'Not discovered':'Unverified';
type Action={title:string;description:string;label:string;section:'Evidence'|'Audit'|'Opportunity'|'Review';skill?:ResearchSkill};
export function nextAction(input:{site:WebsiteResolution;identity:IdentityResolution;audit?:CompanySummary['latest_audit'];eligibility?:CompanySummary['eligibility']['status'];outcome?:Outcome}):Action{
  if(input.site==='ambiguous'||input.identity==='ambiguous')return {title:'Resolve conflicting evidence',description:'Stored identity or website hints conflict. Review the original observations before relying on them.',label:'Review source evidence',section:'Evidence'};
  if(input.site==='not_discovered')return {title:'Discover website identity',description:'No website has been recorded. Configure recorded discovery; live collection is not authorized.',label:'Configure discovery',section:'Evidence',skill:'business_discovery'};
  if(input.outcome==='qualified'||input.outcome==='rejected')return {title:'Review the assessment',description:'Inspect the stored qualification evidence and limitations. This is not a prediction of purchase intent.',label:'View assessment',section:'Opportunity'};
  if(input.audit&&input.audit.measured_checks>0)return {title:'Review measured findings',description:'Inspect the recorded audit and its coverage before assessing service relevance.',label:'Review audit',section:'Audit'};
  if(input.eligibility==='supported_fixture')return {title:'Inspect available audit options',description:'An eligible recorded fixture is available. Review the configured target and execution restrictions.',label:'Configure audit',section:'Audit',skill:'website_audit'};
  return {title:'Resolve website identity',description:'A candidate website is recorded, but its relationship to this business has not been established.',label:'Inspect evidence',section:'Evidence'};
}
