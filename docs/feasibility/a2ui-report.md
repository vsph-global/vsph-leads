# TCT-004 — A2UI feasibility report

Date: 2026-12-07; Windows evidence updated 2026-12-08. Owner: @ThunderKhan. Base: 15fa8de3a3527906f7ef77348000b96741ac5678. Branch: tct/TCT-004-a2ui-feasibility. Review: coordinator accepted isolated feasibility results and documented limitations on 2026-12-08; independent review NOT RUN.

## Executive summary

**Conditional technical feasibility; defer production integration.** The official Python SDK and React renderer now pass the isolated Windows fixture checks, including fallback and bounded confirmation. Vite was patched and regression-tested; Zod retains a high-severity runtime dependency advisory with no demonstrated compatible patched version. Coordinator explicitly accepted the fixture-only risk at the final tested revision; no production authorization. User value, full browser resource cost and provider reliability remain unproven. TCT-023 is not authorized; TCT-003 remains independent.

## Sources and candidate versions

Official references reviewed: https://a2ui.org/ ; https://a2ui.org/introduction/how-to-use/ ; https://developers.googleblog.com/en/a2ui-10-build-delightful-fast-reliable-agentic-experiences/ ; https://github.com/a2ui-project/a2ui ; https://pypi.org/project/a2ui-agent-sdk/ . Stable protocol 1.0 announced November 11, 2026. The source snapshot examined is aaf3b14ece0688a1818bd968cf2991ed85899d8e. Do not mix legacy v0.8/v0.9 wire contracts with 1.0.

| Item | Evidence |
| --- | --- |
| @a2ui/react and @a2ui/web_core | Source manifests declare 0.17.0, Apache-2.0; published npm metadata and fixture runtime verified on Windows. |
| a2ui-agent-sdk | PyPI 0.13.0 (Dec 1, 2026); Python >=3.10; Apache-2.0 project; installed and schema/topology probe passed on Windows. |
| React renderer dependencies | React/ReactDOM peer ^17, ^18, ^19 and Zod ^3.25.76; Node >=18; source dependencies include markdown-it, clsx, web_core and A2UI markdown adapter. |
| Web core dependencies | Lit, @lit/context, signals-core, Zod, zod-to-json-schema and validate-color in source manifest. |
| Python SDK dependencies | a2ui-core >=0.8,<0.9, antlr4-python3-runtime 4.13, jsonschema >=4, pydantic >=2.11, PyYAML >=6 in source pyproject. |
| Fixture frontend candidate | React/DOM 19.2.0, Zod 3.25.76, Vite 6.4.6 after patch (initially 6.4.1); Windows installation and build passed; lockfile published and structurally reviewed; full transitive license audit NOT RUN. |

Official source/docs describe catalog-derived model instructions, schema and topology validation, component implementations, message processing and native React rendering. Candidate uses createComponentImplementation, Catalog, MessageProcessor and A2uiSurface, with a Python CatalogConfig/validate_payload probe. Windows SDK and browser tests executed these integrations successfully for the fixture; provider generation and full protocol coverage remain unproven. No mandatory Gemini inference is inherent to the declarative protocol. Actual catalog instruction generation is NOT RUN.

## Architecture and scenarios

Trusted fictional records -> bounded fixture message -> server semantic gate -> official renderer candidate or conventional React fallback. Two host components: ResearchPlan and LeadComparison. Root-only createSurface, protocol version 1.0, catalog identifier https://vsph.example.invalid/catalogs/fixture/v1 (identifier only, never fetched). Catalog schema, gate and Zod contracts are manually maintained, creating drift risk; consolidate only after a verified SDK integration. No catalog functions, arbitrary content, network resources or generated execution authority. Both render modes reuse trusted React views, not generated business facts. The conventional path is selected on disabled, invalid, unsupported, interrupted, stale, generation-failed or assistant-unavailable modes. The static browser path still requires a successful frontend build.

