# Data, Evidence and Qualification Specification

**Version:** 0.3 | **Status:** Conceptual schema and draft business rules | **Date:** 2026-12-07  
[Index](01_INDEX.md) · [PRD](03_PRD.md) · [TRD](04_TRD.md)

## 1. Principles

Local SQLite plus managed artifacts. Structured entities and immutable historical observations are authoritative; rendered reports and model summaries are derived. Use stable opaque IDs, UTC timestamps, versioned configuration, foreign keys, transactions and migration history. No real lead database, credentials or confidential VSPH information in public Git. Unknown is first-class; distinguish source absence, collection failure and not investigated.

## 2. Logical relationships

```mermaid
erDiagram
  CAMPAIGN ||--o{ RUN : launches
  RUN ||--o{ RESEARCH_JOB : contains
  RUN ||--o{ DISCOVERY : records
  COMPANY o|--o{ DISCOVERY : resolves
  COMPANY ||--o{ WEBSITE : has
  COMPANY ||--o{ RESEARCH_JOB : investigated
  WEBSITE ||--o{ AUDIT : observed
  RUN ||--o{ AUDIT : captures
  AUDIT ||--o{ FINDING : contains
  COMPANY ||--o{ SIGNAL : exhibits
  COMPANY ||--o{ CONTACT : has
  COMPANY ||--o{ OPPORTUNITY : has
  RUN ||--o{ OPPORTUNITY : produces
  OPPORTUNITY ||--o{ REVIEW : receives
  RUN ||--o{ RUN_EVENT : emits
  RESEARCH_JOB ||--o{ TOOL_ATTEMPT : attempts
  EVIDENCE ||--o{ CLAIM_EVIDENCE : supports
  OPPORTUNITY ||--o{ CLAIM : contains
  CLAIM ||--o{ CLAIM_EVIDENCE : links
  ARTIFACT o|--o{ EVIDENCE : backs
```

Unresolved candidates may exist without Company; ResearchJob may instead reference candidate until verified (diagram simplifies that relation). Additional typed evidence join tables connect findings, signals, contacts and identity observations. Exact DDL and constraints are not finalized.

## 3. Entity contracts

| Entity | Required logical fields |
| --- | --- |
| Campaign | ID, name, target filters, source/model defaults, budget, revision |
| Run | ID, campaign revision, frozen configuration, model, knowledge/rule/tool versions, timestamps, status, stop reason, counters |
| ResearchJob | ID, run/candidate or company, operational state, outcome, attempt, lease/fencing token, checkpoint |
| Company | ID, canonical name, identity state, known location/industry, created/updated |
| Discovery / Alias | ID, source identity, query, observed name/domain/location, resolved company nullable, provenance |
| Website | ID, company, URL/canonical host, resolution state, last verified |
| Audit / Finding | ID, site, run, check/version, raw metric, status/severity, environment, coverage, evidence |
| Signal | ID, company, type, source date, observed date, confidence and provenance |
| Evidence | ID, source URL, captured_at, published_at nullable, excerpt, artifact/hash, check/tool version, license/attribution |
| Artifact | ID, managed path, MIME, bytes, hash, capture/retention class |
| Claim | ID, opportunity, proposition, kind (observed/inferred/unknown), verification status |
| Opportunity | ID, company, run, service ID, score components/version, confidence, intent, rationale, machine qualification |
| Contact | ID, company, role/name if public and relevant, channel/profile, source, verification state and freshness |
| Review | ID, opportunity, disposition, reason, timestamp, local operator label |
| RunEvent / ToolAttempt | ID, run/job, sequence or attempt key, type, state, usage, redacted output refs |
| KnowledgeVersion / PolicyVersion | ID, version, content digest, schema and approval status |
| ProviderSettings | ID, provider, model/endpoint, limits, opaque secret reference only |

Use unique idempotency key per run/job/action attempt, unique run event sequence and conservative canonical identity constraints. Avoid uniqueness on company name or bare domain alone. Keep raw normalized discovery records and merge decisions. Artifact publication is atomic at file level; DB/filesystem transaction cannot be truly atomic together, so reconcile missing/orphan files safely.

