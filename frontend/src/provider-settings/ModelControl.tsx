import {useState} from 'react';
import {ToolbarPopover} from '../ui/ToolbarPopover';
import {Icon} from '../ui/Icon';

const groups = [
  {provider:'Groq',models:[{id:'openai/gpt-oss-20b',label:'GPT-OSS 20B'},{id:'llama-3.3-70b-versatile',label:'Llama 3.3 70B'}]},
  {provider:'Google',models:[{id:'gemini-flash',label:'Gemini Flash'},{id:'gemini-flash-lite',label:'Gemini Flash-Lite'}]},
] as const;
const models=groups.flatMap<{id:string;label:string}>(g=>g.models);

// The existing backend only supports OpenAI/Ollama. Do not present these entries as connected or send
// unsupported provider/model mutations. Preview selection is isolated component state.
export function ModelControl({preview=false}:{preview?:boolean}){
  const [selected,setSelected]=useState<string>(preview?models[0].id:'');
  return <ToolbarPopover label={models.find(m=>m.id===selected)?.label??'Model'} className="discover-model-control" title="Choose model">
    {close=><div className="discover-model-list" aria-label="Available model choices">
      {!preview&&<p className="model-availability" role="status">Groq and Google are not connected.</p>}
      {groups.map(group=><div className="model-group" key={group.provider}>
        <span className="model-group-label">{group.provider}</span>
        {group.models.map(model=><button key={model.id} type="button" className="secondary model-choice" disabled={!preview} aria-pressed={selected===model.id} onClick={()=>{setSelected(model.id);close();}}><span>{model.label}</span>{selected===model.id&&<Icon name="check"/>}</button>)}
      </div>)}
    </div>}
  </ToolbarPopover>;
}
