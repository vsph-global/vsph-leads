# Security, Privacy and Responsible Research Specification

**Version:** 0.3 | **Status:** Draft threat model and required controls | **Date:** 2026-12-07  
[Index](01_INDEX.md) · [TRD](04_TRD.md) · [Discovery](07_DISCOVERY.md)

## 1. Trust model

Trusted operator configures approved campaign/policy; external websites, search results, downloaded artifacts, model proposals and CSV imports are untrusted. Local browser/API is not inherently secure just because it binds to loopback. Model has no authority to grant permissions, alter budgets, reveal secrets or contact prospects. Public repository contains only documentation, code when authorized later, synthetic examples and nonsecret templates.

Assets: OpenAI/search credentials, local knowledge, prospect/contact records, source artifacts, model inputs, run state, exports and host availability. Threat actors: malicious website, compromised source, hostile browser tab, malformed input, misconfigured operator and vulnerable dependencies. Scope is non-invasive public research, not security testing of prospects.

## 2. Threats and controls

| Threat | Required control |
| --- | --- |
| SSRF/DNS rebinding | Public HTTP(S) crawler destinations only; validate DNS/IP, redirects and actual connection, block private/link-local/loopback/reserved IPs, enforce browser subresource egress |
| Prompt injection | Treat retrieved text as quoted data; validate every tool action against trusted policy and scope; no secret tools or arbitrary shell |
| Cross-site local API requests | Loopback binding, exact Host/Origin validation, same-origin production UI, anti-CSRF/local session token, strict development CORS |
| Credential leakage | OS credential store/env injection, redaction, no secrets in prompts/events/export/DB/public Git, mask settings responses |
| Untrusted HTML/script | Render extracted text and safe structured findings; sandbox browser, isolated contexts, never embed active downloaded HTML in privileged UI |
| Data exfiltration | Scope evidence access, explicit cloud-provider data disclosure, prohibit confidential query text, local-only inference cannot use remote model endpoints |
| Resource exhaustion | Time/page/token/byte limits, per-origin rate control, bounded queue/concurrency, decompress/body caps, artifact quota and cleanup |
| Path traversal | Managed artifact IDs, canonical paths inside data root, safe filenames, no model-selected arbitrary paths |
| CSV injection | Escape dangerous leading spreadsheet formula characters, test export |
| Duplicate or corrupted state | Transactions, idempotency keys, leases/fencing, restore validation |
| Dependency/supply chain | Lock versions, review dependencies, vulnerability/secret checks, least privilege; no arbitrary model installation via prompts |
| Unauthorized collection | Approved source register, privacy review, data minimization, source restrictions, manual review and deletion policy |

Network restrictions apply to fetches, redirects, browser requests, WebSockets, downloads and DNS/IPv6 variants; a URL validation regex alone is insufficient. Separate allowlisted local Ollama endpoint from arbitrary crawler access. Retain browser sandbox and isolate cookies/profiles; disable downloads and unsafe protocols. Never bypass TLS certificate errors for routine audit.

## 3. Model and source permissions

Tool allowlist enforced outside LLM. No terminal, code execution, arbitrary file access, credential retrieval, email sending, form submission, account login, payment, publishing or changes to external websites. Restrict search query and result scope. Model output schema validation is necessary but not sufficient: check semantic authority, entity and network scope.

OpenAI usage requires user-provided key and explicit cloud selection; explain that allowed business context may be transmitted to external provider. Review data handling and approved fields before pilot. Ollama local-only selection should use local installed models, not cloud-backed tags or remote inference. No silent fallback. Provider costs are budgeted; failed requests may incur charges, so retain ambiguous usage. Rotate/revoke compromised keys and redact any leaked content from traces.

## 4. Responsible source and contact use

Respect applicable law, site terms, robots/access rules, licenses, rate limits and source-specific restrictions. Public visibility does not automatically grant unrestricted reuse. Record source policy and review date. No bypass of authentication, paywalls, CAPTCHA or anti-bot restrictions; no proxy evasion or intrusive scans. Limit requests to reasonable public page observations. Stop on denial and report coverage limits.

Collect company-level business details and relevant public professional/business channels only when needed. Avoid private home addresses, private personal emails/phone numbers, sensitive traits, unrelated personal profiles and guessed addresses. No outreach in current scope. Provide provenance, freshness, deletion/correction mechanism and controlled exports. Applicable jurisdiction, lawful use and retention need VSPH review; this specification is not legal approval.

## 5. Data lifecycle and incident handling

Classify data and minimize retention. Proposed process: identify capture purpose, store minimal supported excerpts, restrict local data directory access, back up under operator control, delete on policy expiry or approved request, account for backups and derived exports. Exact retention periods and encryption requirements are open. OS credential store protects keys; SQLite/artifacts are not automatically encrypted at rest. Consider OS disk encryption and permissions; do not claim stronger protection than configured.

Incident response: stop affected run, disable source/provider, isolate artifacts, preserve redacted diagnostic evidence, revoke exposed credentials, correct data, assess scope and notify responsible VSPH owner. Resume only after policy and regression checks. Never commit operational incident content or real contact records to public Git.

## 6. Verification gates

Controlled negative tests: loopback/private IPv4/IPv6 and encoded IPs, redirects and DNS rebinding, browser cross-origin/subresource egress, malicious page instructions, HTML script rendering, CSRF/Host mismatch, oversized/decompressed response, path traversal, log/trace redaction, secret retrieval through model tool call, unsafe CSV fields and unauthorized paid call. Production source and legal review remain outstanding. No claim of tested security until controls are implemented and independently exercised.

## 7. Discovery, conversation and generated UI trust boundaries

- Treat queries, conversation, catalog messages and component events as untrusted; validate types, sizes, version, scope and resource caps. Web/model text is never policy.
- Allowlist components and typed actions; no arbitrary HTML/JS, executable expressions, remote resources or unrestricted URLs. Safe text/artifact rendering.
- Resolve evidence/score/contact IDs from authoritative records; reject unknown/cross-company IDs, stale scope, replay/duplicate mutation and forged approval. Generated UI grants no authority.
- Use same application services, Host/Origin/CSRF, preflight and explicit confirmation as fixed UI. Launch, paid budget, review/export, cancel and destructive confirmations remain deterministic; no action on render.
- Optional inference has explicit selected provider, approved minimal context and metered limits. Local-only cannot silently transfer data to cloud. No secrets or private reasoning in prompts/diagnostics; retention/deletion applies.
- Bound surfaces, depth, message sizes, updates and repair attempts; safe fallback if invalid/disconnected. Presentation failure never repeats research side effects.

See [generative UI](17_GENERATIVE_UI.md), [conversation](18_CONVERSATION.md). Verify controls before enabling.
