# TCT-004 — A2UI feasibility report

Date: 2026-12-07. Owner: @ThunderKhan. Base: 15fa8de3a3527906f7ef77348000b96741ac5678. Branch: tct/TCT-004-a2ui-feasibility. Review: pending.

## Executive summary

Recommendation 3: **defer A2UI production integration until the application and provider layer mature**. A narrow fixture gate is reproducible and passes its semantic/authorization checks; actual official SDK validation, rendering, browser comparison and provider evaluation remain unverified. The evidence does not establish that A2UI is incompatible or offers measurable user value. TCT-023 is not authorized; TCT-003 remains independent.

## Sources and candidate versions

Official references reviewed: https://a2ui.org/ ; https://a2ui.org/introduction/how-to-use/ ; https://developers.googleblog.com/en/a2ui-10-build-delightful-fast-reliable-agentic-experiences/ ; https://github.com/a2ui-project/a2ui ; https://pypi.org/project/a2ui-agent-sdk/ . Stable protocol 1.0 announced November 11, 2026. The source snapshot examined is aaf3b14ece0688a1818bd968cf2991ed85899d8e. Do not mix legacy v0.8/v0.9 wire contracts with 1.0.

| Item | Evidence |
| --- | --- |
| @a2ui/react and @a2ui/web_core | Source manifests declare 0.17.0, Apache-2.0; published npm metadata and runtime compatibility BLOCKED. |
| a2ui-agent-sdk | PyPI 0.13.0 (Dec 1, 2026); Python >=3.10; Apache-2.0 project; install BLOCKED. |
| React renderer dependencies | React/ReactDOM peer ^17, ^18, ^19 and Zod ^3.25.76; Node >=18; source dependencies include markdown-it, clsx, web_core and A2UI markdown adapter. |
| Web core dependencies | Lit, @lit/context, signals-core, Zod, zod-to-json-schema and validate-color in source manifest. |
| Python SDK dependencies | a2ui-core >=0.8,<0.9, antlr4-python3-runtime 4.13, jsonschema >=4, pydantic >=2.11, PyYAML >=6 in source pyproject. |
| Fixture frontend candidate | React/DOM 19.2.0, Zod 3.25.76, Vite 6.4.1; pins not resolved; transitive license audit and lockfile NOT RUN. |

Official source/docs describe catalog-derived model instructions, schema and topology validation, component implementations, message processing and native React rendering. Candidate uses createComponentImplementation, Catalog, MessageProcessor and A2uiSurface, with a Python CatalogConfig/validate_payload probe. These calls were researched but not executed; released-package API compatibility is unproven. No mandatory Gemini inference is inherent to the declarative protocol. Actual catalog instruction generation is NOT RUN.

## Architecture and scenarios

Trusted fictional records -> bounded fixture message -> server semantic gate -> official renderer candidate or conventional React fallback. Two host components: ResearchPlan and LeadComparison. Root-only createSurface, protocol version 1.0, catalog identifier https://vsph.example.invalid/catalogs/fixture/v1 (identifier only, never fetched). Catalog schema, gate and Zod contracts are manually maintained, creating drift risk; consolidate only after a verified SDK integration. No catalog functions, arbitrary content, network resources or generated execution authority. Both render modes reuse trusted React views, not generated business facts. The conventional path is selected on disabled, invalid, unsupported, interrupted, stale, generation-failed or assistant-unavailable modes. The static browser path still requires a successful frontend build.

A: manufacturing / North / business discovery; synthetic seed is the only approved source, no provider, cap 3 candidates and 0 requests, preview and one explicit draft confirmation. Scope and source choices are deliberately fixed; only the cap is editable. B: Aster Forge and Dune Tools fictional records, trusted identity, fit, health, confidence, contact and evidence IDs; blocked/unknown distinguished. C: static projection of same data for both scenarios; no research replay or side effect. The official renderer candidate is lazily imported; rendering failures fall back. It is not a verified A2UI POC yet.

VSPH research skills determine bounded research tasks; component catalogs describe permitted presentation; catalog-derived model instructions guide generation, not authorization. Provider capabilities determine output quality and structured generation, not permissions. Application policy remains authoritative. ConfirmDraft is a host-owned JSON action, not a verified official A2UI action-event roundtrip. No production mutations exist.

## Trust boundary

