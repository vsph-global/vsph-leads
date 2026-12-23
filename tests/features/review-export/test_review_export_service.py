"""Public export-service regression tests using isolated synthetic persisted DTOs.

Schema is installed by the application's actual migration chain when run in the repository.
"""
import csv
import io
import json
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from vsph_leads.db import engine_for, initialize
from vsph_leads.qualification.contracts import EvidenceRef, OpportunityRead, FactorRead, GateRead
from vsph_leads.qualification.scoring import Gate, GateStatus, ScoreFactors, calculate
from vsph_leads.review_export.cli import write_output
from vsph_leads.review_export.contracts import ExportConfirmation, ExportRequest, Filters
from vsph_leads.review_export.serialization import CSV_COLUMNS, safe_cell
from vsph_leads.review_export.service import ExportService, StalePreview

STAMP = datetime(2026, 12, 7, tzinfo=timezone.utc)
SECRET = 'SYNTHETIC_SECRET_SENTINEL_NEVER_EXPORT'


@pytest.fixture
def engine(tmp_path):
    path = tmp_path / 'export.sqlite3'
    initialize(path)
    result = engine_for(path)
    yield result
    result.dispose()


def add(engine, company='one', name='Fictional Aster', *, qualified=True, contact=False):
    oid = str(uuid5(NAMESPACE_URL, 'vsph:qualification:' + company + ':website-modernization'))
    aid = 'assessment-' + company
    seed_id = 'seed-' + company
    source = 'https://aster.test/?token=' + SECRET
    refs = [EvidenceRef(id=seed_id,company_id=company,kind='identity',source_url=source,
                        captured_at=STAMP,status='unverified',observation=SECRET,limitation=SECRET)]
    values = ScoreFactors(70 if qualified else None,80 if qualified else None,None,60 if contact else None,60 if qualified else None)
    gates = {g: GateStatus.PASS if qualified else GateStatus.UNKNOWN for g in Gate}
    score = calculate(values,gates)
    with engine.begin() as conn:
        conn.execute(text('INSERT INTO companies(id,business_name,website_url) VALUES (:id,:name,:url)'),
                     dict(id=company,name=name,url='https://aster.test/'))
        conn.execute(text('INSERT INTO seed_evidence(id,company_id,source_url,attribution,observed_at) VALUES (:id,:c,:url,:attribution,:t)'),
                     dict(id=seed_id,c=company,url=source,attribution=SECRET,t=STAMP.isoformat()))
        if contact:
            conn.execute(text('''INSERT INTO contact_runs(id,company_id,job_id,scenario,request_json,status,pages_used,supported_count,unknown_count,captured_at,limitations_json,created_at)
                VALUES ('run-'||:c,:c,'job-'||:c,'positive','{}','completed',1,2,0,:t,'[]',:t)'''),dict(c=company,t=STAMP.isoformat()))
            for key,value in [('supported','sales@aster.test'),('private','private@aster.test')]:
                ident=key+'-'+company
                conn.execute(text('''INSERT INTO contacts(id,company_id,run_id,kind,value,normalized_value,role_rank,source_url,attribution,captured_at,excerpt,relevance_reason,limitations_json,first_observed_at,last_observed_at)
                    VALUES (:id,:c,'run-'||:c,'channel',:value,:value,5,'https://aster.test/contact','Synthetic contact fixture',:t,:secret,'labelled business channel','[]',:t,:t)'''),dict(id=ident,c=company,value=value,t=STAMP.isoformat(),secret=SECRET))
                refs.append(EvidenceRef(id=ident,company_id=company,kind='contact',source_url='https://aster.test/contact',captured_at=STAMP,
                                        status='supported',observation='labelled business channel',limitation=SECRET))
        gate_rows=[GateRead(gate=g,status=s,reason=SECRET,evidence_ids=[seed_id]) for g,s in gates.items()]
        factors=[FactorRead(name=n,weight=w,value=v,rationale=SECRET,evidence_ids=[]) for n,(v,w) in zip(
            ('improvement_need','service_fit','commercial_potential','contact_availability','evidence_quality'),values.weighted())]
        op=OpportunityRead(id=oid,assessment_id=aid,company_id=company,business_name=name,rubric_version=score.rubric_version,
            outcome=score.outcome,priority=score.priority,lower=score.lower,upper=score.upper,coverage=score.coverage,gates=gate_rows,
            factors=factors,evidence=refs,website_health=[],service_rationale=SECRET,confidence='medium' if qualified else 'unknown',
            confidence_reason=SECRET,sales_intent='inferred_need' if qualified else 'unknown',contact_availability='supported_channel' if contact else 'unknown',
            adaptive_run_id=None,adaptive_findings=[],contact_run_id='run-'+company if contact else None,
            contact_run_status='completed' if contact else None,evidence_recency=None,evaluated_at=STAMP,limitations=[SECRET])
        conn.execute(text('''INSERT INTO opportunity_assessments(id,opportunity_id,company_id,evaluated_at,lower_bp,confidence_order,evidence_recency,outcome,snapshot_json)
            VALUES(:id,:o,:c,:t,:lower,:confidence,NULL,:outcome,:snapshot)'''),dict(id=aid,o=oid,c=company,t=STAMP.isoformat(),lower=round(score.lower*100),confidence=1 if qualified else 3,outcome=score.outcome.value,snapshot=op.model_dump_json()))
    return op


