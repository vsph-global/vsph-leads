import React from 'react';
import {z} from 'zod';
import {A2uiSurface,createComponentImplementation} from '@a2ui/react';
import {Catalog,MessageProcessor} from '@a2ui/web_core/v1_0';
import {ResearchPlan,LeadComparison} from './views.jsx';

// Candidate integration using official renderer. No basic catalog, markdown, functions,
// remote resources or generated action grants. Host controls dispatch only.
export async function prepareGenerated(payload,onConfirm){
  const {view,message}=payload;
  const planComponent=createComponentImplementation({
    name:'ResearchPlan',schema:z.object({draftRef:z.literal('draft-1')})
  },()=> <ResearchPlan plan={view.plan} onConfirm={onConfirm}/>);
  const compareComponent=createComponentImplementation({
    name:'LeadComparison',schema:z.object({companyRefs:z.array(z.string()).length(2),evidenceRefs:z.array(z.string()).length(2)})
  },({props})=>{
    const ordered=props.companyRefs.map(id=>view.records.find(r=>r.id===id));
    if(ordered.some(r=>!r))throw Error('Unknown company');
    return <LeadComparison records={ordered}/>;
  });
  const catalog=new Catalog('https://vsph.example.invalid/catalogs/fixture/v1','1.0',[planComponent,compareComponent]);
  const processor=new MessageProcessor([catalog]);
  await processor.processMessagesAsync([message]);
  const surface=processor.getSurfaces().get(payload.surfaceId);
  if(!surface)throw Error('No surface');
  return <A2uiSurface surface={surface}/>;
}
