// Presentation-only adapter for the existing typed registry. Never used by a production route.
import type {DraftRequest,InputField,Inputs,PlanPreview,Skill} from './api';
import type {DiscoverPreview} from '../discovery/previewData';
const text=(key:string,label:string,required=false):InputField=>({key,label,kind:'text',required,default:null,minimum:null,maximum:null,choices:[]});
const choice=(key:string,label:string,choices:string[],value:string):InputField=>({key,label,kind:'choice',required:false,default:value,minimum:null,maximum:null,choices});
const limit=(key:string,label:string,value:number,minimum:number,maximum:number):InputField=>({key,label,kind:'integer',required:false,default:value,minimum,maximum,choices:[]});
const company:InputField={...text('company_id','Stored company ID',true),kind:'company'};
const target=[text('query','Research query',true),text('city','City / geography'),text('industry','Industry')];
const source=choice('source_id','Source (synthetic fixture)',['synthetic_directory_v1'],'synthetic_directory_v1');
const caps=[limit('candidate_limit','Candidate limit',20,1,20),limit('request_limit','Recorded request limit',1,0,1)];
const provider=choice('provider','Intended model provider',['none','ollama','openai'],'none');
const make=(skill_id:string,label:string,fields:InputField[]):Skill=>({skill_id,label,fields,version:1,description:'Inspect configuration and limits.',workflow_id:skill_id,result_view:'preview',capabilities:[],source_requirements:[],model_requirements:[],policy_refs:[],evidence_requirements:[],availability:'preview_only',reason:'Execution is disabled in preview.'});
export const previewSkills:Skill[]=[
  make('business_discovery','Business discovery',[...target,source,...caps]),
  make('opportunity_finder','Opportunity finder',[...target,choice('service','Service focus',['website_modernization'],'website_modernization'),source,provider,...caps]),
  make('website_audit','Website audit',[company,choice('scope','Audit scope',['homepage'],'homepage'),limit('request_limit','Proposed request cap (not authorized)',1,0,1)]),
  make('contact_research','Contact research',[company,choice('scope','Permitted channel scope',['public_business_channel'],'public_business_channel'),limit('request_limit','Recorded page limit',8,1,16)]),
  make('deep_investigation','Deep investigation',[company,text('audit_id','Stored audit ID',true),choice('provider','Mock provider',['ollama','openai'],'ollama'),limit('model_limit','Mock model decisions',4,0,8),limit('tool_limit','Evidence lookups',2,0,12)]),
  make('compare_leads','Compare leads',[]),
];
export function previewPlan(requested:DraftRequest,preview:DiscoverPreview):PlanPreview{
  const skill=previewSkills.find(s=>s.skill_id===requested.skill_id);
  const errors:Record<string,string>={},effective:Inputs={},applied_defaults:string[]=[];
  if(!skill)errors.skill_id='Unknown skill.';
  for(const field of skill?.fields??[]){
    const supplied=Object.hasOwn(requested.inputs,field.key);
    let value=supplied?requested.inputs[field.key]:field.default;
    if(!supplied&&field.default!==null)applied_defaults.push(field.key);
    if(typeof value==='string')value=value.trim()||null;
    if(value===null){if(field.required||field.default!==null)errors[field.key]='A value is required.';}
    else if(field.kind==='integer'){if(typeof value!=='number'||!Number.isInteger(value)||value<(field.minimum??0)||value>(field.maximum??0))errors[field.key]='Outside the allowed range.';}
    else if(typeof value!=='string'||(field.kind==='choice'&&!field.choices.includes(value)))errors[field.key]='Invalid value.';
    effective[field.key]=value;
  }
  const selected=preview.profiles.find(c=>c.id===effective.company_id);
  if(effective.company_id&&!selected)errors.company_id='Stored company not found.';
  const valid=Object.keys(errors).length===0;
  const model=effective.provider;
  return {schema_version:1,requested,effective:valid?effective:null,applied_defaults,valid,errors,capabilities:[],policy_refs:[],source_requirements:[],model_requirements:[],evidence_requirements:[],provider_selection:model==='ollama'||model==='openai'?model:'none',blockers:['Execution is disabled in preview.'],restrictions:['No API requests or writes.'],stored_target:selected?{company_id:selected.id,business_name:selected.business_name,website_url:selected.website_url,identity_status:selected.identity_status,website_status:selected.website_status}:null,execution_eligible:false,authorized_external_requests:0,authorized_model_calls:0};
}
