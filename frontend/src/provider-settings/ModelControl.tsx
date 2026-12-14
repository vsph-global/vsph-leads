import {useState} from 'react';
import {ToolbarPopover} from '../ui/ToolbarPopover';
import {Icon} from '../ui/Icon';

const groups = [
  {provider:'Groq',models:[{id:'openai/gpt-oss-20b',label:'GPT-OSS 20B',brand:'openai'},{id:'llama-3.3-70b-versatile',label:'Llama 3.3 70B',brand:'meta'}]},
  {provider:'Google',models:[{id:'gemini-flash',label:'Gemini Flash',brand:'gemini'},{id:'gemini-flash-lite',label:'Gemini Flash-Lite',brand:'gemini'}]},
] as const;
type ModelBrand='openai'|'meta'|'gemini';
const models=groups.flatMap<{id:string;label:string;brand:ModelBrand}>(g=>g.models);
function ModelLogo({brand}:{brand:ModelBrand}){
  return <img className="model-brand-logo" src={'/branding/models/'+brand+'.svg'} width={18} height={18} alt="" aria-hidden="true" draggable={false}/>;
}

// The existing backend only supports OpenAI/Ollama. Do not present these entries as connected or send
// unsupported provider/model mutations. Preview selection is isolated component state.
export function ModelControl({preview=false}:{preview?:boolean}){
  const [selected,setSelected]=useState<string>(preview?models[0].id:'');
  const current=models.find(m=>m.id===selected);
  return <ToolbarPopover label={current?.label??'Model'} leading={current?<ModelLogo brand={current.brand}/>:undefined} className="discover-model-control" title="Choose model" chevron align="end" panelWidth={280}>
    {close=><div className="discover-model-list" aria-label="Available model choices">
      {!preview&&<p className="model-availability" role="status">Groq and Google are not connected.</p>}
      {groups.map(group=><div className="model-group" key={group.provider}>
        <span className="model-group-label">{group.provider}</span>
        {group.models.map(model=><button key={model.id} type="button" className="secondary model-choice" disabled={!preview} aria-pressed={selected===model.id} onClick={()=>{setSelected(model.id);close();}}><span className="model-choice-label"><ModelLogo brand={model.brand}/><span>{model.label}</span></span>{selected===model.id&&<Icon name="check"/>}</button>)}
      </div>)}
    </div>}
  </ToolbarPopover>;
}
