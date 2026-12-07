import {createServer} from 'node:http';
import {randomUUID} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {resolve,sep,extname} from 'node:path';
import {wire,choose,confirm} from './gate.mjs';

const host='127.0.0.1', port=8766, origin='http://'+host+':'+port;
const dist=fileURLToPath(new URL('./dist/',import.meta.url));
const sessions=new Map();
const modes=new Set(['generated','disabled','generation-failed','assistant-unavailable','stale','invalid','unsupported','interrupted']);
function reply(res,status,data){res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(JSON.stringify(data));}
async function body(req){
  if(req.headers['content-type']!=='application/json')throw Error('content type');
  let size=0;const chunks=[];
  for await(const chunk of req){size+=chunk.length;if(size>8192)throw Error('body limit');chunks.push(chunk);}
  return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}
function prune(){const now=Date.now();for(const [id,s] of sessions)if(s.expires<now)sessions.delete(id);}
createServer(async(req,res)=>{
  try{
    if(req.headers.host!==host+':'+port || (req.headers.origin && req.headers.origin!==origin))return reply(res,403,{error:'origin'});
    const url=new URL(req.url,origin);
    if(req.method==='POST'){
      if(req.headers.origin!==origin)return reply(res,403,{error:'origin required'});
      const data=await body(req);prune();
      if(url.pathname==='/api/view'){
        if(!data||!['plan','compare'].includes(data.scenario)||!modes.has(data.mode))return reply(res,400,{error:'invalid scope'});
        if(sessions.size>=128)return reply(res,429,{error:'fixture session limit'});
        if(typeof data.previous==='string')sessions.delete(data.previous);
        const id=randomUUID();
        sessions.set(id,{surfaceId:id,scenario:data.scenario,seen:[],used:false,expires:Date.now()+300000});
        const message=wire(data.scenario,id);
        if(data.mode==='unsupported')message.createSurface.components[0].component='HTML';
        let raw=JSON.stringify(message);
        if(data.mode==='invalid')raw='{';
        if(data.mode==='interrupted')raw=raw.slice(0,-3);
        const mode=['invalid','unsupported','interrupted'].includes(data.mode)?'generated':data.mode;
        return reply(res,200,{surfaceId:id,...choose(data.scenario,id,mode,raw)});
      }
      if(url.pathname==='/api/confirm'){
        const state=sessions.get(data?.surfaceId);
        const result=state?confirm(state,data):{accepted:false};
        return reply(res,result.accepted?200:409,result);
      }
      return reply(res,404,{error:'unknown endpoint'});
    }
    if(req.method!=='GET')return reply(res,405,{error:'method'});
    const path=url.pathname==='/'?'index.html':url.pathname.slice(1);
    if(path!=='index.html'&&!/^assets\/[A-Za-z0-9_.-]+$/.test(path))return reply(res,404,{error:'not found'});
    const file=resolve(dist,path);
    if(!file.startsWith(resolve(dist)+sep))return reply(res,403,{error:'path'});
    const mime={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8'}[extname(file)];
    if(!mime)return reply(res,404,{error:'type'});
    const bytes=await readFile(file);
    res.writeHead(200,{'Content-Type':mime,'X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"});
    res.end(bytes);
  }catch{reply(res,400,{error:'fixture request rejected'});}
}).listen(port,host,()=>console.log('Fixture only: '+origin));
