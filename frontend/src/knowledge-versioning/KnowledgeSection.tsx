import {useCallback,useEffect,useRef,useState} from 'react';
import {kinds,approveVersion,listVersions,proposeVersion,type KnowledgePage,type KnowledgeVersionRead} from './api';

const kindLabel = (value:string) => value.split('_').map(w=>w.charAt(0).toUpperCase()+w.slice(1)).join(' ');

interface KindConfig {
  id:string;
  label:string;
  hint:string;
  fields:Array<{key:string;label:string;type:'text'|'number';placeholder:string;help:string}>;
}

const KIND_CONFIG:Record<string,KindConfig> = {
  service_catalog: {
    id:'service_catalog',
    label:'Service Catalog',
    hint:'Service definitions for campaigns',
    fields:[
      {key:'service_id',label:'Service ID',type:'text',placeholder:'e.g. web-modernization',help:'Unique service identifier'},
      {key:'name',label:'Service Name',type:'text',placeholder:'e.g. Website Modernization',help:'Human-readable service name'},
    ]
  },
  exclusion_rules: {
    id:'exclusion_rules',
    label:'Exclusion Rules',
    hint:'Exclusion patterns for campaigns',
    fields:[
      {key:'rule_id',label:'Rule ID',type:'text',placeholder:'e.g. blocked-domain',help:'Unique rule identifier'},
      {key:'pattern',label:'Pattern',type:'text',placeholder:'e.g. *.malicious.com',help:'Glob or regex pattern to exclude'},
      {key:'reason',label:'Reason',type:'text',placeholder:'Reason for exclusion',help:'Why this pattern is excluded'},
    ]
  },
  targeting_rules: {
    id:'targeting_rules',
    label:'Targeting Rules',
    hint:'Targeting criteria for campaigns',
    fields:[
      {key:'sector',label:'Sector',type:'text',placeholder:'e.g. healthcare',help:'Target industry sector'},
    ]
  },
  qualification_rules: {
    id:'qualification_rules',
    label:'Qualification Rules',
    hint:'Qualification scoring rules',
    fields:[
      {key:'rubric_version',label:'Rubric Version',type:'text',placeholder:'e.g. v1',help:'Scoring rubric version'},
      {key:'weight',label:'Weight',type:'number',placeholder:'0-100',help:'Weight value 0 to 100'},
    ]
  }
};

function parseContent(kind:string,content:Record<string,unknown>):Record<string,unknown>{
  if(kind==='service_catalog'){
    const services=Array.isArray(content.services)?content.services:[];
    return {services:services.map(s=>({id:String(s.id||''),name:String(s.name||'')}))};
  }
  if(kind==='exclusion_rules'){
    const rules:Array<{id:string;pattern:string;reason:string}>=[];
    if(Array.isArray(content.rules)){
      for(const item of content.rules){
        rules.push({id:String(item.id||''),pattern:String(item.pattern||''),reason:String(item.reason||'')});
      }
    }
    return {rules};
  }
  if(kind==='targeting_rules'){
    const sectors=Array.isArray(content.sectors)?content.sectors.filter((x:unknown)=>typeof x==='string'):[];
    return {sectors};
  }
  if(kind==='qualification_rules'){
    return {
      rubric_version:typeof content.rubric_version==='string'?content.rubric_version:'',
      weights:typeof content.weights==='object'&&content.weights!==null?content.weights:{}
    };
  }
  return content;
}

function formatContent(kind:string,content:Record<string,unknown>):string{
  if(kind==='service_catalog'){
    const services=Array.isArray(content.services)?content.services:[];
    return services.map(s=>`${s.id||''}: ${s.name||''}`).join('\n')||'No services defined.';
  }
  if(kind==='exclusion_rules'){
    const rules=Array.isArray(content.rules)?content.rules:[];
    return rules.map(r=>`${r.id||''}: ${r.pattern||''} — ${r.reason||''}`).join('\n')||'No exclusion rules defined.';
  }
  if(kind==='targeting_rules'){
    const s=Array.isArray(content.sectors)?content.sectors:[];
    return s.length?s.join('\n'):'No target sectors defined.';
  }
  if(kind==='qualification_rules'){
    const w=typeof content.weights==='object'&&content.weights!==null?content.weights:{};
    const e=Object.entries(w).map(([k,v])=>`${k}: ${typeof v==='number'?v:'—'}`);
    return `${content.rubric_version||'—'}\n${e.join('\n')||'No weights defined.'}`;
  }
  return JSON.stringify(content,null,2);
}