## 4. Evidence and claims

Evidence must be attributable, scoped to entity and timestamped. A source link alone is insufficient if the claim is not supported by content. Capture a concise relevant excerpt or measured check artifact, hash and context. A hash protects integrity, not truth. Distinguish firsthand official statement, independent public source, technical observation and unverified third-party listing. Multiple copies of the same announcement are not independent corroboration.

Claim statuses: supported, contradicted, insufficient, stale, not_applicable. Observations should be directly traceable. Inferences label assumptions and uncertainty. Unknown purchase intent remains unknown. If a source disappears, preserve permitted minimal evidence and mark current verification unavailable; honor deletion/retention policy. Never manufacture sources, people, emails or metrics.

## 5. Qualification and scoring

Eligibility gates: verified business identity, in-scope service, at least one material supported issue or explicit request, valid evidence IDs and no exclusion/security-policy violation. A missing domain does not require an audit to qualify an evidence-backed website-creation opportunity, but not_discovered alone needs corroborated business context and review. Distinguish research-qualified from human-approved. Lack of contact does not by itself make an opportunity irrelevant.

Experimental opportunity factors retained from PRD: improvement need 30%, VSPH service fit 30%, commercial potential 20%, contact availability 10%, evidence quality 10%. Each applicable factor uses versioned 0–100 rubric and source links. Unknown factor handling proposed: do not fabricate a value; calculate a lower and upper possible score using unknown factor bounds 0–100 and show coverage. Rank conservatively by lower bound, then evidence confidence and recency; if all known, interval collapses. Initial bands: high priority if lower bound >=80 and all gates pass; review if uncertainty spans threshold or lower bound >=60; low priority when upper bound <60; inconclusive when gates cannot be verified. These thresholds and weights require calibration. No probability-of-sale interpretation.

Confidence labels: high when relevant direct evidence is fresh and consistent; medium when adequate but limited; low when weak or contradictory; unknown when not tested. Exact freshness and independence criteria are policy-specific. Website health is a separate audit measure; no derived opportunity number can override explicit evidence gaps.

Contact ranking: relevant decision authority/service relation, official/public source quality, recency, channel availability. No inferred personal email or deliverability claim. Store only necessary business information.

## 6. Export and lifecycle

CSV provides flat lead summary with stable IDs, review state, score/range, confidence, core evidence URLs and contact channels. JSON includes structured linked evidence, audit findings, provenance, version metadata and unknowns. Export selection and attribution policy respected; protect spreadsheet formula injection; exclude secrets, internal traces and raw artifacts by default. Reports contain actual discovered/qualified/rejected/unknown counts, stop reason and resource usage. No forced target completion.

Data classes: operational configuration, business/contact records, evidence artifacts, traces, exports, credentials. Credentials exclusively OS store/env, not DB backup. Retention intervals not approved; draft defaults should be conservative and configurable, with deletion/backup policy reviewed before live collection. Deletion must account for references, cached artifacts and backup copies; preserve minimal nonpersonal tombstones only where justified. Restore verification checks migrations, references and hashes.

## 7. Workspace and optional presentation state (v0.3, conceptual)

| Entity / view | Proposed fields and rules |
| --- | --- |
| Skill version | Stable ID/version, schema refs, tool/policy/capability refs, caps; frozen run reference |
| Search read model | Canonical company/opportunity IDs, facets, order, scope/as-of; derived, not second source of facts |
| Collection/membership | ID, name, member entity ID, timestamps; unique membership separate from qualification/review |
| Workspace preference | Query, facets, sort, selection and view; ephemeral client state first, durable only if approved |
| Conversation/turn | Optional local ID, scoped entity/run refs, bounded messages/drafts, timestamps, provider/usage |
| Presentation surface | Ephemeral ID, catalog/protocol version, scoped references, minimal redacted diagnostics |

No duplicated raw evidence, secrets or private reasoning. Server resolves IDs, rejects cross-scope/stale mutations. Collection removal does not delete company; conversation deletion does not delete audit evidence. Define retention, migrations, backup/restore and deletion before durable optional features. Exact schema open. Preserve M0 contract in [feasibility](M0_FEASIBILITY.md).