Server enforces exact message keys, known version/catalog/surface, one component, 4096-code-unit limit, scoped refs and evidence ownership; rejects extra properties/fabricated scores, arbitrary resources/code and update messages. Node server accepts loopback Host/Origin and bounded JSON bodies (8192 bytes); in-memory sessions limited to 128, TTL five minutes, random UUID; prior surface invalidated on replacement; one confirmation, explicit boolean, integer cap and event ID checked; no research start. CSP limits resource loading. Untrusted evidence text remains data. Gate tests cover malformed/version/catalog/component/property/reference/cross-company/nested/oversize/stale/replay/unauthorized/injection-shaped/failure conditions. Full protocol schema validation and real interrupted stream processing are NOT RUN (truncated payload simulation only; all incremental updates rejected). No authenticated user/session binding; surface IDs act as fixture bearer identifiers, and client-provided previous ID can invalidate another known surface. Rapid switching can leave sessions until TTL; fallback-to-generated replacement may reset unsaved form edits. Do not deploy or expose this server as production. Browser-side security, keyboard and error behavior remain unverified.

## Execution evidence

Linux sandbox, Node v22.16.0, npm 10.9.2, Python 3.13.5. Remote branch content was copied for dependency-free execution; verified Git blob hashes: gate.mjs 3fd688031878bcb23e21a8f58c2528510cc39698; gate.test.mjs ec6f1eae686190ce08a871e508bedc2988971992; server.mjs 2f96e98a769fc2194968c0559a5fa48cc933b305; benchmark.mjs a1e14ab198ebac9ce054169d7fc0f98d4da5cf1c; test_api.mjs 6689569f987eb9cfcf3dd9ef174acce9537014d2.

| Check | Outcome |
| --- | --- |
| node --check gate.mjs; node --check gate.test.mjs; node --check server.mjs | PASS |
| node gate.test.mjs | PASS, 32 checks |
| node server.mjs + node test_api.mjs | PASS: confirmation, replay, duplicate, foreign origin, 14 scenario/fallback combinations, stale/comparison actions |
| node benchmark.mjs | PASS, reduced gate only |
| npm view @a2ui/react version --fetch-retries=0 --fetch-timeout=5000 | BLOCKED, EAI_AGAIN registry.npmjs.org |
| python -m pip install --disable-pip-version-check --no-input --retries 0 --timeout 4 --target /tmp/tct004-sdk a2ui-agent-sdk==0.13.0 | BLOCKED, no matching distribution in execution environment |
| git ls-remote https://github.com/ThunderKhan/vsph-leads.git HEAD | BLOCKED, DNS; GitHub connector used |
| npm install / lockfile / npm run build | NOT RUN, registry blocker |
| Python SDK validation / catalog instruction generation | NOT RUN, package unavailable |
| Browser, screenshots, accessibility, external requests, narrow viewport | NOT RUN, no built frontend |
| Strict TypeScript/lint | NOT RUN; prototype uses JSX and syntax checks, no lint or strict TS configuration |
| Actual OpenAI/Ollama inference | NOT RUN, no authorization/resources |

No red-before-green execution captured. No independent review performed. Skills read: implement, tdd, verification-before-completion, code-review; CI action-audit skill inspected but not applicable. Repository required docs were retrieved, with relevant sections inspected; not every document was read in full in available context.

## Comparative benchmark

20,000 projections per mode in one warmed Node process, 1,000 warm-up iterations; performance.now wall-clock. Static: 73.403 ms total (3.67 microseconds/op). Generated-message semantic gate plus same projection: 118.628 ms (5.93 microseconds/op). Additional 45.225 ms / 20,000 (~2.26 microseconds/op), ~1.62x. Wire fixture 242 bytes, checksum 80,000. Process peak RSS 33,160 KiB (~32.38 MiB), combined modes, not per-mode memory and not browser/application/system peak. Single run, no statistical confidence. This is not model generation, official schema validation, UI first-render/update latency or a Windows benchmark. Bundle size, dependency footprint, actual model latency/tokens/cost/reliability and resource behavior on 4 GB Windows: NOT RUN. See README for exact reproduction.

## Provider and maintenance implications

OpenAI BYOK could generate bounded protocol JSON via suitable structured outputs; local Ollama could use schema-guided output where supported by the chosen model. Neither is established by this experiment. No real inference, external company data, API cost or downloaded local models. Provider capability detection, prompt/catalog versioning, strict validation, retry bounds and deterministic fallback are prerequisites. A two-component catalog offers little demonstrated advantage over conventional React; additional dependency, schema drift, action lifecycle, accessibility, error handling and constrained-hardware overhead are unresolved. Reconsider after core flows and provider contracts stabilize, after verified package/lockfile and official schema/render integration, comparative browser measurements and authorized provider reliability evaluation. No production dependency adoption.

## Handoff

See [prototype README](../../prototypes/a2ui/README.md) for Windows setup, test commands and screenshot generation. Human acceptance pending. One draft implementation PR; do not merge before review and disposition of outstanding gates. The reduced experiment is evidence, not a completed official SDK/renderer feasibility demonstration.