export function KnowledgeSection() {
  const [pages,setPages]=useState<Record<string,KnowledgePage|null>>({});

  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [busy,setBusy]=useState(false);
  const [selectedKind,setSelectedKind]=useState<string>(kinds[0]);
  const [contentSchema,setContentSchema]=useState<string>('');
  const [approveVersionNum,setApproveVersionNum]=useState<number|undefined>(undefined);
  const [approveReason,setApproveReason]=useState<string>('');
  const mutation=useRef<AbortController|null>(null);

  const load=useCallback((signal:AbortSignal)=>Promise.all(kinds.map(kind=>
    listVersions(kind,signal).then(page=>[kind,page] as [string,KnowledgePage])
  )), []);

  useEffect(()=>{
    const controller=new AbortController();
    setLoading(true);setError('');
    load(controller.signal).then(results=>{
      if(controller.signal.aborted)return;
      const next:Record<string,KnowledgePage|null>={};
      results.forEach(([kind,page])=>{next[kind]=page;});
      setPages(next);
      setLoading(false);
    }).catch(()=>{
      if(controller.signal.aborted)return;
      setError('Knowledge versions could not be loaded.');setLoading(false);
    });
    return ()=>controller.abort();
  },[load]);
  useEffect(()=>()=>mutation.current?.abort(),[]);

  const currentVersion=(kind:string)=>pages[kind]?.items.find((v:KnowledgeVersionRead)=>v.approval_status==='approved');
  const pendingVersion=(kind:string)=>pages[kind]?.items.find((v:KnowledgeVersionRead)=>v.approval_status==='pending');

  const config=KIND_CONFIG[selectedKind]||KIND_CONFIG[kinds[0]];
  const current=currentVersion(selectedKind);
  const pending=pendingVersion(selectedKind);

  const currentContent=current?parseContent(selectedKind,current.content):{};
  const [workingContent,setWorkingContent]=useState<Record<string,unknown>>(()=>({...currentContent}));

  useEffect(()=>{
    setWorkingContent(currentContent);
  },[selectedKind,currentContent]);

  async function propose(){
    if(busy||mutation.current)return;
    if(!selectedKind)return;
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');setNotice('');
    try{
      const version=await proposeVersion(selectedKind,workingContent,contentSchema||'knowledge-v1','operator',controller.signal);
      if(controller.signal.aborted)return;
      setPages(previous=>({...previous,[selectedKind]:previous[selectedKind]?{...previous[selectedKind],items:[version,...previous[selectedKind].items.filter((v:KnowledgeVersionRead)=>v.id!==version.id)],total:(previous[selectedKind].total||0)+1}:null}));
      setWorkingContent(workingContent);
      setNotice(`Proposed ${kindLabel(selectedKind)} v${version.version}.`);
    }catch{
      if(!controller.signal.aborted)setError('Version could not be proposed.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }

  async function approve(){
    if(busy||mutation.current||approveVersionNum===undefined)return;
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');setNotice('');
    try{
      const version=await approveVersion(selectedKind,approveVersionNum,'operator',approveReason.trim()||null,controller.signal);
      if(controller.signal.aborted)return;
      setPages(previous=>({...previous,[selectedKind]:previous[selectedKind]?{...previous[selectedKind],items:previous[selectedKind].items.map((v:KnowledgeVersionRead)=>v.version===version.version?version:v)}:null}));
      setApproveVersionNum(undefined);setApproveReason('');
      setNotice(`Approved ${kindLabel(selectedKind)} v${version.version}.`);
    }catch{
      if(!controller.signal.aborted)setError('Version could not be approved.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }

  const activeStyle = {background:'var(--blue)',color:'white',borderColor:'var(--blue)'};
  const inactiveStyle = {background:'transparent',color:'var(--navy)',borderColor:'var(--border)'};

  const proposePanel = current||pending?(
    <div style={{border:'1px solid var(--border)',borderRadius:'6px',padding:'16px',marginBottom:'16px',background:'white'}}>
      <h4 style={{margin:'0 0 12px 0',fontSize:'15px'}}>Propose new version</h4>
      <p>Edit the content below. Ambiguous or unsupported fields will be rejected.</p>
      {config.fields.map(field=>{
        const currentVal=workingContent[field.key];
        return(
          <div key={field.key} style={{marginBottom:'12px'}}>
            <label style={{display:'block',fontWeight:'600',marginBottom:'6px',fontSize:'13px'}}>
              {field.label}
              <span style={{fontSize:'11px',color:'var(--muted)',marginLeft:'6px'}}>{field.key}</span>
            </label>
            {field.type==='text'&&(<input type="text" disabled={busy} value={typeof currentVal==='string'?currentVal:''} onChange={e=>{setWorkingContent({...workingContent,[field.key]:e.target.value});}} placeholder={field.placeholder}/>)}
            {field.type==='number'&&(<input type="number" disabled={busy} value={typeof currentVal==='number'?currentVal:''} onChange={e=>{const w=typeof workingContent.weights==='object'&&workingContent.weights!==null?workingContent.weights as Record<string,unknown>:{};const nw={...w};nw[field.key]=Number(e.target.value)||0;setWorkingContent({...workingContent,weights:nw});}} placeholder="0-100"/>)}
          </div>
        )
      })}
      <div style={{marginTop:'12px'}}>
        <label>Content schema <input type="text" disabled={busy} value={contentSchema} onChange={e=>setContentSchema(e.target.value)} placeholder="knowledge-v1"/></label>
      </div>
      <button disabled={busy||!selectedKind} onClick={propose}>
        {busy?'Proposing…':'Propose version'}
      </button>
      {notice&&<p role="status">{notice}</p>}
    </div>
  ):null;

  return (
    <section aria-label="Knowledge versioning" aria-busy={loading||busy}>
      <h3>Knowledge versioning</h3>
      <p>Versioned service catalog, exclusion and rule definitions. Propose a new version, preview its effect, and approve it. Approved versions are immutable; proposing creates a new pending version.</p>
      {loading&&<p role="status">Loading knowledge versions…</p>}
      {error&&(
        <>
          <p role="alert">{error}</p>
          <button className="secondary" onClick={()=>{setError('');setLoading(true);}}>Retry knowledge versions</button>
        </>
      )}
      {!loading&&(
        <>
          <div style={{display:'flex',gap:'16px',height:'calc(100vh - 200px)',minHeight:'400px'}}>
            <aside style={{flex:'0 0 260px',borderRight:'1px solid var(--border)',padding:'16px',overflowY:'auto',background:'var(--grey)'}}>
              <h4 style={{fontSize:'14px',marginBottom:'12px',textTransform:'uppercase',letterSpacing:'0.06em'}}>Knowledge kinds</h4>
              {kinds.map(kind=>(
                <button
                  key={kind}
                  onClick={()=>{setSelectedKind(kind);}}
                  className={selectedKind===kind?'active-button':'kind-button'}
                  style={selectedKind===kind?activeStyle:inactiveStyle}
                >
                  {kindLabel(kind)}
                </button>
              ))}
            </aside>

            <main style={{flex:1,padding:'24px',overflowY:'auto'}}>
              <div style={{maxWidth:'800px'}}>
                <div style={{display:'flex',justifyContent:'space-between',alignItems:'baseline',marginBottom:'16px'}}>
                  <h2>{kindLabel(selectedKind)}</h2>
                  <span style={{fontSize:'12px',color:'var(--muted)'}}>Knowledge kind · synthetic scope</span>
                </div>

                <div style={{border:'1px solid var(--border)',borderRadius:'6px',padding:'16px',marginBottom:'16px',background:'white'}}>
                  <h4 style={{margin:'0 0 8px 0',fontSize:'15px'}}>Current approved version</h4>
                  {current?(
                    <>
                      <dl style={{marginBottom:'12px'}}>
                        <dt style={{fontSize:'12px',color:'var(--muted)',marginBottom:'2px'}}>Version</dt>
                        <dd style={{margin:'0 0 8px 0',fontWeight:'600'}}>v{current.version}</dd>
                        <dt style={{fontSize:'12px',color:'var(--muted)',marginBottom:'2px'}}>Operator</dt>
                        <dd style={{margin:'0 0 8px 0'}}>{current.operator}</dd>
                        <dt style={{fontSize:'12px',color:'var(--muted)',marginBottom:'2px'}}>Created</dt>
                        <dd style={{margin:'0 0 12px 0'}}>{current.created_at}</dd>
                        <dt style={{fontSize:'12px',color:'var(--muted)',marginBottom:'2px'}}>Digest</dt>
                        <dd style={{margin:'0 0 12px 0',fontSize:'11px',fontFamily:'monospace',whiteSpace:'pre-wrap',wordBreak:'break-all'}}>{current.digest}</dd>
                      </dl>
                      <h4 style={{fontSize:'13px',margin:'0 0 8px 0'}}>Content</h4>
                      <pre style={{background:'#f1f2f2',padding:'12px',borderRadius:'6px',fontSize:'12px',fontFamily:'monospace',whiteSpace:'pre-wrap',maxHeight:'240px',overflow:'auto'}}>{formatContent(selectedKind,current.content)}</pre>
                    </>
                  ):(
                    <>
                      <p style={{color:'var(--muted)'}}>No approved version yet.</p>
                      <button className="secondary" disabled={busy} onClick={()=>{
                        setWorkingContent({});
                        setNotice('');
                      }}>
                        Propose first version
                      </button>
                    </>
                  )}
                </div>

                {pending&&(
                  <div style={{border:'1px solid var(--blue)',borderRadius:'6px',padding:'16px',marginBottom:'16px',background:'var(--grey)'}}>
                    <h3 style={{margin:'0 0 8px 0',fontSize:'15px'}}>Pending version v{pending.version}</h3>
                    <dl style={{marginBottom:'12px'}}>
                      <dt style={{fontSize:'12px',color:'var(--muted)',marginBottom:'2px'}}>Operator</dt>
                      <dd style={{margin:'0 0 8px 0'}}>{pending.operator}</dd>
                      <dt style={{fontSize:'12px',color:'var(--muted)',marginBottom:'2px'}}>Created</dt>
                      <dd style={{margin:'0 0 8px 0'}}>{pending.created_at}</dd>
                    </dl>
                    <h4 style={{fontSize:'13px',margin:'0 0 8px 0'}}>Proposed content</h4>
                    <pre style={{background:'white',padding:'12px',borderRadius:'6px',fontSize:'12px',fontFamily:'monospace',whiteSpace:'pre-wrap',maxHeight:'240px',overflow:'auto',border:'1px solid var(--border)'}}>{formatContent(selectedKind,pending.content)}</pre>
                    <div style={{marginTop:'12px',display:'flex',gap:'8px'}}>
                      <button disabled={busy} onClick={()=>{
                        setApproveVersionNum(pending.version);setApproveReason('');setNotice('');
                      }}>
                        Approve version v{pending.version}
                      </button>
                      <button disabled={busy} onClick={()=>{
                        setWorkingContent(pending.content);setNotice('');
                      }}>
                        Edit as new proposal
                      </button>
                    </div>
                  </div>
                )}

                {!current&&!pending&&(
                  <div style={{border:'1px solid var(--border)',borderRadius:'6px',padding:'16px',background:'white',textAlign:'center'}}>
                    <p style={{color:'var(--muted)',marginBottom:'12px'}}>No versions yet for this knowledge kind.</p>
                    <button className="secondary" disabled={busy} onClick={()=>{
                      setWorkingContent({});
                      setNotice('');
                    }}>
                      Propose first version
                    </button>
                  </div>
                )}

                {proposePanel}
              </div>
            </main>
          </div>

          <div className="evidence profile-source" style={{marginTop:'16px'}}>
            <h4>Approve pending version</h4>
            <p>Approving supersedes the previously approved version for this kind. History is immutable.</p>
            <label>Reason (optional) <input type="text" disabled={busy} value={approveReason} onChange={e=>setApproveReason(e.target.value)} placeholder="Why approve this version?"/></label>
            <button disabled={busy||approveVersionNum===undefined} onClick={approve}>
              {busy?'Approving…':`Approve v${approveVersionNum}`}
            </button>
            {notice&&<p role="status">{notice}</p>}
          </div>
        </>
      )}
    </section>
  );
}
