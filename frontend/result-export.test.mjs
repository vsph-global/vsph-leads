import assert from 'node:assert/strict';
import test from 'node:test';
import {companyRows, liveRows, serializeResults} from './src/review-export/resultData.ts';
import {spawnSync} from 'node:child_process';

const lead = {name:'=1+1 & नमस्ते', source_url:'https://example.test/contact?token=private', website:'https://example.test/', email:'info@example.test', phone:'+91 123456789', person:'Example Staff', role:'Sales'};
const scope = 'live_public_results';

test('client CSV includes only chosen fields, proper quoting and formula protection', () => {
  const safe = serializeResults({scope, rows:liveRows([lead],false), format:'csv'});
  assert.match(safe, /"'=1\+1 & नमस्ते"/);
  assert.match(safe, /https:\/\/example.test\/contact"/);
  assert.doesNotMatch(safe,/token=private|info@example.test|contact_name/);
  const opted = serializeResults({scope, rows:liveRows([lead],true), format:'csv', includeContacts:true});
  assert.match(opted, /"'\+91 123456789"/);
  assert.match(opted,/info@example.test/);
});

test('client XLSX is a valid ZIP and OOXML sheet, with text rather than formulas', () => {
  const bytes=serializeResults({scope, rows:liveRows([lead],true), format:'xlsx', includeContacts:true});
  assert.ok(bytes instanceof Uint8Array);
  const parsed=spawnSync(process.env.PYTHON || 'python3',['-c',`
import sys,io,zipfile,xml.etree.ElementTree as ET
ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as z:
    assert z.testzip() is None
    assert 'xl/workbook.xml' in z.namelist()
    sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
rows=sheet.findall('x:sheetData/x:row',ns)
keys=[c.findtext('x:is/x:t',namespaces=ns) for c in rows[0]]
cells=dict(zip(keys,rows[1]))
assert sheet.findall('.//x:f',ns)==[]
assert cells['business_name'].get('t')=='inlineStr'
assert cells['business_name'].findtext('x:is/x:t',namespaces=ns)=='=1+1 & नमस्ते'
assert cells['source_url'].findtext('x:is/x:t',namespaces=ns)=='https://example.test/contact'
assert cells['email'].findtext('x:is/x:t',namespaces=ns)=='info@example.test'
assert cells['phone'].findtext('x:is/x:t',namespaces=ns)=='+91 123456789'
`],{input:bytes});
  assert.equal(parsed.status,0,parsed.stderr?.toString());
});

test('stored lead export uses actual selected observation sources and contact evidence', () => {
  const summary={id:'saved-1',business_name:'Saved dental practice',website_url:'https://example.test/',source_attributions:['Public web']};
  const profile={id:'saved-1', evidence:[{source_url:'https://example.test/about'}],source_details:{observations:[
    {id:'observation-1',source_id:'live_public_web_v1',source_url:'https://example.test/contact?secret=not_exported',live_details:{
      email:'info@example.test',phone:'+91 2345',person:'Unsupported name',
      field_sources:{email:['https://example.test/contact'],phone:['https://example.test/contact'],person:[]}
    }},
    {id:'other-synthetic',source_id:'recorded_fixture',source_url:'https://recorded.test/',live_details:{email:'fake@recorded.test',field_sources:{email:['https://recorded.test/']}}},
  ]}};
  const omitted=companyRows([summary],[profile],false)[0];
  assert.equal(omitted.email,undefined);
  assert.doesNotMatch(JSON.stringify(omitted),/info@example.test|secret=not_exported/);
  const included=companyRows([summary],[profile],true)[0];
  assert.equal(included.email,'info@example.test');
  assert.equal(included.phone,'+91 2345');
  assert.equal(included.contact_name,null);
  assert.ok(included.source_urls.includes('https://example.test/contact'));
  assert.doesNotMatch(JSON.stringify(included),/fake@recorded.test|secret=not_exported/);
});

test('native workbook distinguishes literal null marker, preserves line endings and protects formula text', () => {
  const bytes=serializeResults({scope, rows:[{business_name:'\\N', location:null, phone:'  @SUM(A1)', notes:'line\r\nnext'}], format:'xlsx'});
  const parsed=spawnSync(process.env.PYTHON || 'python3',['-c',`
import sys,io,zipfile,xml.etree.ElementTree as ET
ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as z:
    sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
headers,row=sheet.findall('x:sheetData/x:row',ns)
cells=dict(zip([c.findtext('x:is/x:t',namespaces=ns) for c in headers],row))
v=lambda key:cells[key].findtext('x:is/x:t',namespaces=ns)
assert v('business_name')==chr(92)*2+'N'
assert v('location')==chr(92)+'N'
assert v('phone')=='  @SUM(A1)'
assert v('notes')=='line'+chr(13)+chr(10)+'next'
assert not sheet.findall('.//x:f',ns)
assert sheet.find('x:sheetViews/x:sheetView/x:pane',ns).get('topLeftCell')=='A2'
assert sheet.find('x:autoFilter',ns).get('ref')=='A1:G2'
`],{input:bytes});
  assert.equal(parsed.status,0,parsed.stderr?.toString());
});

test('native workbook rejects oversized cells rather than truncating evidence', () => {
  const rows=[{evidence:'x'.repeat(32768)}];
  assert.throws(()=>serializeResults({scope,rows,format:'xlsx'}),/CSV instead/);
  assert.ok(serializeResults({scope,rows,format:'csv'}).includes('x'.repeat(32768)));
});

test('live export omits unsupported fields when source attribution is present', () => {
  const record=liveRows([{...lead,field_sources:{name:[lead.source_url],email:[lead.source_url],phone:[],person:['javascript:alert(1)']}}],true)[0];
  assert.equal(record.email,lead.email);
  assert.equal(record.phone,null);
  assert.equal(record.contact_name,null);
  assert.equal(record.role,null);
});

test('all 50 selected leads retain order, contact evidence and formula-safe text in both formats', () => {
  const leads=Array.from({length:50},(_,index)=>{
    const number=String(index+1).padStart(2,'0');
    const source_url='https://example.test/business/'+number;
    return {name:'='+number,source_url,email:'sales'+number+'@example.test',phone:'+91 12345'+number,
      field_sources:{name:[source_url],email:[source_url],phone:[source_url]}};
  });
  const rows=liveRows(leads,true);
  for(const format of ['csv','xlsx']){
    const data=serializeResults({scope,rows,format,includeContacts:true});
    const parsed=spawnSync(process.env.PYTHON||'python3',['-c',`
import csv, io, sys, zipfile, xml.etree.ElementTree as ET
mode=sys.argv[1]
data=sys.stdin.buffer.read()
if mode=='csv':
    records=list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))
else:
    ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
    all_rows=sheet.findall('x:sheetData/x:row',ns)
    assert not sheet.findall('.//x:f',ns)
    assert len(all_rows)==51
    assert sheet.find('x:autoFilter',ns).get('ref').endswith('51')
    headers=[cell.findtext('x:is/x:t',namespaces=ns) for cell in all_rows[0]]
    records=[dict(zip(headers,[cell.findtext('x:is/x:t',namespaces=ns) for cell in row])) for row in all_rows[1:]]
assert len(records)==50
for i, row in enumerate(records,1):
    n=f'{i:02}'
    marker="'" if mode=='csv' else ''
    assert row['business_name']==marker+'='+n
    assert row['email']=='sales'+n+'@example.test'
    assert row['phone']==marker+'+91 12345'+n
    assert row['source_url']=='https://example.test/business/'+n
    assert row['source_url'] in row['detail_sources']
`,format],{input:data});
    assert.equal(parsed.status,0,parsed.stderr?.toString());
  }
});
