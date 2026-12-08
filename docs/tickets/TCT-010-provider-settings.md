# TCT-010 — Configure and preflight OpenAI and local Ollama

- Milestone: M3
- Track: Core
- Status: IN_REVIEW (registered integration; fresh Windows verification pending)
- Owner: @ThunderKhan
- Branch: `tct/TCT-010-provider-settings`
- Base: `3dbff55a4e9088aaed75200398c00d97659af190`
- Direct prerequisite: [TCT-003](TCT-003-seeded-discovery.md), accepted and merged.
- Integrated base: `6d5198eb486d477904d2742cf4f17359af736747`; TCT-009, TCT-011 and TCT-012 merged. Shared registrations serialized after merge.

## Outcome and write boundary

Operator can configure OpenAI BYOK or fixed-loopback Ollama, manage masked credential state, explicitly discover and select models and request bounded capability preflight. Actual flat paths: `src/vsph_leads/provider_settings/`, `frontend/src/provider-settings/`, `tests/features/provider-settings/`, this record. Shared edits limited to app/router, CLI and existing Discover registration. No live inference, research, business data transfer, automatic provider calls or fallback. Preserve TCT-008 preview-only DTO and registry.

## Contract and implementation

- Settings service v1 stores only nonsecret configuration beside the workspace DB, using an atomic replace and a process lock. OpenAI credential source explicitly selected: environment `OPENAI_API_KEY` or Windows Credential Manager through standard-library ctypes and the Win32 generic credential API; unavailable store fails closed. No Keyring dependency or lockfile change. Credential target is derived from the normalized resolved workspace settings path. Sidecar now appends the suffix to the complete DB filename to prevent same-stem workspace aliasing; experimental prior sidecars are not migrated. Environment changes can stale cached observations; no execution readiness is asserted. No plaintext fallback. Clear configuration does not remove the key; explicit removal is separate.
- Fixed-host native metadata transport, standard library only. OpenAI `GET /v1/models` with Bearer auth, Responses `POST /v1/responses` mocked structured output and function-call envelopes. Ollama `GET /api/tags`, `POST /api/show` and `POST /api/chat` native mock envelopes. JSON response cap 1 MiB, socket timeout 8 seconds and read deadline, no redirects/proxy/retry/fallback. DNS and header phases do not have an independently enforced absolute wall-clock deadline. Actual metadata disabled unless separately authorized and process explicitly starts with `VSPH_PROVIDER_METADATA_AUTHORIZED=1`. Actual inference hard-denied regardless of this flag. Do not set it for current verification.
- Ollama accepts exactly `http://127.0.0.1:11434`; reject cloud-marked or unknown models for selection. Positive GGUF metadata is *reported local*, not proof of daemon cloud-disabled execution. Actual `/api/show` probe is not invoked; live Ollama inference remains blocked until trustworthy local-only enforcement can be verified. No automatic installation/download.
- Provider status schema version 1, monotonic configuration revision, selected provider/model, credential presence, discovery status/evidence/time, model availability, capability results (`supported`, `unsupported`, `unknown`, `unavailable`; reported/tested/none; mocked/actual), reported context, vision, error codes, explicit preflight time. Never authorize execution from settings or cached evidence. Future TCT-013 must revalidate current provider and policy at its execution boundary.
- Feature-local router `/api/provider-settings`: GET status, PUT configure, PUT `/credential`, POST `/credential/remove`, POST `/clear`, POST `/discover`, PUT `/model`, POST `/preflight`. Same service through CLI `providers` parser and responsive Settings component. UI read on mount only; explicit save, discovery, selection, preflight, removal, clear. Real discovery is blocked by default, no fake lists. Errors sanitized; React key state cleared on submission/provider change. No browser persistent storage. API client uses existing CSRF session contract.

## Evidence

Linux reconstructed feature subset (not complete Git checkout); Python 3.13.5, pytest 9.0.2, FastAPI 0.128.2, Pydantic 2.13.5; Node 22.16.0, global TypeScript 5.8.3. Git clone failed DNS. Actual commands:
- `PYTHONPATH=src python -m pytest -q tests/features/provider-settings`: PASS 28 passed, 0.43 s, all synthetic, mock provider transport/connection constructors only.
- `python -m compileall -q src/vsph_leads/provider_settings tests/features/provider-settings`: PASS.
- `tsc --noEmit --strict --target es2022 --lib es2022,dom frontend/src/provider-settings/api.ts`: PASS, API client only.
- Tests cover native request/response shapes, local/remote model rejection, credential lifecycle and env, masked output, no plaintext, errors, explicit confirmation, shared service API and CLI, fixed-host transport, no redirect/proxy, response bounds, timeout, auth, rate limit, live inference denial. Initial missing-module red before green. Full app production security middleware and all app/M0/browser regressions NOT RUN. No real keys, provider calls, actual model costs, actual capabilities, hardware claims or screenshots. Full React build/DOM/keyboard/viewport tests NOT RUN. Human independent risk review pending. START and ticket read; required documents fetched with portions truncated, not all lines independently reviewed. Skills read: implement, tdd, verification-before-completion, security-threat-model (risk guidance only).

## Windows baseline and serialized integration

User-reported Windows evidence at `32023ad3e91b6d4df14f7e07523ca78bc614c5dc`: 28 focused passed (0.76 s); full regression 135 passed, 1 skipped, 1 dependency warning (93.52 s); clean working tree and diff check. Prior CLI smoke/typecheck/build passed. This is pre-registration evidence, not verification of the new revision. Skip reason not yet confirmed.

Register router and service in app lifespan, CLI in existing initialized workspace dispatch, Settings behind an explicit toggle in Discover. Native Windows generic credential backend and workspace identity tests added; actual OS roundtrip uses only synthetic temporary credentials and deletes them in finally. Production seam tests and browser verification must run on the new revision. No live calls, provider spend or merge authorized. Human review pending.

## Acceptance and verification

- [ ] Both providers, credential handling and local-only policy independently verified (focused mocked subset passes; Windows store and full production verification pending).
- [ ] Demonstrate highest public seam and run focused and existing regressions (feature-only API/CLI passed; production app/UI pending).
- [ ] Verify actual integrated diff, upstream compatibility, absence of unauthorized external effects (shared integration pending).
- [ ] Record tested revision and independent human review in this single PR (pending).

References: [OpenAI API](https://platform.openai.com/docs/api-reference), [OpenAI Responses](https://platform.openai.com/docs/api-reference/responses), [Ollama API](https://docs.ollama.com/api), [Ollama FAQ](https://docs.ollama.com/faq), [Keyring](https://pypi.org/project/keyring/25.7.0/).
