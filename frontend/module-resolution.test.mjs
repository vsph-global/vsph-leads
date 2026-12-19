import test from 'node:test';
import assert from 'node:assert/strict';
import {readdirSync} from 'node:fs';
import {extname,join} from 'node:path';
import {fileURLToPath} from 'node:url';

test('extensionless frontend imports are unambiguous on case-insensitive file systems',()=>{
  const root=fileURLToPath(new URL('./src/',import.meta.url));
  const seen=new Map();
  function scan(dir){
    for(const entry of readdirSync(dir,{withFileTypes:true})){
      const path=join(dir,entry.name);
      if(entry.isDirectory()){scan(path);continue;}
      if(!entry.isFile()||entry.name.endsWith('.d.ts')||! /\.(ts|tsx|js|jsx|mjs|mts|json)$/.test(entry.name))continue;
      const key=path.slice(0,-extname(path).length).toLowerCase();
      assert.ok(!seen.has(key),`Ambiguous module: ${seen.get(key)} and ${path}`);
      seen.set(key,path);
    }
  }
  scan(root);
});
