"""Strict, versioned qualification rules; no policy or gate changes."""
import hashlib
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import text
from sqlalchemy.engine import Connection

from .scoring import DEFAULT_WEIGHTS, RUBRIC_VERSION, validate_weights

SCHEMAS = frozenset({'v1', 'qualification-rules-v1'})


def digest_content(content: dict) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode('utf-8')).hexdigest()


def validate_rule_content(content: dict, schema: str) -> None:
    if schema not in SCHEMAS or set(content) != {'rubric_version', 'weights'}:
        raise ValueError('Unsupported qualification rules schema or fields.')
    version = content['rubric_version']
    if not isinstance(version, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', version):
        raise ValueError('Invalid rubric version.')
    weights = content['weights']
    if not isinstance(weights, dict):
        raise ValueError('Qualification weights must be an object.')
    validate_weights(weights)
    if version == RUBRIC_VERSION and weights != DEFAULT_WEIGHTS:
        raise ValueError('The fixture rubric identifier is reserved for its original weights.')


class RuleWeights(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
    improvement_need: int
    service_fit: int
    commercial_potential: int
    contact_availability: int
    evidence_quality: int


class QualificationRulesSnapshot(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
    kind: Literal['qualification_rules'] = 'qualification_rules'
    id: str
    version: int = Field(ge=1)
    content_schema: str
    digest: str
    rubric_version: str
    weights: RuleWeights

    @model_validator(mode='after')
    def validate_snapshot(self):
        content = {'rubric_version': self.rubric_version, 'weights': self.weights.model_dump()}
        validate_rule_content(content, self.content_schema)
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', self.id) or digest_content(content) != self.digest:
            raise ValueError('Invalid qualification provenance or content digest.')
        return self


def approved_rules(conn: Connection) -> QualificationRulesSnapshot | None:
    # Migration tests reconstruct historical campaigns before knowledge existed.
    # Only explicitly known historical revisions can use that legacy behavior;
    # a missing table on a current/unknown revision must still fail closed.
    revision = conn.execute(text('SELECT version_num FROM alembic_version')).scalars().all()
    if revision in (['0009_campaign_journey'], ['0010_campaign_discovery'],
                    ['0011_campaign_children'], ['0012_contact_snapshots'],
                    ['0013_campaign_activation'], ['0014_campaign_browser']):
        return None
    rows = conn.execute(text("""
        SELECT id,version,content_schema,digest,content_json FROM knowledge_versions
        WHERE kind='qualification_rules' AND approval_status='approved'
        ORDER BY version DESC LIMIT 2
    """)).mappings().all()
    if not rows:
        return None
    if len(rows) != 1:
        raise ValueError('Multiple approved qualification versions; resolve before execution.')
    row = rows[0]
    content = json.loads(row['content_json'])
    validate_rule_content(content, row['content_schema'])
    return QualificationRulesSnapshot(id=row['id'], version=row['version'],
        content_schema=row['content_schema'], digest=row['digest'],
        rubric_version=content['rubric_version'], weights=RuleWeights.model_validate(content['weights']))
