import { useEffect, useRef, useState } from 'react';
import { loadStatus, mutate, type Provider, type Source, type Status } from './api';
import './provider-settings.css';

const endpoint = 'http://127.0.0.1:11434';
export function ProviderSettings() {
  const [status,setStatus] = useState<Status|null>(null);
  const [provider,setProvider] = useState<Provider>('openai');
  const [source,setSource] = useState<Source>('environment');
  const [local,setLocal] = useState(endpoint);
  const [key,setKey] = useState('');
  const [model,setModel] = useState('');
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const active = useRef<AbortController|null>(null);
  function apply(s: Status) { setStatus(s); setModel(s.selected_model ?? ''); }
  useEffect(()=>{
    const controller = new AbortController(); active.current = controller; setBusy(true);
    loadStatus(controller.signal).then(s=>{ if (!controller.signal.aborted) {apply(s); setProvider(s.provider ?? 'openai'); setSource(s.credential_source ?? 'environment'); setLocal(s.endpoint ?? endpoint);} }).catch(()=>{if(!controller.signal.aborted)setError('Unable to read provider settings.');}).finally(()=>{if(!controller.signal.aborted)setBusy(false);});
    return ()=>{active.current?.abort();};
  },[]);
  async function action(path: Parameters<typeof mutate>[0], method: 'PUT'|'POST', body: Record<string,unknown>) {
    if (busy) return;
    const controller = new AbortController(); active.current = controller; setBusy(true); setError('');
    try { const result = await mutate(path,method,body,controller.signal); if(!controller.signal.aborted) apply(result); }
    catch { if(!controller.signal.aborted) {setError('Operation failed. Check authorization, configuration, or credential storage.'); try {const current=await loadStatus(controller.signal); if(!controller.signal.aborted)apply(current);} catch { /* keep previous status */ } } }
    finally { if(!controller.signal.aborted)setBusy(false); }
  }
  const saved = status?.provider === provider && (provider==='openai' ? status.credential_source===source : status.endpoint===local);
  const usable = status?.models.filter(m=>status.provider==='openai'||m.locality==='reported_local') ?? [];
  const preflight = status?.preflight;
  return <section className="provider-settings" aria-labelledby="provider-heading" aria-busy={busy}>
    <header><h2 id="provider-heading">Model provider settings</h2><p>Configure one provider. Saving or selecting never starts inference.</p></header>
    <p role="status">{busy ? 'Working…' : status ? `Configuration: ${status.configuration_state.replaceAll('_',' ')}. Discovery: ${status.discovery_status.replaceAll('_',' ')}.` : 'No status available.'}</p>
    {error && <p role="alert">{error}</p>}{status?.error_code && <p role="alert">Last operation: {status.error_code.replaceAll('_',' ')}</p>}
    <div className="provider-columns"><div className="provider-panel"><h3>1. Configuration</h3>
      <form onSubmit={e=>{e.preventDefault();setKey('');void action('','PUT',provider==='openai'?{provider,credential_source:source}:{provider,endpoint:local});}}>
        <label htmlFor="provider-family">Provider</label><select id="provider-family" value={provider} disabled={busy} onChange={e=>{setProvider(e.target.value as Provider);setKey('');}}><option value="openai">OpenAI (BYOK)</option><option value="ollama">Ollama (local)</option></select>
        {provider==='openai'? <><p>API usage is billed separately from ChatGPT. Future authorized inference sends data to OpenAI.</p><label htmlFor="provider-source">Credential source</label><select id="provider-source" value={source} disabled={busy} onChange={e=>{setSource(e.target.value as Source);setKey('');}}><option value="environment">OPENAI_API_KEY environment variable</option><option value="store">Windows credential store</option></select></>:<><p>Install and manage Ollama separately. Only the literal loopback endpoint is supported; installed models do not prove offline execution.</p><label htmlFor="provider-endpoint">Local endpoint</label><input id="provider-endpoint" value={local} disabled={busy} onChange={e=>setLocal(e.target.value)} required maxLength={256}/></>}
        <button disabled={busy} type="submit">Save configuration</button>
      </form>
      {saved && provider==='openai' && <><p>Credential: {status?.credential_status}. No key is returned.</p>{source==='store' && <form onSubmit={e=>{e.preventDefault();if(status?.credential_status==='present'&&!window.confirm('Replace stored OpenAI credential?'))return;const secret=key;setKey('');void action('/credential','PUT',{key:secret});}}><label htmlFor="provider-secret">New API key</label><input id="provider-secret" type="password" autoComplete="new-password" value={key} onChange={e=>setKey(e.target.value)} disabled={busy} required maxLength={2048}/><button type="submit" disabled={busy||!key}>Save or replace key</button><button className="secondary" type="button" disabled={busy} onClick={()=>{setKey('');if(window.confirm('Remove the stored credential?'))void action('/credential/remove','POST',{confirmed:true});}}>Remove stored key</button></form>}</>}
      <button className="secondary" disabled={busy||!status?.provider} onClick={()=>{setKey('');if(window.confirm('Clear provider configuration? Stored key is not removed.'))void action('/clear','POST',{confirmed:true});}}>Clear configuration</button>
    </div><div className="provider-panel"><h3>2. Models and capabilities</h3>
      <p>{status?.metadata_requests_authorized?'Explicit model discovery is enabled.':'Model discovery is disabled under restricted M0.'} Live inference is disabled; no paid calls are authorized.</p>
      <button disabled={busy||!saved||status?.configuration_state!=='configured'||!status.metadata_requests_authorized} onClick={()=>void action('/discover','POST',{confirmed:true})}>Discover models</button>
      {status?.last_discovery&&<p>Last discovery: {status.last_discovery} ({status.discovery_evidence})</p>}
      {status?.models.some(m=>m.locality==='remote'||m.locality==='unknown')&&<p>Cloud-backed or unverified models cannot be selected.</p>}
      <form onSubmit={e=>{e.preventDefault();void action('/model','PUT',{model_id:model});}}><label htmlFor="provider-model">Discovered model</label><select id="provider-model" value={model} disabled={busy||!saved||!usable.length} onChange={e=>setModel(e.target.value)}><option value="">Select a model</option>{usable.map(m=><option key={m.model_id} value={m.model_id}>{m.model_id}</option>)}</select><button type="submit" disabled={busy||!saved||!model}>Save model</button></form>
      <button className="secondary" disabled={busy||!saved||!status?.selected_model||!status.metadata_requests_authorized} onClick={()=>{if(window.confirm('Request bounded preflight? Live inference remains disabled.'))void action('/preflight','POST',{confirmed:true});}}>Request preflight</button>
      <p>Execution readiness: not authorized. Model availability: {status?.model_available===true?'listed':status?.model_available===false?'not listed':'unknown'}.</p>
      {status?.last_preflight&&<p>Last preflight: {status.last_preflight}</p>}
      <dl>{(['structured_output','tool_calling','vision'] as const).map(name=><div key={name}><dt>{name.replaceAll('_',' ')}</dt><dd>{preflight ? `${preflight[name].status} · ${preflight[name].basis} · ${preflight[name].evidence??'no evidence'}` : 'Unknown — not tested'}</dd></div>)}<dt>Reported context</dt><dd>{preflight?.context_tokens??'Unknown'} {preflight?.context_evidence??''}</dd></dl>
    </div></div>
  </section>;
}