def review(engine, op, event, sequence):
    with engine.begin() as conn:
        conn.execute(text('''INSERT INTO opportunity_reviews(id,opportunity_id,company_id,disposition,reason,operator,created_at)
            VALUES(:id,:o,:c,:d,:secret,'private-operator',:t)'''),dict(id=f'{op.company_id}-review-{sequence}',o=op.id,c=op.company_id,d=event,secret=SECRET,t=f'2026-12-07T00:00:{sequence:02}+00:00'))


def selected(*ops, format='json', contacts=False):
    return ExportRequest(selection_mode='selected',opportunity_ids=[o.id for o in ops],format=format,include_contacts=contacts)


def confirm(service, request, preview=None):
    preview=preview or service.preview(request)
    return service.generate(ExportConfirmation(request=request,preview_digest=preview['preview_digest'],confirmed=True,contacts_confirmed=request.include_contacts))


def test_exact_order_and_review_independence(engine):
    a=add(engine,'one'); b=add(engine,'two',qualified=False); c=add(engine,'three'); d=add(engine,'four')
    review(engine,a,'approved',1); review(engine,a,'saved',2)
    review(engine,b,'deferred',1); review(engine,b,'unsaved',2)
    review(engine,c,'rejected',1); review(engine,d,'saved',1)
    svc=ExportService(engine); req=selected(d,b,a,c)
    p=svc.preview(req)
    rows=p['records']
    assert [r['opportunity_id'] for r in rows]==[d.id,b.id,a.id,c.id]
    assert [(r['review']['disposition'],r['review']['saved']) for r in rows]==[('pending',True),('deferred',False),('approved',True),('rejected',False)]
    assert rows[0]['outcome']=='qualified' and rows[0]['review']['disposition']=='pending'
    data=json.loads(confirm(svc,req,p).data)
    assert data['records']==rows
    assert SECRET not in json.dumps(data) and 'private-operator' not in json.dumps(data)
    assert rows[0]['evidence'][0]['source_url']=='https://aster.test/'
    assert rows[0]['evidence'][0]['source_url_redacted'] is True
    review(engine,a,'unsaved',3)
    assert svc.preview(selected(a))['records'][0]['review']['disposition']=='approved'
    filtered=ExportRequest(selection_mode='filtered',filters=Filters(human_review='approved',saved=False),format='json')
    assert [r['opportunity_id'] for r in svc.preview(filtered)['records']]==[a.id]


