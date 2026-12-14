// Session-only, bounded history. Preview has its own namespace.
export const MAX_QUERY=200;
const LIMIT=5;
const IDEAS=['Startup','Software','Dental','Small business'] as const;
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
export function buildSuggestions(draft:string,recent:string[]){
  const query=normalizeQuery(draft),needle=folded(query);
  const matches=(value:string)=>folded(value).includes(needle);
  const history=recent.filter(matches);
  const ideas=IDEAS.filter(value=>matches(value)&&!recent.some(r=>folded(r)===folded(value)));
  const custom=query&&![...history,...ideas].some(value=>folded(value)===needle)?query:null;
  return {history,ideas,custom};
}
