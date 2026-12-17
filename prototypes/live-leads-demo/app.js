const providerLabels = {
  groq: 'Groq uses hosted browser search. NVIDIA, Gemini, Kilo Code, FreeAI, and OpenRouter use chat completion — candidates are model-reported, not independently verified.',
  nvidia: 'NVIDIA Nemotron chat completion — candidates are model-reported, not independently verified.',
  gemini: 'Gemini 1.5 Flash chat completion — candidates are model-reported, not independently verified.',
  kilo: 'Kilo Code chat completion — candidates are model-reported, not independently verified.',
  freeai: 'FreeAI chat completion — candidates are model-reported, not independently verified.',
  openrouter: 'OpenRouter chat completion — candidates are model-reported, not independently verified.',
};
const token='demo';
const form=document.querySelector('#search'),query=document.querySelector('#query'),provider=document.querySelector('#provider'),button=document.querySelector('#submit'),status=document.querySelector('#status'),empty=document.querySelector('#empty'),results=document.querySelector('#results'),rows=document.querySelector('#rows'),providerHint=document.querySelector('#provider-hint');
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
function link(label,url){const a=el('a',label,'contact');a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a}
function none(cell){cell.append(el('span','Not found','empty'))}
function safeLink(cell,label,field){if(field)cell.append(link(label,field.value))}
function show(data){
  rows.replaceChildren();
  for(const b of data.businesses){
    const tr=el('tr');const cells=Array.from({length:5},()=>el('td'));tr.append(...cells);
    cells[0].append(el('span',b.name.value,'name'));if(b.location)cells[0].append(el('span',b.location.value,'muted'));if(b.size)cells[0].append(el('span',b.size.value+' (provider-reported)','muted'));safeLink(cells[0],'Reported website',b.website);
    const map='https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(b.name.value+' '+(b.location?.value||''));
    cells[0].append(link('Maps search',map));
    for(const k of ['phone','email'])if(b[k])cells[1].append(el('span',b[k].value,'contact'));if(!b.phone&&!b.email)none(cells[1]);
    if(b.person&&b.role){cells[2].append(el('span',b.person.value,'name'),el('span',b.role.value,'muted'))}else none(cells[2]);
    safeLink(cells[3],'LinkedIn',b.linkedin);safeLink(cells[3],'Instagram',b.instagram);if(!b.linkedin&&!b.instagram)none(cells[3]);
    const details=el('details');const fields=Object.entries(b).filter(([,v])=>v);details.append(el('summary','View evidence ('+new Set(fields.map(([,v])=>v.url)).size+')'));
    for(const [key,value] of fields){details.append(link(key.replaceAll('_',' '),value.url),el('p',(value.origin||'Source reported')+': '+value.quote))}
    cells[4].append(details);rows.append(tr);
  }
  results.hidden=!data.businesses.length;empty.hidden=!!data.businesses.length;
  if(!data.businesses.length)empty.textContent='No candidates reported by the provider. Try a different search.';
  status.style.color='#00255a';
  status.textContent=data.businesses.length+' candidate(s) found'+(data.note||'');
}
provider.addEventListener('change',()=>{providerHint.textContent=providerLabels[provider.value];});
form.addEventListener('submit',async event=>{
  event.preventDefault();
  const q=query.value.trim();
  if(!q){status.style.color='#b42318';status.textContent='Enter a search term.';return;}
  if(button.disabled)return;
  button.disabled=true;
  button.textContent='Searching…';
  status.style.color='#00255a';
  status.textContent='Searching…';
  rows.replaceChildren();
  results.hidden=true;
  empty.hidden=true;
  empty.textContent='';
  try{
    const res=await fetch('/experiment/api/search',{method:'POST',headers:{'Content-Type':'application/json','X-Demo-Token':token},body:JSON.stringify({query:q,provider:provider.value})});
    const data=await res.json();
    if(!res.ok){const error=new Error(data.error?.message||'Search failed.');error.status=res.status;throw error;}
    show(data);
    if(data.businesses.length===0){
      status.style.color='#667085';
      status.textContent='No results found. Try a different search.';
    } else {
      status.style.color='#00255a';
      status.textContent=data.businesses.length+' candidate(s) found'+(data.note||'');
    }
  }catch(error){
    status.style.color='#b42318';
    status.textContent=error.message||'Search failed.';
    empty.hidden=false;
    empty.style.border='2px solid #b42318';
    empty.style.background='#fdecea';
    empty.style.color='#b42318';
    empty.style.fontWeight='600';
    empty.style.padding='12px';
    empty.style.borderRadius='6px';
    empty.textContent=error.status===429?'Rate limit reached. Wait 30 seconds and try again.':error.status===422?'Invalid search. Try a simpler query.':'Search unavailable. Try again.';
  }
  finally{
    button.disabled=false;
    button.textContent='Search';
  }
});