def test_preview_staleness_and_missing_evidence(engine):
    op=add(engine); svc=ExportService(engine); req=selected(op); preview=svc.preview(req)
    review(engine,op,'approved',1)
    with pytest.raises(StalePreview): confirm(svc,req,preview)
    p=svc.preview(req)
    with engine.begin() as conn:
        conn.execute(text('DELETE FROM seed_evidence WHERE company_id=:c'),{'c':op.company_id})
    with pytest.raises(StalePreview): confirm(svc,req,p)
    assert svc.preview(req)['records'][0]['evidence'][0]['availability']=='missing'


def test_contact_confirmation_and_allowlist(engine):
    op=add(engine,contact=True); svc=ExportService(engine)
    plain=selected(op); p=svc.preview(plain)
    assert p['records'][0]['contacts'] is None
    assert 'sales@aster.test' not in json.dumps(p)
    opted=selected(op,contacts=True); p=svc.preview(opted)
    with pytest.raises(ValidationError): ExportConfirmation(request=opted,preview_digest=p['preview_digest'],confirmed=True)
    data=json.loads(confirm(svc,opted,p).data)
    assert [c['value'] for c in data['records'][0]['contacts']]==['sales@aster.test']
    assert 'private@aster.test' not in json.dumps(data) and SECRET not in json.dumps(data)
    with engine.begin() as conn:
        conn.execute(text("UPDATE contacts SET value='info@aster.test' WHERE id='supported-one'"))
    with pytest.raises(StalePreview): confirm(svc,opted,p)


def test_csv_unicode_quoting_unknowns_and_formula_safety(engine):
    name='\ufeff  =1+1, "नमस्ते"\nnext'
    op=add(engine,name=name); svc=ExportService(engine); req=selected(op,format='csv')
    rows=list(csv.DictReader(io.StringIO(confirm(svc,req).data.decode('utf-8-sig'))))
    assert list(rows[0])==list(CSV_COLUMNS)
    assert rows[0]['business_name']=="'"+name
    assert rows[0]['industry']==r'\N' and rows[0]['contacts_json']==r'\N'
    assert rows[0]['score_lower']=='51.0' and rows[0]['score_upper']=='81.0'
    assert json.loads(rows[0]['evidence_json'])[0]['id']=='seed-one'


@pytest.mark.parametrize('dangerous',['=1+1','+91 12345','-1+1','@SUM(A1)','\ttext','\rtext','  =1+1','\ufeff+1',' \u200b@x','＝1+1'])
def test_spreadsheet_dangerous_prefixes(dangerous):
    assert safe_cell(dangerous)=="'"+dangerous


def test_null_and_numbers():
    assert safe_cell(None)==r'\N' and safe_cell(r'\N')==r'\\N'
    assert safe_cell('')=='' and safe_cell(0)==0 and safe_cell(-2.5)==-2.5


def test_strict_selection_and_bounds(engine):
    svc=ExportService(engine)
    with pytest.raises(ValidationError): ExportRequest(selection_mode='selected')
    with pytest.raises(ValidationError): ExportRequest(selection_mode='selected',opportunity_ids=['a','a'])
    with pytest.raises(ValidationError): ExportRequest(selection_mode='selected',opportunity_ids=['a'],filters=Filters())
    with pytest.raises(ValidationError): ExportRequest(selection_mode='selected',opportunity_ids=['x'+str(i) for i in range(51)])
    with pytest.raises(LookupError): svc.preview(ExportRequest(selection_mode='filtered',filters=Filters()))
    with pytest.raises(LookupError): svc.preview(ExportRequest(selection_mode='selected',opportunity_ids=['missing']))
    for i in range(51): add(engine,'c'+str(i))
    with pytest.raises(ValueError,match='Selection exceeds'): svc.preview(ExportRequest(selection_mode='filtered',filters=Filters()))


