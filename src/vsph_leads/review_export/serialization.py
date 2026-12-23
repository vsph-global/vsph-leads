"""Flat CSV projection of the same allowlisted records used for structured JSON."""
import csv
import io
import json
import re
from zipfile import ZIP_DEFLATED, ZipFile
from xml.sax.saxutils import escape
import unicodedata
from typing import Any

from .contracts import MAX_EXPORT_BYTES

NULL = r'\N'
CSV_COLUMNS = (
    'opportunity_id', 'assessment_id', 'company_id', 'business_name', 'website_url',
    'industry', 'city', 'region', 'country', 'service_id', 'service_label', 'outcome',
    'priority', 'score_lower', 'score_upper', 'factor_coverage', 'confidence', 'sales_intent',
    'human_review', 'saved', 'evidence_json', 'evaluated_at', 'rubric_version',
    'mapping_version', 'policy_version', 'contact_availability', 'contacts_included',
    'contacts_json', 'scope', 'limitations_json', 'qualification_rules_json',
)


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def safe_cell(value: Any) -> str | int | float:
    """Escape text, not numbers. Apostrophe is an explicit text marker.

    Protect leading formula tokens after whitespace/format/control characters as
    well as cells beginning with a control character. Backslash escapes the
    reserved null marker; literal text cannot be confused with unknown.
    """
    if value is None:
        return NULL
    if type(value) in (int, float):
        return value
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if not isinstance(value, str):
        value = canonical(value)
    if value.startswith('\\'):
        return '\\' + value
    prefix = 0
    while prefix < len(value) and (value[prefix].isspace() or unicodedata.category(value[prefix]) in ('Cc', 'Cf')):
        prefix += 1
    if ((prefix < len(value) and value[prefix] in '=+-@＝＋－＠')
            or any(unicodedata.category(c) in ('Cc', 'Cf') for c in value[:prefix])
            or any(c in '\t\r\n' for c in value[:prefix])):
        return "'" + value
    return value


def csv_row(record: dict[str, Any], include_contacts: bool) -> list[Any]:
    company, review = record['company'], record['review']
    return [record['opportunity_id'], record['assessment_id'], company['id'],
            company['business_name'], company['website_url'], company['industry'], company['city'],
            company['region'], company['country'], record['service_id'], record['service_label'],
            record['outcome'], record['priority'], record['lower'], record['upper'], record['coverage'],
            record['confidence'], record['sales_intent'], review['disposition'], review['saved'],
            record['evidence'], record['evaluated_at'], record['rubric_version'], record['mapping_version'],
            record['policy_version'], record['contact_availability'], include_contacts, record['contacts'],
            record['scope'], record['limitations'], record.get('qualification_rules')]


def serialize(document: dict[str, Any], format: str) -> bytes:
    if format == 'json':
        data = canonical(document).encode('utf-8')
    elif format == 'csv':
        stream = io.StringIO(newline='')
        writer = csv.writer(stream, lineterminator='\r\n')
        writer.writerow(CSV_COLUMNS)
        for record in document['records']:
            writer.writerow([safe_cell(value) for value in csv_row(record, document['selection']['include_contacts'])])
            if stream.tell() > MAX_EXPORT_BYTES:
                raise ValueError('Export exceeds byte limit')
        data = stream.getvalue().encode('utf-8-sig')
    elif format == 'xlsx':
        data = workbook([CSV_COLUMNS, *(csv_row(record, document['selection']['include_contacts']) for record in document['records'])])
    else:
        raise ValueError('Unsupported export format')
    if len(data) > MAX_EXPORT_BYTES:
        raise ValueError('Export exceeds byte limit')
    return data

class ExcelCellTooLong(ValueError):
    """The workbook cannot preserve a cell in Excel's native text limit."""


def workbook(rows: list[Any]) -> bytes:
    """Native Open XML spreadsheet, with all untrusted strings as inline text."""
    spreadsheet = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    package_rel = 'http://schemas.openxmlformats.org/package/2006/relationships'

    def column(col: int) -> str:
        name = ''
        while col:
            col, digit = divmod(col - 1, 26)
            name = chr(65 + digit) + name
        return name

    def cell(value: Any, col: int, row: int) -> str:
        ref = column(col) + str(row)
        if type(value) in (int, float):
            return f'<c r="{ref}" t="n"><v>{value}</v></c>'
        if isinstance(value, bool):
            return f'<c r="{ref}" t="b"><v>{int(value)}</v></c>'
        if value is None:
            value = NULL
        elif isinstance(value, str):
            if value.startswith('\\'):
                value = '\\' + value
        else:
            value = canonical(value)
        if len(value.encode('utf-16-le')) // 2 > 32767:
            raise ExcelCellTooLong('Some evidence exceeds Excel’s cell limit. Export CSV instead.')
        # XML 1.0 excludes these code points. Never emit a formula element.
        value = escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]', '�', value)).replace('\r', '&#13;')
        return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{value}</t></is></c>'

    sheet_rows = []
    size = 0
    for row, values in enumerate(rows, 1):
        content = f'<row r="{row}">' + ''.join(cell(value, col, row) for col, value in enumerate(values, 1)) + '</row>'
        size += len(content.encode('utf-8'))
        if size > MAX_EXPORT_BYTES * 4:
            raise ValueError('Export exceeds byte limit')
        sheet_rows.append(content)
    widths = []
    for col, heading in enumerate(rows[0], 1):
        width = min(48, max(14, len(str(heading)) + 3, *(min(48, len(str(row[col - 1])) + 2) for row in rows[1:])))
        widths.append(f'<col min="{col}" max="{col}" width="{width}" customWidth="1"/>')
    extent = f'A1:{column(len(rows[0]))}{len(rows)}'
    parts = {
        '[Content_Types].xml': '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        '_rels/.rels': f'<Relationships xmlns="{package_rel}"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        'xl/workbook.xml': f'<workbook xmlns="{spreadsheet}" xmlns:r="{rel}"><sheets><sheet name="Leads" sheetId="1" r:id="rId1"/></sheets></workbook>',
        'xl/_rels/workbook.xml.rels': f'<Relationships xmlns="{package_rel}"><Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        'xl/worksheets/sheet1.xml': f'<worksheet xmlns="{spreadsheet}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>{"".join(widths)}</cols><sheetData>{"".join(sheet_rows)}</sheetData><autoFilter ref="{extent}"/></worksheet>',
    }
    result = io.BytesIO()
    with ZipFile(result, 'w', compression=ZIP_DEFLATED) as archive:
        for path, content in parts.items():
            archive.writestr(path, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + content)
    return result.getvalue()
