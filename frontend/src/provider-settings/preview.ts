import type {Status} from './api';
// Static sample metadata only. No credential value or account information is embedded.
export const EXAMPLE_PROVIDER:Status={
  schema_version:1,revision:3,provider:'openrouter',credential_source:'store',endpoint:null,tool_mode:'native',
  selected_model:'example/research-model',models:[{model_id:'example/research-model',locality:'external'},{model_id:'example/fast-model',locality:'external'},{model_id:'example/structured-model',locality:'external'}],
  credential_status:'present',configuration_state:'configured',model_available:true,discovery_status:'ok',discovery_evidence:'mocked',last_discovery:'2026-12-16T10:30:00Z',last_preflight:null,error_code:null,
  metadata_requests_authorized:false,live_inference_authorized:false,execution_eligible:false,credential_store_supported:true,preflight:null,
  saved_providers:[{provider:'openrouter',credential_source:'store',credential_status:'present',selected_model:'example/research-model',tool_mode:'native'},{provider:'groq',credential_source:'session',credential_status:'missing',selected_model:'example/fast-model',tool_mode:'json'}],
};