def test_cross_company_evidence_rejected(engine):
    op=add(engine); other=add(engine,'two')
    with engine.begin() as conn:
        conn.execute(text('DELETE FROM seed_evidence WHERE company_id=:c'),{'c':other.company_id})
        conn.execute(text('UPDATE seed_evidence SET company_id=:c WHERE id=:id'),{'c':other.company_id,'id':'seed-one'})
    with pytest.raises(ValueError,match='ownership'): ExportService(engine).preview(selected(op))


def test_read_only_and_atomic_no_overwrite(engine,tmp_path):
    op=add(engine); svc=ExportService(engine); req=selected(op)
    def dump():
        with engine.connect() as conn: return list(conn.connection.driver_connection.iterdump())
    before=dump(); payload=confirm(svc,req).data; assert dump()==before
    path=tmp_path/'example.json'; write_output(path,payload)
    with pytest.raises(FileExistsError): write_output(path,b'overwrite')
    assert path.read_bytes()==payload and not list(tmp_path.glob('.vsph-export-*'))


def test_campaign_contact_uses_exact_immutable_observation_not_current_view(engine):
    op = add(engine, contact=True)
    run = 'run-one'
    ref = op.evidence[1].model_copy(update={'id': 'campaign-observation-one', 'parent_id': run,
                                           'limitation': 'Recorded synthetic limitation.'})
    item = {'id': ref.id, 'company_id': op.company_id, 'kind': 'channel', 'value': 'sales@aster.test',
            'role_rank': 5, 'source_url': ref.source_url, 'attribution': 'Synthetic contact fixture',
            'captured_at': STAMP.isoformat(), 'first_observed_at': STAMP.isoformat(),
            'last_observed_at': STAMP.isoformat(), 'excerpt': SECRET,
            'relevance_reason': ref.observation, 'limitations': [ref.limitation]}
    assessment = op.model_copy(update={'evidence': [op.evidence[0], ref]})
    with engine.begin() as conn:
        conn.execute(text('UPDATE contact_runs SET supported_count=1 WHERE id=:id'), {'id': run})
        conn.execute(text('UPDATE opportunity_assessments SET snapshot_json=:payload WHERE id=:id'),
                     {'id': op.assessment_id, 'payload': assessment.model_dump_json()})
    service = ExportService(engine)
    req = selected(op, contacts=True)
    # A legacy run without a snapshot must not fall back to current contacts.
    missing = service.preview(req)
    row = missing['records'][0]
    assert row['contacts'] == [] and row['evidence'][1]['availability'] == 'missing'
    with engine.begin() as conn:
        conn.execute(text('INSERT INTO contact_run_snapshots(run_id,snapshot_json) VALUES (:id,:snapshot)'),
                     {'id': run, 'snapshot': json.dumps({'items': [item], 'unknown_items': []})})
    with pytest.raises(StalePreview):
        confirm(service, req, missing)
    preview = service.preview(req)
    row = preview['records'][0]
    assert row['contacts'][0]['value'] == 'sales@aster.test'
    assert row['contacts'][0]['id'] == ref.id
    assert row['evidence'][1]['availability'] == 'present'
    with engine.begin() as conn:
        conn.execute(text("UPDATE contacts SET value='info@aster.test' WHERE id='supported-one'"))
    assert json.loads(confirm(service, req, preview).data)['records'] == preview['records']
    # The real migration protects snapshots from deletion; keep that guard intact.
    with pytest.raises(IntegrityError, match='Contact run snapshot is immutable'):
        with engine.begin() as conn:
            conn.execute(text('DELETE FROM contact_run_snapshots WHERE run_id=:id'), {'id': run})
    assert json.loads(confirm(service, req, preview).data)['records'] == preview['records']

