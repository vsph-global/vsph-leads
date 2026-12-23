import { useEffect, useRef, useState } from 'react';
import { loadStatus, mutate, type Mode, type Provider, type Source, type Status } from './api';
import './provider-settings.css';
import {notify,updateToast,dismissToast} from '../ui/ToastHost';

const endpoint = 'http://127.0.0.1:11434';
const providers: Record<Provider, {label:string; example:string}> = {
  groq: {label:'Groq',example:'openai/gpt-oss-20b'},
  gemini: {label:'Google Gemini',example:'gemini-3.5-flash-lite'},
  openai: {label:'OpenAI',example:'gpt-4.1-mini'},
  nvidia: {label:'NVIDIA',example:'Enter a model ID'},
  openrouter: {label:'OpenRouter',example:'Enter a model ID'},
  freeai: {label:'FreeAI',example:'Enter a model ID'},
  kilo: {label:'Kilo Gateway',example:'Enter a model ID'},
  ollama: {label:'Ollama (local)',example:'Select an installed model'},
};
const providerErrors: Record<string,string> = {
  credential_unavailable:'No API key is available. Save your key first.',
  credential_store_unavailable:'The saved key is unavailable. Re-enter the key for this session.',
  authentication_failed:'The provider did not accept your API key. Check or replace it.',
  permission_denied:'Your key does not have access to this model or operation. Check your provider account.',
  model_not_found:'The provider could not find this model. Check the model ID or discover available models.',
  unsupported_operation:'This model does not support the requested operation. Try a different model or tool calling mode.',
  timeout:'The provider did not respond in time. Try the connection test again.',
  rate_limited:'The provider is limiting requests or your quota is exhausted. Wait or check your account limits.',
  service_unavailable:'The provider is temporarily unavailable. Try again later.',
  malformed_response:'The provider returned an unexpected response. Check your model or try again.',
  request_rejected:'The provider rejected the request. Check the model ID and try a different tool calling mode if needed.',
  execution_denied:'This operation is unavailable in the current configuration.',
  local_policy:'Only the configured local Ollama endpoint and installed models are supported.',
  provider_error:'The provider could not complete the request. Check your settings and try again.',
};
function errorMessage(code:string) { return providerErrors[code]??providerErrors.provider_error; }
export function ProviderSettings({onChanged}:{onChanged?:()=>void} = {}) {
  const [status,setStatus] = useState<Status|null>(null);
  const [provider,setProvider] = useState<Provider>('groq');
  const [mode,setMode] = useState<Mode>('native');
  const [key,setKey] = useState('');
  const [model,setModel] = useState('');
  const [busy,setBusy] = useState(true);
  const [error,setError] = useState('');
  const [remember,setRemember] = useState(false);
  const active = useRef<AbortController|null>(null);
  function apply(s: Status) { setStatus(s); setModel(s.selected_model ?? ''); setMode(s.tool_mode); }
  useEffect(()=>{
    const controller = new AbortController(); active.current = controller;
    loadStatus(controller.signal).then(s=>{ if (!controller.signal.aborted) {
      apply(s); setProvider(s.provider ?? 'groq'); setMode(s.tool_mode);
      setRemember(s.credential_store_supported && s.credential_source!=='session');
    } }).catch(()=>{if(!controller.signal.aborted)setError('Unable to read provider settings.');}).finally(()=>{if(!controller.signal.aborted)setBusy(false);});
    return ()=>{active.current?.abort();};
  },[]);
  type Step = [Parameters<typeof mutate>[0], 'PUT'|'POST', Record<string,unknown>];
  async function perform(steps:Step[], keyAttempt = false) {
    if (busy) return;
    const controller = new AbortController(); active.current = controller; setBusy(true); setError('');
    const modelStep=steps.find(([path])=>path==='/model');
    const notice=keyAttempt?notify({title:'Saving API key',tone:'pending'}):modelStep?notify({title:'Saving model',tone:'pending'}):null;
    let result:Status|null=null;
    try {
      for (const [path,method,body] of steps) {
        result = await mutate(path,method,body,controller.signal);
        if(controller.signal.aborted) return;
        apply(result);
        if(path==='/activate')setRemember(result.credential_store_supported&&result.credential_source!=='session');
        onChanged?.();
      }
      if(notice&&result){
        const success=result.provider===provider&&(keyAttempt?result.credential_status==='present':result.selected_model===modelStep?.[2].model_id);
        if(success)updateToast(notice,{title:keyAttempt?'API key saved':'Model saved',detail:keyAttempt?'Stored locally; no connection test was run.':'You can run research or test the connection.',tone:'success',
          ...(keyAttempt&&!result.selected_model?{action:{label:'Choose model',run:()=>document.getElementById('provider-model')?.focus()}}:{})});
        else {
          updateToast(notice,{title:keyAttempt?'Key not saved':'Model not saved',tone:'error'});
          setError('The change was not confirmed. Review the provider settings and try again.');
        }
      }
    } catch {
      if(!controller.signal.aborted) {
        if(notice)updateToast(notice,{title:keyAttempt?'Key not saved':'Model not saved',tone:'error'});
        setError(keyAttempt?'Could not save the API key. Check your key and try again.':'Operation failed. Check the provider and try again.');
        if(keyAttempt&&remember) {setRemember(false);setError('Could not remember the key on this device. You can paste it again to save for this session instead.');}
      }
    } finally { if(controller.signal.aborted){if(notice)dismissToast(notice);}else setBusy(false); }
  }
  const action = (...step:Step) => perform([step]);
  const cloud=provider!=='ollama';
  const saved = status?.provider === provider;
  const profile = status?.saved_providers.find(p=>p.provider===provider);
  const keyPresent = profile?.credential_status==='present';
  const configured = saved && status?.configuration_state==='configured';
  const usable = saved?(status?.models.filter(m=>cloud||m.locality==='reported_local') ?? []):[];
  const preflight = saved?status?.preflight:null;
  const metadataSupported = !['freeai','kilo'].includes(provider);
  const sessionOnly = !remember || !status?.credential_store_supported;
  function saveKey() {
    const secret=key;setKey('');
    const source:Source = sessionOnly?'session':'store';
    const steps:Step[]=[];
    if(!saved&&profile?.credential_source===source) steps.push(['/activate','POST',{provider}]);
    else if(!saved||status?.credential_source!==source) steps.push(['','PUT',{provider,credential_source:source,tool_mode:mode}]);
    steps.push(['/credential','PUT',{key:secret}]);
    void perform(steps,true);
  }
  const statusText=busy?'Working…':!saved?(profile?'Select Use saved provider to switch to this configuration.':cloud?'Choose a provider and save your API key.':'Connect to Ollama to choose an installed model.'):
    configured?(status?.selected_model?'Provider and model saved. Ready to run research.':'Choose a model to start research.'):
      'Enter your API key to connect this provider.';
  function chooseProvider(next:Provider) {
    const selected=status?.saved_providers.find(p=>p.provider===next);
    setProvider(next);setKey('');setError('');
    setRemember(Boolean(status?.credential_store_supported&&selected?.credential_source!=='session'));
    setMode(selected?.tool_mode??'native');setModel(selected?.selected_model??'');
  }
  function optionLabel(id:Provider,label:string) {
    const p=status?.saved_providers.find(item=>item.provider===id);
    return label+(id===status?.provider?' · Active':!p?'':p.credential_status==='present'||id==='ollama'?' · Saved':' · Key required');
  }
  return <section className="provider-settings" aria-labelledby="provider-heading" aria-busy={busy}>
    <header><h2 id="provider-heading">Model provider settings</h2><p>Choose the provider and model you want to use for live research.</p></header>
    <p className="provider-current"><strong>Active provider:</strong> {!status?'Loading…':status.provider?providers[status.provider].label:'None'}{status?.selected_model?` · ${status.selected_model}`:''}</p>
    <p role="status">{statusText}</p>
    {error && <p role="alert">{error}</p>}
    {saved&&status?.error_code&&<p role="alert">{status.last_preflight?'Connection test failed. ':'Provider operation failed. '}{errorMessage(status.error_code)}</p>}
    <div className="provider-columns"><div className="provider-panel"><h3>Provider</h3>
      <form onSubmit={e=>{e.preventDefault();if(cloud)saveKey();else if(!saved&&profile)void action('/activate','POST',{provider});else void action('','PUT',{provider,endpoint,tool_mode:mode});}}>
        <label htmlFor="provider-family">Provider</label><select id="provider-family" value={provider} disabled={busy} onChange={e=>chooseProvider(e.target.value as Provider)}>{Object.entries(providers).map(([id,item])=><option key={id} value={id}>{optionLabel(id as Provider,item.label)}</option>)}</select>
        {!saved&&profile&&<div className="saved-provider"><p>{profile.selected_model??'No model selected'}{profile.tool_mode==='json'?' · JSON actions':' · Native tools'}{cloud&&!keyPresent?' · Key required':''}</p><button type="button" disabled={busy} onClick={()=>void action('/activate','POST',{provider})}>Use saved provider</button></div>}
        {cloud? <>
          {keyPresent&&(profile?.credential_source==='environment'?<p>A key is already managed outside the app. To manage it here, paste and save a new key.</p>:<p><strong>API key saved.</strong> {profile?.credential_source==='session'?'Available for this session.':'Remembered on this device.'}</p>)}
          {profile&&!keyPresent&&<p>{profile.credential_status==='unavailable'?'The saved key is unavailable. Paste a new key or choose another provider.':profile.credential_source==='session'?'Session key is not available. Paste it again to use this provider.':'No saved key is available. Paste your API key.'}</p>}
          <label htmlFor="provider-secret">API key</label><input id="provider-secret" type="password" autoComplete="off" value={key} onChange={e=>setKey(e.target.value)} disabled={busy} required maxLength={2048} placeholder={keyPresent?'Enter a new key to replace it':'Paste your API key'}/>
          {status?.credential_store_supported&&<label className="provider-remember"><input type="checkbox" checked={remember} onChange={e=>setRemember(e.target.checked)} disabled={busy}/>Remember key on this device</label>}
          <p>{sessionOnly?'Your new key stays in this session only. Re-enter it after restarting the app.':'Your new key will be kept in secure device storage.'} It is never shown again.</p>
          <button type="submit" disabled={busy||!key.trim()}>Save API key</button>
          {saved&&keyPresent&&status?.credential_source!=='environment'&&<button className="secondary" type="button" disabled={busy} onClick={()=>{setKey('');void action('/credential/remove','POST',{confirmed:true});}}>Remove key</button>}
          <p>Live research sends search terms and relevant public evidence to your provider. Its charges and limits may apply.</p>
        </>:<><p>Run Ollama at <code>{endpoint}</code>. Only installed local models are available.</p>{!profile&&<button disabled={busy} type="submit">Connect Ollama</button>}</>}
      </form>
      {saved&&<button className="secondary" disabled={busy} onClick={()=>{setKey('');void action('/clear','POST',{confirmed:true});}}>Disconnect provider</button>}
    </div><div className="provider-panel"><h3>Model</h3>
      {metadataSupported ? <button disabled={busy||!configured||!status?.metadata_requests_authorized} onClick={()=>void action('/discover','POST',{confirmed:true})}>Discover models</button> : <p>Enter the model ID from your provider account below.</p>}
      <form onSubmit={e=>{e.preventDefault();void action('/model','PUT',{model_id:model.trim()});}}>
        <label htmlFor="provider-model">{cloud?'Model ID':'Discovered model'}</label>
        {cloud?<><input id="provider-model" list="provider-models" value={model} disabled={busy||!configured} onChange={e=>setModel(e.target.value)} required maxLength={200} placeholder={providers[provider].example}/><datalist id="provider-models">{usable.map(m=><option key={m.model_id} value={m.model_id}/>)}</datalist></>:<select id="provider-model" value={model} disabled={busy||!configured||!usable.length} onChange={e=>setModel(e.target.value)}><option value="">Select a model</option>{usable.map(m=><option key={m.model_id} value={m.model_id}>{m.model_id}</option>)}</select>}
        <button type="submit" disabled={busy||!configured||!model.trim()}>Save model</button></form>
      <button className="secondary" disabled={busy||!configured||!status?.selected_model} onClick={()=>void action('/preflight','POST',{confirmed:true})}>Test connection</button>
      <p>Optional. Makes one small model request.</p>
      {preflight&&<p>{preflight.tool_calling.status==='supported'?'Connection test passed.':preflight.tool_calling.error?`Tool calling was not confirmed. ${errorMessage(preflight.tool_calling.error)}`:'Tool calling was not confirmed. Check your model or try the connection test again.'}</p>}
      <details className="provider-advanced"><summary>Advanced</summary>
        <form onSubmit={e=>{e.preventDefault();if(saved)void action('','PUT',cloud?{provider,credential_source:status?.credential_source,tool_mode:mode}:{provider,endpoint,tool_mode:mode});}}>
          <label htmlFor="provider-tool-mode">Tool calling</label><select id="provider-tool-mode" value={mode} disabled={busy||!saved} onChange={e=>setMode(e.target.value as Mode)}><option value="native">Native tools</option><option value="json">JSON actions (for models without native tools)</option></select>
          <button type="submit" disabled={busy||!saved||mode===status?.tool_mode}>Save tool calling</button>
        </form>
        {saved&&status?.error_code&&<p>Last operation: {status.error_code.replaceAll('_',' ')}</p>}
        {saved&&status?.last_discovery&&<p>Last model discovery: {status.last_discovery} ({status.discovery_evidence})</p>}
        {saved&&status?.last_preflight&&<p>Last connection test: {status.last_preflight}</p>}
        {preflight&&<dl><div><dt>Tool calling</dt><dd>{preflight.tool_calling.status} · {preflight.tool_calling.basis} · {preflight.tool_calling.evidence??'no evidence'}</dd></div></dl>}
      </details>
    </div></div>
  </section>;
}
