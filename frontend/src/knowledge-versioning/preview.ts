import type {KnowledgeVersionRead} from './api';

type Kind=KnowledgeVersionRead['kind'];
type Content=KnowledgeVersionRead['content'];
const dates=['2026-11-18T10:30:00Z','2026-12-08T10:30:00Z','2026-12-16T10:30:00Z'];
function examples(kind:Kind,prior:Content,current:Content,draft:Content):KnowledgeVersionRead[]{
  return ([prior,current,draft] as const).map((content,index):KnowledgeVersionRead=>({
    id:`example-${kind}-${index+1}`,kind,version:index+1,content,
    content_schema:`${kind.replaceAll('_','-')}-v1`,digest:'Synthetic example — not a real digest',
    approval_status:index===0?'superseded':index===1?'approved':'pending',operator:'Example operator',
    created_at:dates[index],approved_at:index===2?null:dates[index],
  })).reverse();
}
const website={id:'website-redesign',name:'Website redesign'};
const seo={id:'local-seo',name:'Local search optimization'};
const crm={id:'crm-integration',name:'CRM integration'};
const automation={id:'workflow-automation',name:'Workflow automation'};
const directory={id:'directories',pattern:'Business directories only',reason:'Research individual businesses, not aggregator listings.'};
const closed={id:'closed',pattern:'Permanently closed businesses',reason:'Not an active prospect.'};
const nofit={id:'no-fit',pattern:'No relevant service opportunity',reason:'Avoid an unsupported sales recommendation.'};
const sectors=['Healthcare clinics','Architecture and construction','Hospitality and tourism'];
export const EXAMPLE_KNOWLEDGE:Record<Kind,KnowledgeVersionRead[]>={
  service_catalog:examples('service_catalog',{services:[website,seo]},{services:[website,seo,crm]},{services:[website,seo,crm,automation]}),
  exclusion_rules:examples('exclusion_rules',{rules:[directory]},{rules:[directory,closed]},{rules:[directory,closed,nofit]}),
  targeting_rules:examples('targeting_rules',{sectors:sectors.slice(0,2)},{sectors},{sectors:[...sectors,'Professional services']}),
  qualification_rules:examples('qualification_rules',
    {rubric_version:'example-v1',weights:{improvement_need:25,service_fit:25,commercial_potential:20,contact_availability:15,evidence_quality:15}},
    {rubric_version:'example-v2',weights:{improvement_need:30,service_fit:25,commercial_potential:20,contact_availability:10,evidence_quality:15}},
    {rubric_version:'example-v3',weights:{improvement_need:30,service_fit:25,commercial_potential:15,contact_availability:10,evidence_quality:20}}),
};
export const EXAMPLE_EFFECT:Record<Kind,{summary:string;recompute:boolean}>={
  service_catalog:{summary:'Example impact: service changes affect future opportunity recommendations.',recompute:true},
  exclusion_rules:{summary:'Example impact: new exclusions change which businesses are considered for review.',recompute:true},
  targeting_rules:{summary:'Example impact: targeting changes guide which industries the team researches.',recompute:false},
  qualification_rules:{summary:'Example impact: changing scoring weights affects future qualification assessments.',recompute:true},
};
