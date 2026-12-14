import test from 'node:test';
import assert from 'node:assert/strict';
import {normalizeQuery,validateHistory,rememberSearch,buildSuggestions,facetSuggestions,readHistory,saveHistory} from './src/discovery/searchHistory.ts';

test('query normalization trims and caps length',()=>{
  assert.equal(normalizeQuery('  Dental  '),'Dental');
  assert.equal(normalizeQuery('x'.repeat(250)).length,200);
});
test('history validates shape, type, length, whitespace and case',()=>{
  assert.deepEqual(validateHistory(null),[]);
  assert.deepEqual(validateHistory({query:'Dental'}),[]);
  assert.deepEqual(validateHistory([false,null,'',' ','x'.repeat(201),' Dental ','dental','Software']),['Dental','Software']);
});
test('history is capped at five in most-recent order',()=>{
  assert.deepEqual(validateHistory(['a','b','c','d','e','f']),['a','b','c','d','e']);
  assert.deepEqual(rememberSearch(['a','b','c','d','e'],'F'),['F','a','b','c','d']);
  assert.deepEqual(rememberSearch(['a','b','c'],' B '),['B','a','c']);
  assert.deepEqual(rememberSearch(['a'],' '),['a']);
});
test('suggestions filter, deduplicate, and retain custom queries',()=>{
  const candidates=['Dental','Software','Retail'];
  assert.deepEqual(buildSuggestions('den',['Dental','Software'],candidates),{history:['Dental'],ideas:[],custom:'den'});
  assert.deepEqual(buildSuggestions('Dental',['dental'],candidates),{history:['dental'],ideas:[],custom:null});
  assert.deepEqual(buildSuggestions('Retail',[],candidates),{history:[],ideas:['Retail'],custom:null});
  assert.deepEqual(buildSuggestions('unknown',[],candidates),{history:[],ideas:[],custom:'unknown'});
  assert.deepEqual(buildSuggestions('', ['Dental'],candidates).ideas,['Software','Retail']);
  assert.deepEqual(buildSuggestions('', []).ideas,[]);
  assert.equal(buildSuggestions('', [],['a','b','c','d','e','f']).ideas.length,5);
});
test('facet suggestions use only real positive-count values, deduplicated by case',()=>{
  assert.deepEqual(facetSuggestions(null),[]);
  assert.deepEqual(facetSuggestions({industries:[{value:'Robotics',count:4},{value:'Retail',count:1},{value:'Unused',count:0}],cities:[{value:' robotics ',count:3},{value:'Pune',count:8}]}),['Pune','Robotics','Retail']);
  assert.deepEqual(facetSuggestions({industries:[],cities:[]}),[]);
});
test('session keys are isolated, clearable and tolerant of malformed or blocked storage',()=>{
  const data=new Map();
  const previous=Object.getOwnPropertyDescriptor(globalThis,'sessionStorage');
  try{
    Object.defineProperty(globalThis,'sessionStorage',{configurable:true,value:{
      getItem:k=>data.get(k)??null,setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)
    }});
    saveHistory(false,['Production']);saveHistory(true,['Preview']);
    assert.deepEqual(readHistory(false),['Production']);
    assert.deepEqual(readHistory(true),['Preview']);
    saveHistory(true,[]);
    assert.deepEqual(readHistory(true),[]);
    assert.deepEqual(readHistory(false),['Production']);
    data.set('vsphDiscoverRecentV1','{invalid');
    assert.deepEqual(readHistory(false),[]);
    data.set('vsphDiscoverRecentV1',' '.repeat(16001));
    assert.deepEqual(readHistory(false),[]);
    Object.defineProperty(globalThis,'sessionStorage',{configurable:true,get(){throw new Error('blocked');}});
    assert.deepEqual(readHistory(false),[]);
    assert.doesNotThrow(()=>saveHistory(false,['Local']));
  }finally{
    if(previous)Object.defineProperty(globalThis,'sessionStorage',previous);
    else delete globalThis.sessionStorage;
  }
});
