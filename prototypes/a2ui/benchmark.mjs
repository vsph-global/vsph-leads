import {performance} from 'node:perf_hooks';
import {choose,wire} from './gate.mjs';

const rounds=20000,id='fixture-1',raw=JSON.stringify(wire('compare',id));
for(let i=0;i<1000;i++){choose('compare',id,'generated',raw);choose('compare',id,'disabled',null);}
let checksum=0;
for(const mode of ['disabled','generated']){
  const start=performance.now();
  for(let i=0;i<rounds;i++)checksum+=choose('compare',id,mode,raw).view.records.length;
  console.log(JSON.stringify({mode,rounds,elapsedMs:performance.now()-start}));
}
console.log(JSON.stringify({checksum,wireBytes:Buffer.byteLength(raw),processPeakRssKiB:process.resourceUsage().maxRSS,scope:'Node process only; not renderer, model or system RAM'}));
