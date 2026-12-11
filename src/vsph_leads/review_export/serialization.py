"""Flat CSV projection of the same allowlisted records used for structured JSON."""
import csv
import io
import json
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
    else:
        raise ValueError('Unsupported export format')
    if len(data) > MAX_EXPORT_BYTES:
        raise ValueError('Export exceeds byte limit')
    return data