A: manufacturing / North / business discovery; synthetic seed is the only approved source, no provider, cap 3 candidates and 0 requests, preview and one explicit draft confirmation. Scope and source choices are deliberately fixed; only the cap is editable. B: Aster Forge and Dune Tools fictional records, trusted identity, fit, health, confidence, contact and evidence IDs; blocked/unknown distinguished. C: static projection of same data for both scenarios; no research replay or side effect. The official renderer candidate is lazily imported; rendering failures fall back. The Windows browser regression verifies this narrow A2UI POC.

VSPH research skills determine bounded research tasks; component catalogs describe permitted presentation; catalog-derived model instructions guide generation, not authorization. Provider capabilities determine output quality and structured generation, not permissions. Application policy remains authoritative. ConfirmDraft is a host-owned JSON action, not a verified official A2UI action-event roundtrip. No production mutations exist.

## Trust boundary

Server enforces exact message keys, known version/catalog/surface, one component, 4096-code-unit limit, scoped refs and evidence ownership; rejects extra properties/fabricated scores, arbitrary resources/code and update messages. Node server accepts loopback Host/Origin and bounded JSON bodies (8192 bytes); in-memory sessions limited to 128, TTL five minutes, random UUID; prior surface invalidated on replacement; one confirmation, explicit boolean, integer cap and event ID checked; no research start. CSP limits resource loading. Untrusted evidence text remains data. Gate tests cover malformed/version/catalog/component/property/reference/cross-company/nested/oversize/stale/replay/unauthorized/injection-shaped/failure conditions. Official SDK schema/topology validation passed for both valid fixtures; exhaustive protocol validation and real interrupted stream processing are NOT RUN (truncated payload simulation only; all incremental updates rejected). No authenticated user/session binding; surface IDs act as fixture bearer identifiers, and client-provided previous ID can invalidate another known surface. Rapid switching can leave sessions until TTL; fallback-to-generated replacement may reset unsaved form edits. Do not deploy or expose this server as production. Windows browser regression passed scripted keyboard confirmation, narrow layout, fallback, no external requests or page errors; this is not a complete accessibility or security audit.

## Execution evidence (initial Linux sandbox; historical blockers superseded by Windows results below)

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

20,000 projections per mode in one warmed Node process, 1,000 warm-up iterations; performance.now wall-clock. Static: 73.403 ms total (3.67 microseconds/op). Generated-message semantic gate plus same projection: 118.628 ms (5.93 microseconds/op). Additional 45.225 ms / 20,000 (~2.26 microseconds/op), ~1.62x. Wire fixture 242 bytes, checksum 80,000. Process peak RSS 33,160 KiB (~32.38 MiB), combined modes, not per-mode memory and not browser/application/system peak. Single run, no statistical confidence. This is not model generation, official schema validation, UI first-render/update latency or a Windows benchmark. Windows gate timing, combined Node RSS and build bundle sizes are recorded below; full browser memory, render latency and actual model latency/tokens/cost/reliability remain NOT RUN. See README for exact reproduction.

## Windows verification and security follow-up — 2026-12-08

Evidence source: developer-provided PowerShell transcripts, not an independently executed Windows session. Initial clean worktree HEAD `09ae090216ac4a7cfd0d73a01e43508ce61e14ec`; Node v22.16.0; Python 3.12 virtual environment; Playwright 1.57.0 and Chromium. Final regression ran on that revision plus local manifest change Vite 6.4.1 -> 6.4.6 and generated lockfile; final implementation revision published as `1fbfe32fa16a3787820301c97f4f5d9795fa6aaa` after documentation-only rebase.

