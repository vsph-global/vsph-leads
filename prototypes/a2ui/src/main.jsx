import React,{Component,useState,useRef,useEffect} from 'react';
import {createRoot} from 'react-dom/client';
import {StaticView} from './views.jsx';
import './style.css';

async function post(path,data){
  const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  if(!response.ok&&response.status!==409)throw Error('Request failed');
  return response.json();
}
class Boundary extends Component{
  state={failed:false};
  static getDerivedStateFromError(){return {failed:true};}
  render(){return this.state.failed?<><p role="status">Renderer failed; conventional view restored.</p>{this.props.fallback}</>:this.props.children;}
}
function App(){
  const [scenario,setScenario]=useState('plan'),[mode,setMode]=useState('disabled');
  const [payload,setPayload]=useState(null),[generated,setGenerated]=useState(null),[error,setError]=useState('');
  const generation=useRef(0),previous=useRef(null);
  useEffect(()=>{
    const turn=++generation.current;let active=true;
    setPayload(null);setGenerated(null);setError('');
    (async()=>{
      try{
        const next=await post('/api/view',{scenario,mode,previous:previous.current});
        if(!active||turn!==generation.current)return;
        previous.current=next.surfaceId;setPayload(next);
        if(next.mode==='generated'){
          try{
            const {prepareGenerated}=await import('./generated.jsx');
            const node=await prepareGenerated(next,limit=>confirm(next.surfaceId,limit));
            if(active&&turn===generation.current)setGenerated(node);
          }catch{if(active&&turn===generation.current)setError('Official renderer unavailable; conventional view restored.');}
        }
      }catch{if(active&&turn===generation.current)setError('Fixture server unavailable. Reopen the experiment.');}
    })();
    return()=>{active=false;};
  },[scenario,mode]);
  async function confirm(surfaceId,candidateLimit){return post('/api/confirm',{surfaceId,eventId:crypto.randomUUID(),action:'confirmDraft',draftRef:'draft-1',confirmed:true,candidateLimit});}
  const fallback=payload?<StaticView key={payload.surfaceId} view={payload.view} onConfirm={n=>confirm(payload.surfaceId,n)}/>:null;
  return <main><header><small>VSPH LEAD INTELLIGENCE · ISOLATED M0</small><h1>Presentation feasibility</h1><p>Synthetic records only. No inference or research execution.</p></header>
    <section className="controls" aria-label="Experiment controls">
      <label>Scenario<select value={scenario} onChange={e=>setScenario(e.target.value)}><option value="plan">Research plan</option><option value="compare">Lead comparison</option></select></label>
      <label>Presentation<select value={mode} onChange={e=>setMode(e.target.value)}>{['disabled','generated','invalid','unsupported','interrupted','generation-failed','stale','assistant-unavailable'].map(m=><option key={m}>{m}</option>)}</select></label>
    </section>
    <p role="status">{error||(!payload?'Preparing fixture…':generated?'Official renderer candidate':payload.mode==='static'?'Conventional fallback: '+payload.reason:'Conventional view while renderer loads')}</p>
    {payload&&<Boundary key={payload.surfaceId} fallback={fallback}>{generated||fallback}</Boundary>}
  </main>;
}
createRoot(document.getElementById('root')).render(<App/>);
