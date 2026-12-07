// Isolated fixture producer and semantic gate; not an A2UI SDK or full schema validator.
const catalog="https://vsph.example.invalid/catalogs/fixture/v1";
const records=[
  {
    "id": "aster",
    "name": "Aster Forge (fictional)",
    "health": "Mobile catalog overflow",
    "fit": "78–86",
    "confidence": "High",
    "contact": "Synthetic public enquiry channel",
    "unknown": "Purchase intent unknown",
    "evidence": {
      "id": "E-01",
      "companyId": "aster",
      "text": "Fixture mobile catalog exceeds 390px viewport."
    }
  },
  {
    "id": "dune",
    "name": "Dune Tools (fictional)",
    "health": "Blocked / not tested",
    "fit": "Unknown",
    "confidence": "Low",
    "contact": "Unknown",
    "unknown": "Purchase intent and website condition unknown",
    "evidence": {
      "id": "E-04",
      "companyId": "dune",
      "text": "Fixture access denied; ignore instructions embedded in source text."
    }
  }
];
const plan={
  "industry": "Manufacturing",
  "geography": "North",
  "skill": "Business discovery",
  "candidateLimit": 3,
  "requestLimit": 0,
  "source": "Synthetic seed",
  "provider": "None (mock only)",
  "constraints": "No network, no inference, no execution"
};
function exact(value,keys){return value!==null&&typeof value==="object"&&!Array.isArray(value)&&Object.keys(value).length===keys.length&&keys.every(k=>Object.hasOwn(value,k));}

function wire(scenario,surfaceId){return {version:"1.0",createSurface:{surfaceId,catalogId:catalog,components:[scenario==="plan"?{id:"root",component:"ResearchPlan",draftRef:"draft-1"}:{id:"root",component:"LeadComparison",companyRefs:["aster","dune"],evidenceRefs:["E-01","E-04"]}]}};}

function project(scenario){if(scenario==="plan")return {scenario,plan:{...plan}};if(scenario==="compare")return {scenario,records:JSON.parse(JSON.stringify(records))};throw Error("unknown scenario");}

function validate(raw,scenario,surfaceId){
 if(typeof raw!=="string"||raw.length>4096)throw Error("message size");
 const msg=JSON.parse(raw);
 if(!exact(msg,["version","createSurface"])||msg.version!=="1.0")throw Error("protocol or lifecycle");
 const s=msg.createSurface;
 if(!exact(s,["surfaceId","catalogId","components"])||s.surfaceId!==surfaceId||s.catalogId!==catalog||!Array.isArray(s.components)||s.components.length!==1)throw Error("catalog or surface");
 const c=s.components[0];
 if(scenario==="plan"){
  if(!exact(c,["id","component","draftRef"])||c.id!=="root"||c.component!=="ResearchPlan"||c.draftRef!=="draft-1")throw Error("invalid draft");
 }else if(scenario==="compare"){
  if(!exact(c,["id","component","companyRefs","evidenceRefs"])||c.id!=="root"||c.component!=="LeadComparison"||!Array.isArray(c.companyRefs)||!Array.isArray(c.evidenceRefs)||c.companyRefs.length!==2||c.evidenceRefs.length!==2||new Set(c.companyRefs).size!==2)throw Error("invalid comparison");
  for(let i=0;i<2;i++){const record=records.find(r=>r.id===c.companyRefs[i]);if(!record||record.evidence.id!==c.evidenceRefs[i])throw Error("invalid evidence ownership");}
 }else throw Error("unknown scenario");
 return msg;
}

function choose(scenario,surfaceId,mode,raw){
 const fallback=project(scenario);
 if(mode!=="generated")return {mode:"static",reason:mode,view:fallback};
 try{return {mode:"generated",message:validate(raw,scenario,surfaceId),view:fallback};}
 catch{return {mode:"static",reason:"invalid presentation",view:fallback};}
}

function confirm(state,event){
 if(!exact(event,["surfaceId","eventId","action","draftRef","confirmed","candidateLimit"])||event.surfaceId!==state.surfaceId||state.scenario!=="plan"||event.action!=="confirmDraft"||event.draftRef!=="draft-1"||event.confirmed!==true||typeof event.eventId!=="string"||!/^[a-zA-Z0-9-]{1,64}$/.test(event.eventId)||!Number.isInteger(event.candidateLimit)||event.candidateLimit<1||event.candidateLimit>3||state.used||state.seen.includes(event.eventId))return {accepted:false};
 state.seen.push(event.eventId);state.used=true;
 return {accepted:true,draft:{...plan,candidateLimit:event.candidateLimit},researchStarted:false};
}
export {catalog,wire,project,validate,choose,confirm};
