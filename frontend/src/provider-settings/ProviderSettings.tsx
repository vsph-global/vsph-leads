import { useEffect, useRef, useState } from 'react';
import { loadStatus, mutate, type Mode, type Provider, type Source, type Status } from './api';
import './provider-settings.css';

const endpoint = 'http://127.0.0.1:11434';
const providers: Record<Provider, {label:string; env:string; example:string}> = {
  groq: {label:'Groq',env:'GROQ_API_KEY',example:'openai/gpt-oss-20b'},
  gemini: {label:'Google Gemini',env:'GEMINI_API_KEY',example:'gemini-3.5-flash-lite'},
  openai: {label:'OpenAI',env:'OPENAI_API_KEY',example:'gpt-4.1-mini'},
  nvidia: {label:'NVIDIA',env:'NVIDIA_API_KEY',example:'Enter a model ID'},
  openrouter: {label:'OpenRouter',env:'OPEN_ROUTER_API_KEY',example:'Enter a model ID'},
  freeai: {label:'FreeAI',env:'FREEAI_API_KEY',example:'Enter a model ID'},
  kilo: {label:'Kilo Gateway',env:'KILO_API_KEY',example:'Enter a model ID'},
  ollama: {label:'Ollama (local)',env:'',example:'Select an installed model'},
};
const readable = (value: string) => value.replaceAll('_',' ');
export function ProviderSettings({onChanged}:{onChanged?:()=>void} = {}) {
  const [status,setStatus] = useState<Status|null>(null);
  const [provider,setProvider] = useState<Provider>('groq');
  const [source,setSource] = useState<Source>('session');
  const [mode,setMode] = useState<Mode>('native');
  const [local,setLocal] = useState(endpoint);
  const [key,setKey] = useState('');
  const [model,setModel] = useState('');
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const active = useRef<AbortController|null>(null);
  function apply(s: Status) { setStatus(s); setModel(s.selected_model ?? ''); }
  useEffect(()=>{
    const controller = new AbortController(); active.current = controller; setBusy(true);
    loadStatus(controller.signal).then(s=>{ if (!controller.signal.aborted) {
      apply(s); setProvider(s.provider ?? 'groq'); setSource(s.credential_source ?? (s.credential_store_supported?'store':'session'));
      setLocal(s.endpoint ?? endpoint); setMode(s.tool_mode);
    } }).catch(()=>{if(!controller.signal.aborted)setError('Unable to read provider settings.');}).finally(()=>{if(!controller.signal.aborted)setBusy(false);});
    return ()=>{active.current?.abort();};
  },[]);
  async function action(path: Parameters<typeof mutate>[0], method: 'PUT'|'POST', body: Record<string,unknown>) {
    if (busy) return;
    const controller = new AbortController(); active.current = controller; setBusy(true); setError('');
    try { const result = await mutate(path,method,body,controller.signal); if(!controller.signal.aborted) {apply(result);onChanged?.();} }
    catch { if(!controller.signal.aborted) setError('Operation failed. Check the provider configuration and try again.'); }
    finally { if(!controller.signal.aborted)setBusy(false); }
  }
  const cloud=provider!=='ollama';
  const saved = status?.provider === provider && status.tool_mode===mode && (cloud ? status.credential_source===source : status.endpoint===local);
  const usable = status?.models.filter(m=>status.provider!=='ollama'||m.locality==='reported_local') ?? [];
  const preflight = status?.preflight;
  const metadataSupported = !['freeai','kilo'].includes(provider);
  return <section className="provider-settings" aria-labelledby="provider-heading" aria-busy={busy}>
    <header><h2 id="provider-heading">Model provider settings</h2><p>Choose a provider and model for live research. Your key stays on this local server.</p></header>
    <p role="status">{busy ? 'Working…' : status?.execution_eligible ? 'Ready to run research. Connection test is optional.' : status ? `Configuration: ${readable(status.configuration_state)}. Discovery: ${readable(status.discovery_status)}.` : 'No status available.'}</p>
    {error && <p role="alert">{error}</p>}{status?.error_code && <p role="alert">Last operation: {readable(status.error_code)}{status.error_code==='unsupported_operation'?' — enter a model ID instead.':''}</p>}
    <div className="provider-columns"><div className="provider-panel"><h3>Provider and credential</h3>
      <form onSubmit={e=>{e.preventDefault();setKey('');void action('','PUT',cloud?{provider,credential_source:source,tool_mode:mode}:{provider,endpoint:local,tool_mode:mode});}}>
        <label htmlFor="provider-family">Provider</label><select id="provider-family" value={provider} disabled={busy} onChange={e=>{setProvider(e.target.value as Provider);setKey('');}}>{Object.entries(providers).map(([id,item])=><option key={id} value={id}>{item.label}</option>)}</select>
        {cloud? <><p>Search terms and relevant public source evidence are sent to the selected provider when you run research. Provider charges and quotas may apply.</p><label htmlFor="provider-source">Credential source</label><select id="provider-source" value={source} disabled={busy} onChange={e=>{setSource(e.target.value as Source);setKey('');}}>
          <option value="session">Enter key for this session</option><option value="environment">{providers[provider].env} (.env or environment)</option>{(status?.credential_store_supported||source==='store')&&<option value="store">Windows Credential Manager</option>}
        </select></>:<><p>Ollama must be running locally. No cloud-backed model is selected automatically.</p><label htmlFor="provider-endpoint">Local endpoint</label><input id="provider-endpoint" value={local} disabled={busy} onChange={e=>setLocal(e.target.value)} required maxLength={256}/></>}
        <label htmlFor="provider-tool-mode">Tool calling</label><select id="provider-tool-mode" value={mode} disabled={busy} onChange={e=>setMode(e.target.value as Mode)}><option value="native">Native tools</option><option value="json">JSON actions (for models without native tools)</option></select>
        <button disabled={busy} type="submit">Save configuration</button>
      </form>
      {saved && cloud && <><p>Credential: {status?.credential_status}. No key is returned.</p>{source!=='environment' && <form onSubmit={e=>{e.preventDefault();const secret=key;setKey('');void action('/credential','PUT',{key:secret});}}><label htmlFor="provider-secret">New API key</label><input id="provider-secret" type="password" autoComplete="new-password" value={key} onChange={e=>setKey(e.target.value)} disabled={busy} required maxLength={2048}/><button type="submit" disabled={busy||!key}>Save or replace key</button><button className="secondary" type="button" disabled={busy||status?.credential_status!=='present'} onClick={()=>{setKey('');void action('/credential/remove','POST',{confirmed:true});}}>Remove stored key</button></form>}</>}
      <button className="secondary" disabled={busy||!status?.provider} onClick={()=>{setKey('');void action('/clear','POST',{confirmed:true});}}>Clear configuration</button>
    </div><div className="provider-panel"><h3>Models and capabilities</h3>
      {metadataSupported ? <button disabled={busy||!saved||status?.configuration_state!=='configured'||!status.metadata_requests_authorized} onClick={()=>void action('/discover','POST',{confirmed:true})}>Discover models</button> : <p>Enter the model ID from your provider account below.</p>}
      {status?.last_discovery&&<p>Last discovery: {status.last_discovery} ({status.discovery_evidence})</p>}
      {!cloud&&status?.models.some(m=>m.locality==='remote'||m.locality==='unknown')&&<p>Cloud-backed or unverified models cannot be selected as local.</p>}
      <form onSubmit={e=>{e.preventDefault();void action('/model','PUT',{model_id:model.trim()});}}>
        <label htmlFor="provider-model">{cloud?'Model ID':'Discovered model'}</label>
        {cloud?<><input id="provider-model" list="provider-models" value={model} disabled={busy||!saved} onChange={e=>setModel(e.target.value)} required maxLength={200} placeholder={providers[provider].example}/><datalist id="provider-models">{usable.map(m=><option key={m.model_id} value={m.model_id}/>)}</datalist></>:<select id="provider-model" value={model} disabled={busy||!saved||!usable.length} onChange={e=>setModel(e.target.value)}><option value="">Select a model</option>{usable.map(m=><option key={m.model_id} value={m.model_id}>{m.model_id}</option>)}</select>}
        <button type="submit" disabled={busy||!saved||!model.trim()}>Save model</button></form>
      <button className="secondary" disabled={busy||!saved||!status?.selected_model||status.configuration_state!=='configured'} onClick={()=>void action('/preflight','POST',{confirmed:true})}>Test connection</button>
      <p>A connection test makes one small synthetic model request. You can also start research without testing first.</p>
      {status?.last_preflight&&<p>Last connection test: {status.last_preflight}</p>}
      {preflight&&<dl><div><dt>Tool calling</dt><dd>{preflight.tool_calling.status} · {preflight.tool_calling.basis} · {preflight.tool_calling.evidence??'no evidence'}</dd></div></dl>}
    </div></div>
  </section>;
}
