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
