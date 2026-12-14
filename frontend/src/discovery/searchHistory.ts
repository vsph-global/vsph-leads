// Session-only, bounded history. Preview has its own namespace.
export const MAX_QUERY=200;
const LIMIT=5;
const key=(preview:boolean)=>preview?'vsphDiscoverPreviewRecentV1':'vsphDiscoverRecentV1';
export const normalizeQuery=(value:string)=>value.trim().slice(0,MAX_QUERY);
const folded=(value:string)=>value.toLowerCase();

export function validateHistory(value:unknown):string[]{
  if(!Array.isArray(value))return [];
  const seen=new Set<string>(),result:string[]=[];
  for(const entry of value){
    if(typeof entry!=='string'||entry.length>MAX_QUERY)continue;
    const query=normalizeQuery(entry),id=folded(query);
    if(!query||seen.has(id))continue;
    seen.add(id);result.push(query);
    if(result.length===LIMIT)break;
  }
  return result;
}
export function readHistory(preview:boolean):string[]{
  try{
    const raw=sessionStorage.getItem(key(preview));
    return raw&&raw.length<=16000?validateHistory(JSON.parse(raw)):[];
  }catch{return [];}
}
export function saveHistory(preview:boolean,values:string[]):void{
  try{
    const recent=validateHistory(values);
    if(recent.length)sessionStorage.setItem(key(preview),JSON.stringify(recent));
    else sessionStorage.removeItem(key(preview));
  }catch{/* Storage is optional; the current component retains its in-memory history. */}
}
export function rememberSearch(recent:string[],value:string):string[]{
  const query=normalizeQuery(value);
  return query?validateHistory([query,...recent]):recent;
}
// Suggestions are grounded in the current result scope, not guessed industries.
export function facetSuggestions(facets:Record<string,readonly {value:string;count:number}[]>|null):string[]{
  const candidates=new Map<string,{value:string;count:number}>();
  for(const entries of Object.values(facets??{}))for(const entry of entries){
    const value=normalizeQuery(entry.value),id=folded(value);
    if(value&&entry.count>0&&entry.count>(candidates.get(id)?.count??0))candidates.set(id,{value,count:entry.count});
  }
  return [...candidates.values()].sort((a,b)=>b.count-a.count||a.value.localeCompare(b.value)).map(entry=>entry.value);
}
export function buildSuggestions(draft:string,recent:string[],candidates:readonly string[]=[]){
  const query=normalizeQuery(draft),needle=folded(query);
  const matches=(value:string)=>folded(value).includes(needle);
  const history=recent.filter(matches);
  const ideas=candidates.filter(value=>matches(value)&&!recent.some(r=>folded(r)===folded(value))).slice(0,LIMIT);
  const custom=query&&![...history,...ideas].some(value=>folded(value)===needle)?query:null;
  return {history,ideas,custom};
}
