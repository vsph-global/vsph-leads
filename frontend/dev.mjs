import {spawn} from 'node:child_process';
import {existsSync, readFileSync} from 'node:fs';
import {createServer as createNetServer} from 'node:net';
import {request} from 'node:http';
import {dirname, delimiter, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {setTimeout as delay} from 'node:timers/promises';

const frontend = dirname(fileURLToPath(import.meta.url));
const root = resolve(frontend, '..');
const windows = process.platform === 'win32';
const python = join(root, '.venv', windows ? 'Scripts' : 'bin', windows ? 'python.exe' : 'python');
const viteEntry = join(frontend, 'node_modules', 'vite', 'bin', 'vite.js');
const url = 'http://localhost:5173/';
let backend, vite, stopping = false, shutdown;

function loadEnv() {
  const envPath = join(root, '.env');
  if (!existsSync(envPath)) return {};
  const text = readFileSync(envPath, 'utf-8');
  const env = {};
  for (const line of text.split('\n')) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const eq = trimmed.indexOf('=');
    if (eq === -1) continue;
    const key = trimmed.slice(0, eq).trim();
    const value = trimmed.slice(eq + 1).trim();
    if (key) env[key] = value;
  }
  return env;
}

function assertFree(port,hostname='127.0.0.1') {
  return new Promise((ok, fail) => {
    const probe = createNetServer();
    probe.once('error', error => fail(new Error('Port '+port+' is unavailable ('+error.code+'). Stop the existing server and retry.')));
    probe.listen({host:hostname,port,exclusive:true}, () => probe.close(error => error ? fail(error) : ok()));
  });
}

function probe(port, path, host, hostname='127.0.0.1') {
  return new Promise(ok => {
    const req = request({hostname,port,path,headers:{Host:host},timeout:500}, res => {
      res.resume();
      ok(res.statusCode === 200);
    });
    req.on('timeout',()=>req.destroy());
    req.on('error',()=>ok(false));
    req.end();
  });
}
async function ready(child, port, path, host, hostname='127.0.0.1') {
  const deadline=Date.now()+20000;
  while(!stopping && child.exitCode===null && child.signalCode===null && Date.now()<deadline) {
    if(await probe(port,path,host,hostname)) return;
    await delay(200);
  }
  if(!stopping) throw new Error('Service on port '+port+' did not become ready. Check the output above.');
}
function running(child) {
  return child && child.pid && child.exitCode===null && child.signalCode===null;
}
function waitForExit(child, ms) {
  if(!running(child))return Promise.resolve();
  return new Promise(ok=>{
    const done=()=>{clearTimeout(timer);child.off('exit',done);ok();};
    const timer=setTimeout(done,ms);
    child.once('exit',done);
  });
}
async function terminate(child) {
  if(!running(child))return;
  // On Windows, the venv executable can start a nested Python process.
  // Ctrl+C reaches the shared console; a targeted tree kill is the fallback.
  if(windows) {
    const killer=spawn('taskkill.exe',['/PID',String(child.pid),'/T','/F'],{stdio:'ignore',windowsHide:true});
    await new Promise(ok=>{killer.once('error',ok);killer.once('exit',ok);});
    if(running(child))child.kill();
  } else {
    child.kill('SIGTERM');
    await waitForExit(child,1500);
    if(running(child))child.kill('SIGKILL');
  }
  await waitForExit(child,1500);
}
function stop(code) {
  if(shutdown)return shutdown;
  stopping=true;
  process.exitCode=code;
  shutdown=(async()=>{
    await Promise.all([terminate(vite),terminate(backend)]);
  })();
  return shutdown;
}
function launch(command,args,cwd,env=process.env) {
  const child=spawn(command,args,{cwd,env,stdio:'inherit',shell:false});
  child.once('error',error=>{
    if(!stopping){console.error('[dev] '+error.message);void stop(1);}
  });
  child.once('exit',(code,signal)=>{
    if(!stopping){console.error('[dev] Service exited ('+(signal??code)+'). Stopping development servers.');void stop(code===0?1:code??1);}
  });
  return child;
}

process.once('SIGINT',()=>{void stop(0);});
process.once('SIGTERM',()=>{void stop(0);});

try {
  if(!existsSync(python))throw new Error('Missing project virtual environment: '+python);
  if(!existsSync(viteEntry))throw new Error('Frontend dependencies missing. Run npm ci --prefix frontend first.');
  await assertFree(8765);
  await assertFree(5173,'localhost');
  if(!stopping){
    const envVars = loadEnv();
    backend=launch(python,['-m','vsph_leads.cli','serve'],root,{
      ...process.env,...envVars,PYTHONPATH:[join(root,'src'),process.env.PYTHONPATH].filter(Boolean).join(delimiter)
    });
    await ready(backend,8765,'/api/session','127.0.0.1:8765');
  }
  if(!stopping){
    vite=launch(process.execPath,[viteEntry],frontend);
    await ready(vite,5173,'/','localhost:5173','localhost');
  }
  if(!stopping)console.log('\n[dev] Dashboard: '+url+'\n[dev] Preview: '+url+'preview\n[dev] Press Ctrl+C to stop both servers.\n');
} catch(error) {
  if(!stopping){console.error('[dev] '+error.message);await stop(1);}
}