def test_native_xlsx_contains_safe_typed_cells(engine):
    from zipfile import ZipFile
    from xml.etree import ElementTree as ET
    name = '=HYPERLINK("https://example.invalid", "click") & नमस्ते'
    op = add(engine, name=name)
    svc = ExportService(engine)
    payload = confirm(svc, selected(op, format='xlsx'))
    assert payload.filename.endswith('.xlsx')
    assert payload.media_type == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    ns = {'x': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with ZipFile(io.BytesIO(payload.data)) as archive:
        assert archive.testzip() is None
        assert 'xl/workbook.xml' in archive.namelist()
        sheet = ET.fromstring(archive.read('xl/worksheets/sheet1.xml'))
    assert sheet.findall('.//x:f', ns) == []
    rows = sheet.findall('x:sheetData/x:row', ns)
    columns = [cell.findtext('x:is/x:t', namespaces=ns) for cell in rows[0]]
    cells = dict(zip(columns, rows[1]))
    assert columns == list(CSV_COLUMNS)
    assert cells['business_name'].attrib['t'] == 'inlineStr'
    assert cells['business_name'].findtext('x:is/x:t', namespaces=ns) == name
    assert cells['score_lower'].attrib['t'] == 'n'
    assert cells['score_lower'].findtext('x:v', namespaces=ns) == '51.0'
    assert cells['opportunity_id'].findtext('x:is/x:t', namespaces=ns) == op.id
    assert cells['contacts_json'].findtext('x:is/x:t', namespaces=ns) == r'\N'

def test_workbook_exact_null_text_crlf_and_usable_header():
    from zipfile import ZipFile
    from xml.etree import ElementTree as ET
    from vsph_leads.review_export.serialization import workbook
    ns = {'x': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with ZipFile(io.BytesIO(workbook([['name', 'unknown', 'formula', 'lines'], [r'\N', None, '  @SUM(A1)', 'line\r\nnext']]))) as archive:
        sheet = ET.fromstring(archive.read('xl/worksheets/sheet1.xml'))
    row = sheet.findall('x:sheetData/x:row', ns)[1]
    values = [cell.findtext('x:is/x:t', namespaces=ns) for cell in row]
    assert values == [r'\\N', r'\N', '  @SUM(A1)', 'line\r\nnext']
    assert sheet.find('x:sheetViews/x:sheetView/x:pane', ns).get('topLeftCell') == 'A2'
    assert sheet.find('x:autoFilter', ns).get('ref') == 'A1:D2'
    assert sheet.findall('.//x:f', ns) == []


def test_workbook_rejects_excel_cell_limit_without_truncation():
    from vsph_leads.review_export.serialization import workbook
    with pytest.raises(ValueError, match='CSV instead'):
        workbook([['data'], ['x' * 32768]])


def test_fifty_live_results_persist_all_public_observations(engine):
    """The persistence seam does not reintroduce a smaller model result cap."""
    from vsph_leads.discovery.service import DiscoveryService
    discovery = DiscoveryService(engine)
    leads = []
    for i in range(50):
        url = f'https://example.test/business/{i}'
        leads.append({'name': f'Business {i}', 'source_url': url, 'website': url,
                      'email': f'sales{i}@example.test', 'observed_at': STAMP.isoformat(),
                      'field_sources': {'name': [url], 'source_url': [url], 'email': [url]}})
    ids = discovery.import_live('fifty-results', 'businesses', 'fixture-provider', 'fixture-model', leads)
    assert len(ids) == len(set(ids)) == 50
    assert discovery.import_live('fifty-results', 'businesses', 'fixture-provider', 'fixture-model', leads) == ids
    for i, ident in enumerate(ids):
        saved = discovery.get(ident)
        assert saved.business_name == f'Business {i}'
        assert len(saved.source_details.observations) == 1
        observation = saved.source_details.observations[0].model_dump(mode='json')
        assert observation['live_details']['email'] == f'sales{i}@example.test'
        assert observation['live_details']['field_sources']['email'] == [leads[i]['source_url']]
