import {useEffect,useRef,useState} from 'react';
import {loadStatus,mutate,type Status} from './api';
import {ToolbarPopover} from '../ui/ToolbarPopover';

export function ModelControl({onOperations}:{onOperations?:()=>void}){
  const [status,setStatus]=useState<Status|null>(null);
  const [model,setModel]=useState('');
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const request=useRef<AbortController|null>(null);
  useEffect(()=>()=>request.current?.abort(),[]);
  function apply(s:Status){setStatus(s);setModel(s.selected_model??'');}
  async function refresh(){
    if(request.current)return;
    setStatus(null);setModel('');const controller=new AbortController();request.current=controller;setBusy(true);setError('');setNotice('');
    try{const value=await loadStatus(controller.signal);if(!controller.signal.aborted)apply(value);}
    catch{if(!controller.signal.aborted)setError('Unable to load model status. Retry.');}
    finally{if(request.current===controller){request.current=null;setBusy(false);}}
  }
  async function save(){
    if(busy||request.current||!status||!model||!status.models.some(m=>m.model_id===model&&(status.provider==='openai'||m.locality==='reported_local')))return;
    const controller=new AbortController();request.current=controller;setBusy(true);setError('');setNotice('');
    try{const value=await mutate('/model','PUT',{model_id:model},controller.signal);if(!controller.signal.aborted){apply(value);setNotice('Workspace default saved');}}
    catch{if(!controller.signal.aborted)setError('Model not saved. Refresh status and retry.');}
    finally{if(request.current===controller){request.current=null;setBusy(false);}}
  }
  const models=status?.models.filter(m=>status.provider==='openai'||m.locality==='reported_local')??[];
  return <ToolbarPopover label={status?.selected_model??'Model'} icon="cpu" className="discover-model-control" onOpen={()=>void refresh()}>{()=><div className="discover-model-panel" aria-busy={busy}>
    <strong>Workspace default model</strong>
    <p>Live inference unavailable</p>
    {busy&&<p role="status">Loading model status…</p>}
    {error&&<p role="alert">{error} <button className="secondary" type="button" onClick={()=>void refresh()}>Retry</button></p>}
    {status&&<><p>{status.provider==='openai'?'OpenAI':status.provider==='ollama'?'Ollama (local)':'No provider configured'}</p>
    {models.length>0&&<><label htmlFor="discover-model">Discovered model</label><select id="discover-model" value={model} disabled={busy} onChange={e=>setModel(e.target.value)}><option value="">Select a model</option>{models.map(m=><option key={m.model_id} value={m.model_id}>{m.model_id}</option>)}</select>
    <button type="button" disabled={busy||!model||model===status.selected_model||status.configuration_state!=='configured'} onClick={()=>void save()}>Save default</button></>}
    <dl><dt>Quota</dt><dd>Not available</dd></dl></>}
    {notice&&<p role="status">{notice}</p>}
    {onOperations&&<button type="button" className="secondary" onClick={onOperations}>Manage providers in Operations</button>}
  </div>}</ToolbarPopover>;
}