| Command/check | Outcome |
| --- | --- |
| npm view @a2ui/react@0.17.0 / @a2ui/web_core@0.17.0 | PASS, Apache-2.0; React peer 17/18/19, Zod ^3.25.76 |
| npm install --ignore-scripts | PASS; initial audit 5 high entries |
| npm run check; npm test | PASS before and after patch; 32 checks |
| node server.mjs + node test_api.mjs | PASS before and after patch; 14 fallback cases, confirmation/replay/duplicate/origin/stale/comparison checks |
| Python pip install -r requirements-sdk.txt; python sdk_probe.py | PASS; a2ui-agent-sdk 0.13.0, a2ui-core 0.8.0; official schema/topology for plan and compare |
| npm run build | PASS before and after patch; 253 modules; 1.98 s / 2.04 s |
| python test_browser.py | PASS before and after patch; static/generated workflows, fallback modes, keyboard confirmation, narrow layout, no external requests/page errors |
| npm install --save-dev --save-exact vite@6.4.6 --ignore-scripts | PASS; one changed package; manifest diff only Vite pin |
| npm audit; npm audit --omit=dev | Both report 4 high entries after patch, all on Zod dependency chain; audit not clean |
| npm view @a2ui/react@latest version peerDependencies; npm view @a2ui/web_core@latest version dependencies; npm explain zod | Both latest 0.17.0 at time of check; Zod 3.25.76 required by root, renderer and web core |
| git status --short | Local package.json modified and package-lock.json untracked; no other changes reported |

Windows benchmark before Vite patch (gate-only, 20,000 operations/mode): static 80.2711 ms (4.014 us/op), generated gate 117.2254 ms (5.861 us/op), delta 36.9543 ms (1.848 us/op, 1.46x); 242-byte wire fixture, checksum 80,000, combined Node peak RSS 39,220 KiB (38.30 MiB). Not renderer timing or per-mode/browser/system memory; single run. Vite patch does not change the dependency-free gate, but benchmark was not rerun after patch.

Build output unchanged across patch: core JS 200.81 kB / 63.20 kB gzip, optional generated JS 398.00 kB / 105.07 kB gzip, CSS 1.13 kB / 0.58 kB gzip. Initial raw bytes 200,814 / 398,003 / 1,134 respectively. Generated chunk is lazy-loaded; build size is not a measured network or render latency. Browser script passed, but screenshot files have not been visually inspected here. No full browser memory measurement, manual assistive-technology review or actual OpenAI/Ollama calls.

### Residual security risk

Initial audit identified Vite/launch-editor advisories and Zod advisory [GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5) (oversized constrained collections may exhaust memory). The Vite pin was upgraded to 6.4.6; no Vite audit entry remains. The four remaining high entries are Zod and dependent A2UI packages (react, web_core, markdown adapter), not four independent application defects. Audit recommends a breaking renderer downgrade to 0.8.0; do not force-fix or override Zod to an unsupported major. No compatible patched A2UI release was demonstrated by the registry checks.

Accepted fixture-only risk (see exact-revision coordinator addendum below): loopback binding, synthetic data, 4,096-code-unit message cap, 8,192-byte HTTP body cap, exact root-only catalog/known references and bounded comparison arrays reduce exposure; they do not prove the advisory unreachable or remediate it. Do not expose the prototype, process real untrusted model output or integrate the dependencies into production. Reassess on a compatible upstream patch. No claim of clean audit or production security. The published lockfile was structurally reviewed and clean npm ci reproduction passed on Windows.

## Provider and maintenance implications

OpenAI BYOK could generate bounded protocol JSON via suitable structured outputs; local Ollama could use schema-guided output where supported by the chosen model. Neither is established by this experiment. No real inference, external company data, API cost or downloaded local models. Provider capability detection, prompt/catalog versioning, strict validation, retry bounds and deterministic fallback are prerequisites. A two-component catalog offers little demonstrated advantage over conventional React; additional dependency, schema drift, action lifecycle, accessibility, error handling and constrained-hardware overhead are unresolved. Reconsider after core flows and provider contracts stabilize, a compatible patched dependency path is verified, comparative browser resource measurements are collected and authorized provider reliability evaluation is performed. No production dependency adoption.

## Handoff

See [prototype README](../../prototypes/a2ui/README.md) for Windows setup, test commands and screenshot generation. Coordinator acceptance recorded below. Submit one implementation PR; maintainer merges manually after applicable PR checks. The Windows evidence demonstrates narrow official SDK/renderer feasibility, not production readiness. The Vite patch and lockfile are published; clean npm ci reproduction and combined-tree checks passed; coordinator disposition recorded below. Ticket is DONE on merge, not before.

## Publication and scope verification — 2026-12-08

