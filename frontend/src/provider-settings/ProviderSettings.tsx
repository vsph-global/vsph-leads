import { useEffect, useRef, useState, useMemo } from 'react';
import { loadStatus, mutate, SettingsError, type Mode, type Provider, type Source, type Status } from './api';
import './provider-settings.css';
import {EXAMPLE_PROVIDER} from './preview';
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
  invalid_model_id:'Enter the exact model ID from the provider’s catalog.',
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
export function ProviderSettings({onChanged,preview=false}:{onChanged?:()=>void;preview?:boolean} = {}) {
  const [status,setStatus] = useState<Status|null>(preview?EXAMPLE_PROVIDER:null);
  const [provider,setProvider] = useState<Provider>(preview?'openrouter':'groq');
  const [mode,setMode] = useState<Mode>('native');
  const [key,setKey] = useState('');
  const [replaceKey,setReplaceKey] = useState(false);
  const [editing,setEditing] = useState(false);
  const [manualModel,setManualModel] = useState(false);
  const [modelSearch,setModelSearch] = useState('');
  const [model,setModel] = useState(preview?EXAMPLE_PROVIDER.selected_model??'':'');
  const [busy,setBusy] = useState(!preview);
  const [error,setError] = useState('');
  const [remember,setRemember] = useState(preview);
  const active = useRef<AbortController|null>(null);
  function apply(s: Status) { setStatus(s); setModel(s.selected_model ?? ''); setMode(s.tool_mode); }
  function resetModelPicker(s:Status) {
    setModelSearch('');
    setManualModel(Boolean(s.selected_model&&!s.models.some(m=>m.model_id===s.selected_model)));
  }
  useEffect(()=>{
    if(preview)return;
    const controller = new AbortController(); active.current = controller;
    loadStatus(controller.signal).then(s=>{ if (!controller.signal.aborted) {
      apply(s); resetModelPicker(s); setProvider(s.provider ?? 'groq'); setMode(s.tool_mode);
      setRemember(s.credential_store_supported && s.credential_source!=='session');
    } }).catch(()=>{if(!controller.signal.aborted)setError('Unable to read provider settings.');}).finally(()=>{if(!controller.signal.aborted)setBusy(false);});
    return ()=>{active.current?.abort();};
  },[preview]);
  type Step = [Parameters<typeof mutate>[0], 'PUT'|'POST', Record<string,unknown>];
  async function perform(steps:Step[], keyAttempt = false) {
    if (preview||busy) return;
    const controller = new AbortController(); active.current = controller; setBusy(true); setError('');
    const modelStep=steps.find(([path])=>path==='/model');
    const notice=keyAttempt?notify({title:'Saving API key',tone:'pending'}):modelStep?notify({title:'Saving model',tone:'pending'}):null;
    let result:Status|null=null;
    try {
      for (const [path,method,body] of steps) {
        result = await mutate(path,method,body,controller.signal);
        if(controller.signal.aborted) return;
        apply(result);
        if(path==='/activate'){setRemember(result.credential_store_supported&&result.credential_source!=='session');setReplaceKey(false);}
        if(path==='/activate'||path==='/discover'||path==='/clear'||path==='/credential')resetModelPicker(result);
        onChanged?.();
      }
      if(notice&&result){
        const success=result.provider===provider&&(keyAttempt?result.credential_status==='present':result.selected_model===modelStep?.[2].model_id);
        if(success){if(keyAttempt)setReplaceKey(false);if(modelStep&&!complete&&result.selected_model){setEditing(false);requestAnimationFrame(()=>document.getElementById('provider-edit')?.focus());}updateToast(notice,{title:keyAttempt?'API key saved':'Model saved',detail:keyAttempt?'Stored locally; no connection test was run.':'Saved; test the connection when needed.',tone:'success',
          ...(keyAttempt&&!result.selected_model?{action:{label:'Choose model',run:()=>document.getElementById('provider-model')?.focus()}}:{})});}
        else {
          updateToast(notice,{title:keyAttempt?'Key not saved':'Model not saved',tone:'error'});
          setError('The change was not confirmed. Review the provider settings and try again.');
        }
      }
    } catch (failure) {
      if(!controller.signal.aborted) {
        if(notice)updateToast(notice,{title:keyAttempt?'Key not saved':'Model not saved',tone:'error'});
        setError(failure instanceof SettingsError&&failure.code!=='provider_error'?errorMessage(failure.code):keyAttempt?'Could not save the API key. Check your key and try again.':'Operation failed. Check the provider and try again.');
        if(keyAttempt&&remember&&failure instanceof SettingsError&&failure.code==='credential_store_unavailable') {setRemember(false);setError('Could not remember the key on this device. You can paste it again to save for this session instead.');}
      }
    } finally { if(controller.signal.aborted){if(notice)dismissToast(notice);}else setBusy(false); }
  }
  const action = (...step:Step) => perform([step]);
  const cloud=provider!=='ollama';
  const saved = status?.provider === provider;
  const profile = status?.saved_providers.find(p=>p.provider===provider);
  const keyPresent = profile?.credential_status==='present';
  const configured = saved && status?.configuration_state==='configured';
  const complete = Boolean(status?.provider&&status.selected_model&&status.configuration_state==='configured');
  const showEdit = editing||!complete;
  const usable = useMemo(()=>saved?(status?.models.filter(m=>cloud||m.locality==='reported_local') ?? []):[],[saved,cloud,status?.models]);
  const catalogMode = !cloud||(!manualModel&&usable.length>0);
  const filteredModels = useMemo(()=>usable.filter(m=>m.model_id===model||m.model_id.toLowerCase().includes(modelSearch.trim().toLowerCase())),[usable,model,modelSearch]);
  const exactAlias = provider==='openrouter'&&!model.startsWith('~')&&model?usable.find(m=>m.model_id===`~${model.trim()}`)?.model_id:undefined;
  const preflight = saved?status?.preflight:null;
  const metadataSupported = !['freeai','kilo'].includes(provider);
  const sessionOnly = !remember || !status?.credential_store_supported;
  function saveKey() {
    if(preview||!key.trim()||busy)return;
    setEditing(true);const secret=key;setKey('');
    const source:Source = sessionOnly?'session':'store';
    const steps:Step[]=[];
    if(!saved&&profile?.credential_source===source) steps.push(['/activate','POST',{provider}]);
    else if(!saved||status?.credential_source!==source) steps.push(['','PUT',{provider,credential_source:source,tool_mode:mode}]);
    steps.push(['/credential','PUT',{key:secret}]);
    void perform(steps,true);
  }
  const statusText=preview?'Read-only example. No API key is stored and no model request is made.':busy?'Working…':saved&&status?.error_code?null:!saved?(profile?'Select Use saved provider to switch to this configuration.':cloud?'Choose a provider and save your API key.':'Connect to Ollama to choose an installed model.'):
    configured?(status?.selected_model?(preflight?.tool_calling.status==='supported'?'Connection test passed.':status.last_preflight?(preflight?.tool_calling.error?`Tool calling was not confirmed. ${errorMessage(preflight.tool_calling.error)}`:'Connection not confirmed. Try the connection test again.'):'Connection not tested.'):'Choose a model to start research.'):
      'Enter your API key to connect this provider.';
  function openEditor(){setEditing(true);requestAnimationFrame(()=>document.getElementById('provider-family')?.focus());}
  function closeEditor(){
    if(!status||!complete||busy)return;
    setProvider(status.provider??'groq');setKey('');setError('');setReplaceKey(false);apply(status);resetModelPicker(status);
    setRemember(status.credential_store_supported&&status.credential_source!=='session');setEditing(false);
    requestAnimationFrame(()=>document.getElementById('provider-edit')?.focus());
  }
  function chooseProvider(next:Provider) {
    const selected=status?.saved_providers.find(p=>p.provider===next);
    setEditing(true);setProvider(next);setKey('');setError('');setReplaceKey(false);setModelSearch('');setManualModel(Boolean(selected?.selected_model&&!status?.models.some(m=>m.model_id===selected.selected_model)));
    setRemember(Boolean(status?.credential_store_supported&&selected?.credential_source!=='session'));
    setMode(selected?.tool_mode??'native');setModel(selected?.selected_model??'');
  }
  function optionLabel(id:Provider,label:string) {
    const p=status?.saved_providers.find(item=>item.provider===id);
    return label+(id===status?.provider?' · Active':!p?'':p.credential_status==='present'||id==='ollama'?' · Saved':' · Key required');
  }
  return <section className="provider-settings" aria-labelledby="provider-heading" aria-busy={busy}>
    <header className="provider-heading"><h2 id="provider-heading">AI connection</h2>{complete&&showEdit&&<button className="secondary provider-compact-action" disabled={busy} onClick={closeEditor}>Done</button>}</header>
    {!showEdit&&status?.provider&&<div className="provider-summary">
      <dl>
        <div><dt>Provider</dt><dd>{providers[status.provider].label}</dd></div>
        <div><dt>Model</dt><dd>{status.selected_model}</dd></div>
        <div><dt>API access</dt><dd>{preview?<><strong>Example saved key status.</strong> No credential is present.</>:status.provider==='ollama'?'Local connection':status.credential_source==='environment'?'Key managed outside the app':<><strong>API key saved.</strong> {status.credential_source==='session'?'Session only':'Remembered on this device'}</>}</dd></div>
      </dl>
      <div className="provider-summary-controls">{statusText&&<p role="status" className="provider-status">{statusText}</p>}<div className="provider-summary-actions provider-actions"><button id="provider-edit" disabled={busy} onClick={openEditor}>{preview?'Inspect connection':'Edit connection'}</button><button type="button" className="secondary" disabled={preview||busy||!status.selected_model} onClick={()=>void action('/preflight','POST',{confirmed:true})}>Test connection</button></div></div>
    </div>}
    {showEdit&&status?.provider&&!saved&&<p className="provider-current"><strong>{preview?'Example active provider:':'Active provider:'}</strong> {providers[status.provider].label}{status.selected_model?` · ${status.selected_model}`:''}</p>}
    {showEdit&&statusText&&<p role="status" className="provider-status">{statusText}</p>}
    {error && <p role="alert">{error}</p>}
    {saved&&status?.error_code&&<p role="alert">{status.last_preflight?'Connection test failed. ':'Provider operation failed. '}{errorMessage(status.error_code)}</p>}
    {showEdit&&<div className="provider-ledger"><div className="provider-panel"><h3>Provider and key</h3>
      <form onSubmit={e=>{e.preventDefault();setEditing(true);if(cloud)saveKey();else if(!saved&&profile)void action('/activate','POST',{provider});else void action('','PUT',{provider,endpoint,tool_mode:mode});}}>
        <label htmlFor="provider-family">Provider</label><select id="provider-family" value={provider} disabled={busy} onChange={e=>chooseProvider(e.target.value as Provider)}>{Object.entries(providers).map(([id,item])=><option key={id} value={id}>{optionLabel(id as Provider,item.label)}</option>)}</select>
        {!saved&&profile&&<div className="saved-provider"><p>{profile.selected_model??'No model selected'}{profile.tool_mode==='json'?' · JSON actions':' · Native tools'}{cloud&&!keyPresent?' · Key required':''}</p><button type="button" disabled={busy||preview} onClick={()=>void action('/activate','POST',{provider})}>Use saved provider</button></div>}
        {cloud? <>
          {keyPresent&&(profile?.credential_source==='environment'?<p className="provider-help">A key is managed outside the app. To manage it here, save a new key.</p>:<p className="provider-key-status"><strong>{preview?'Example saved key status.':'API key saved.'}</strong> {preview?'No credential is present.':profile?.credential_source==='session'?'Available for this session.':'Remembered on this device.'}</p>)}
          {profile&&!keyPresent&&<p className="provider-help">{preview?'Example profile would need a key. Credentials cannot be entered in preview.':profile.credential_status==='unavailable'?'The saved key is unavailable. Paste a new key or choose another provider.':profile.credential_source==='session'?'Session key is not available. Paste it again to use this provider.':'No saved key is available. Paste your API key.'}</p>}
          {!preview&&(!keyPresent||replaceKey)&&<>
          <label htmlFor="provider-secret">API key</label><input id="provider-secret" type="password" autoComplete="off" value={key} onChange={e=>setKey(e.target.value)} disabled={busy||preview} required maxLength={2048} placeholder={keyPresent?'Enter a new key to replace it':'Paste your API key'}/>
          {status?.credential_store_supported&&<label className="provider-remember"><input type="checkbox" checked={remember} onChange={e=>setRemember(e.target.checked)} disabled={busy||preview}/>Remember key on this device</label>}
          <p className="provider-help">{sessionOnly?'This key stays in this app session. Re-enter it after restarting.':'Stored in secure device storage.'}</p>
          <div className="provider-actions"><button type="submit" disabled={busy||!key.trim()}>Save API key</button>{keyPresent&&<button type="button" className="secondary" disabled={busy||preview} onClick={()=>{setReplaceKey(false);setKey('');requestAnimationFrame(()=>document.getElementById('provider-replace-key')?.focus());}}>Cancel</button>}</div></>}
          <p className="provider-help">{preview?'Live research would use your own provider and key. Preview sends nothing.':'Live research sends search terms and public evidence to the provider. Its charges and limits may apply.'}</p>
        </>:<><p className="provider-help">Run Ollama at <code>{endpoint}</code>. Only installed local models are available.</p>{!profile&&<button disabled={busy||preview} type="submit">Connect Ollama</button>}</>}
      </form>
      {(saved||cloud&&keyPresent)&&<details className="provider-management" key={provider}><summary>Manage connection</summary>
        {cloud&&keyPresent&&(!replaceKey||saved&&status?.credential_source!=='environment')&&<div className="provider-actions provider-key-actions">
          {!replaceKey&&<button id="provider-replace-key" type="button" className="secondary" disabled={busy||preview} onClick={()=>{setReplaceKey(true);requestAnimationFrame(()=>document.getElementById('provider-secret')?.focus());}}>Replace API key</button>}
          {saved&&status?.credential_source!=='environment'&&<button className="secondary" type="button" disabled={busy||preview} onClick={()=>{setKey('');void action('/credential/remove','POST',{confirmed:true});}}>Remove key</button>}
        </div>}
        {saved&&<button type="button" className="secondary provider-text-action provider-disconnect" disabled={busy||preview} onClick={()=>{setKey('');void action('/clear','POST',{confirmed:true});}}>Disconnect provider</button>}
      </details>}
    </div><div className="provider-panel"><h3>Research model</h3>
      {metadataSupported ? <button className="secondary" disabled={preview||busy||!configured||!status?.metadata_requests_authorized} onClick={()=>void action('/discover','POST',{confirmed:true})}>Discover models</button> : <p className="provider-help">Enter the model ID from your provider account.</p>}
      {saved&&status?.discovery_status==='empty'&&<p className="provider-help">No models returned. {cloud?'Enter a model ID manually.':'Install a local model and try again.'}</p>}
      <form onSubmit={e=>{e.preventDefault();setEditing(true);void action('/model','PUT',{model_id:model.trim()});}}>
        {catalogMode&&usable.length>0&&<><label htmlFor="provider-model-search">Search models</label><input id="provider-model-search" type="search" value={modelSearch} disabled={busy||!configured} onChange={e=>setModelSearch(e.target.value)} onKeyDown={e=>{if(e.key==='Enter')e.preventDefault();}} placeholder="Filter available models"/><p className="provider-help" aria-live="polite">{filteredModels.length} of {usable.length} models</p></>}
        <label htmlFor="provider-model">{catalogMode?(cloud?'Model':'Discovered model'):'Model ID'}</label>
        {catalogMode?<select id="provider-model" value={usable.some(m=>m.model_id===model)?model:''} disabled={preview||busy||!configured||!usable.length} onChange={e=>setModel(e.target.value)}><option value="">Select a model</option>{filteredModels.map(m=><option key={m.model_id} value={m.model_id}>{m.model_id}</option>)}</select>:<input id="provider-model" value={model} disabled={preview||busy||!configured} onChange={e=>setModel(e.target.value)} required maxLength={200} placeholder={providers[provider].example}/>}
        {cloud&&usable.length>0&&<button className="secondary provider-text-action" type="button" disabled={preview||busy||!configured} onClick={()=>{setManualModel(catalogMode);setModelSearch('');if(!catalogMode&&!usable.some(m=>m.model_id===model))setModel('');requestAnimationFrame(()=>document.getElementById('provider-model')?.focus());}}>{catalogMode?'Enter model ID manually':'Use model catalog'}</button>}
        {exactAlias&&!catalogMode&&<p className="provider-help">Catalog match: <button type="button" className="secondary provider-text-action" onClick={()=>{setModel(exactAlias);setManualModel(false);}} disabled={preview||busy||!configured}>{exactAlias}</button></p>}
        <div className="provider-actions provider-model-actions">
          <button type="submit" disabled={preview||busy||!configured||!model.trim()||(catalogMode&&!usable.some(m=>m.model_id===model))}>Save model</button>
          <button type="button" className="secondary" disabled={preview||busy||!configured||!status?.selected_model} onClick={()=>void action('/preflight','POST',{confirmed:true})}>Test connection</button>
        </div>
        <p className="provider-help">{preview?'Connection testing is unavailable in preview.':'Optional. Tests the saved model with one small request.'}</p>
      </form>
      <details className="provider-advanced"><summary>Advanced</summary>
        <form onSubmit={e=>{e.preventDefault();if(saved)void action('','PUT',cloud?{provider,credential_source:status?.credential_source,tool_mode:mode}:{provider,endpoint,tool_mode:mode});}}>
          <label htmlFor="provider-tool-mode">Tool calling</label><select id="provider-tool-mode" value={mode} disabled={preview||busy||!saved} onChange={e=>setMode(e.target.value as Mode)}><option value="native">Native tools</option><option value="json">JSON actions (for models without native tools)</option></select>
          <button type="submit" disabled={preview||busy||!saved||mode===status?.tool_mode}>Save tool calling</button>
        </form>
        {saved&&status?.error_code&&<p>Last operation: {status.error_code.replaceAll('_',' ')}</p>}
        {saved&&status?.last_discovery&&<p>{preview?'Example catalog date:':'Last model discovery:'} {status.last_discovery} ({status.discovery_evidence})</p>}
        {saved&&status?.last_preflight&&<p>Last connection test: {status.last_preflight}</p>}
        {preflight&&<dl><div><dt>Tool calling</dt><dd>{preflight.tool_calling.status} · {preflight.tool_calling.basis} · {preflight.tool_calling.evidence??'no evidence'}</dd></div></dl>}
      </details>
    </div></div>}
  </section>;
}