Developer's commit/rebase/push completed with a clean worktree at `1fbfe32fa16a3787820301c97f4f5d9795fa6aaa`; independently matched remote branch via GitHub. Published lockfile blob `4803d4c9ef740aabc505fb086f55c05b407cf8b7`, lockfileVersion 3, root dependency pins match manifest, 90 non-root package records (including platform-specific optional packages), all have npm registry resolved URLs and integrity fields. Vite 6.4.6, A2UI React/web_core 0.17.0, markdown adapter 0.2.5, React/DOM 19.2.0 and Zod 3.25.76 confirmed. esbuild and fsevents have install-script metadata; installation used --ignore-scripts. This was structural review, not package-content verification or clean install execution; subsequent clean install passed below. Compared to original base, all 20 changed paths within write boundary; compared upstream main `f71e839e6eb89eacaf21266f8e814bd94f53a378` changes since same base, no overlapping paths. At this earlier publication point combined tree and applicable core suite had not run; superseded by the final evidence below.

## Final combined-tree verification and coordinator acceptance — 2026-12-08

Tested revision `6c9f799a0b689799156ca106e51843f410ceaa12`, incorporating upstream `f71e839e6eb89eacaf21266f8e814bd94f53a378` via conflict-free merge. Evidence: developer-provided Windows PowerShell transcripts. Remote HEAD independently matched the published tested revision before these documentation-only updates; comparison with current upstream shows zero commits behind and exactly 20 changed files, all within the ticket's write boundary. No shared production dependency or feature changes in the PR diff.

| Final command/check | Actual outcome |
| --- | --- |
| git merge upstream/main --no-edit | PASS, no conflicts |
| prototype npm ci --ignore-scripts | PASS, 40 packages installed; four known high audit entries remain |
| prototype npm run check; npm test | PASS, 32/32 checks |
| prototype npm run build | PASS, Vite 6.4.6, 253 modules, 1.93 s; bundle filenames/sizes unchanged |
| prototype npm run start; python test_browser.py | PASS, static/generated workflows, fallback modes, keyboard confirmation, narrow layout, no external requests/page errors |
| prototype node test_api.mjs | PASS, confirmation, replay/duplicate/origin rejection, 14 fallback cases, stale and comparison actions rejected |
| frontend npm ci --ignore-scripts; npm run build | PASS, 21 packages installed, zero npm audit vulnerabilities, TypeScript check and Vite build passed (809 ms) |
| uv sync --locked --extra test | PASS, CPython 3.12.10, 30 packages installed; hardlink fallback warning only |
| uv run --locked --extra test pytest -q | PASS, 5 passed, 1 Starlette/AnyIO deprecation warning, 25.27 s |
| git diff --check upstream/main...HEAD | PASS |
| git status --short | Clean after removing generated src/vsph_leads.egg-info/ |
| git push origin HEAD:tct/TCT-004-a2ui-feasibility | PASS; published tested revision |

Official Python SDK schema/topology probe passed earlier on Windows for both fixtures; SDK source and pin unchanged by upstream merge. Not rerun at final revision. Benchmark also from earlier unchanged gate code. Full browser render latency/peak memory, actual provider inference, official action-event roundtrip, real incremental streams, manual accessibility/visual review, full transitive license audit, strict prototype TS/lint and independent review remain NOT RUN/unverified; no red-before-green evidence, no full original bootstrap reading claim. The coordinator accepts these documented limitations for this synthetic experiment only; no assertion of production readiness or independent approval.

Coordinator @ThunderKhan explicitly stated on 2026-12-08 at published tested revision `6c9f799a0b689799156ca106e51843f410ceaa12`:

> I accept the TCT-004 feasibility results and documented residual risks for the isolated, loopback-only synthetic prototype. This acceptance does not authorize production A2UI integration, real provider inference, external deployment or TCT-023 implementation.

Disposition: conditional technical feasibility demonstrated; defer production adoption. Residual Zod advisory and fixture trust-boundary limitations accepted only for this exact tested isolated scope, not waived for future revisions or production. Core MVP unaffected; TCT-023 remains gated by affirmative production feasibility and assistant integration. No live research or model spend authorized. Single implementation PR, human merge only; DONE on merge.
