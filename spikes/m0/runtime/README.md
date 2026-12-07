# M0 bounded model/tool experiment — LEADS-004

Standalone Python 3.11+ standard-library spike. No model SDK, network, credential, database, browser, root manifest or other spike is needed. Both providers are **scripted mocks**, not tested OpenAI/Ollama installations. This proves a narrow runtime contract, not model reasoning quality or actual provider compatibility.

From this directory (PowerShell or POSIX shell):

```text
python -m unittest discover -s tests -v
python runtime.py --fixture fixtures/audit.json --provider openai --checkpoint .local/openai.json
python runtime.py --fixture fixtures/audit.json --provider ollama --checkpoint .local/ollama.json
```

Use a different checkpoint path for each new experiment. With the same fixture, script, provider and limits, repeating the command resumes an interrupted run or returns the immutable stored terminal result. Do not share a checkpoint between simultaneous processes. Keep checkpoints in `.local/` or an operator-controlled temporary directory, never in Git.

## Contract and boundaries

- Input: the M0 audit fixture-only v1 interchange in `docs/M0_FEASIBILITY.md`, with `schema_version`, `candidate_id`, `website_url`, and observations carrying unique `evidence_id`, `check_id`, audit `status`, `source_url`, UTC `captured_at`, `excerpt` or `measured_value`, and `limitations`. Extra producer fields are tolerated; an optional per-observation candidate ID must match. The fixture contains synthetic A-06 mobile overflow, A-07 blocked navigation, and A-01 passing reachability observations.
- The mock OpenAI Responses envelope uses a single `function_call` with JSON-string arguments or a `message/output_text`; the Ollama chat envelope uses a single `message.tool_calls` with object arguments or `message.content`. These are deliberately small mocked subsets, not SDK adapters. `--script path.json` accepts a list of those wire responses. Without it, a deterministic four-response script runs search, fetch, lookup, then assessment. No real inference or adaptive decision quality is established.
- Runtime validates a strict action argument allowlist and candidate scope before any tool invocation. Fake search returns the synthetic website hint, fake fetch returns scoped available evidence IDs, and lookup captures selected existing evidence IDs. Only captured observations with `finding` status can support findings. Unknown/blocked/error/not-run remain unknown; uncollected observations are marked not run. Purchase intent is always unknown. Text is data, never executable.
- Final JSON: `schema_version`, `candidate_id`, `provider`, `provider_mode`, operational `status`, `stop_reason`, `findings` (check ID and evidence IDs), `evidence_ids`, `unknowns`, `tool_results`, and mock `usage`. No score, opportunity qualification, actual billing or contact claim. Output is suitable for the fixture-only integration adapter; the shared input contract remains unchanged. `fixtures/expected_openai.json` is the observed synthetic default result.
- Runtime enforces maximum model decisions, tool reservations and consecutive no-progress steps (defaults 8/12/2, hard action caps of 100), one action per decision, and bounded JSON/checkpoint sizes (256 KiB). Invalid model output stops immediately (no repair or fallback). CLI exit codes: 0 completed, 1 partial stop, 2 input/checkpoint failure, 75 injected interruption.
- A single-writer JSON checkpoint stores the immutable configuration fingerprint, decision/tool counters, pending intent, unique captured IDs, tool results and terminal result. A temporary file is flushed/fsynced then atomically replaced. Replay of a pending fake read does not increment the reserved tool count or duplicate captured IDs; committed results are reused. SHA-256 detects accidental checkpoint modification, not deliberate tampering by a local writer. The spike does not implement concurrent writer locking, worker leases, directory fsync for sudden power loss, live network deadlines, remote billing reconciliation, or production cancellation/recovery.

## Fault injection

Use distinct paths for these examples:

```text
python runtime.py --fixture fixtures/audit.json --provider openai --checkpoint .local/recover-before.json --interrupt-before-commit 3
python runtime.py --fixture fixtures/audit.json --provider openai --checkpoint .local/recover-before.json
python runtime.py --fixture fixtures/audit.json --provider openai --checkpoint .local/recover-after.json --interrupt-after-tool 3
python runtime.py --fixture fixtures/audit.json --provider openai --checkpoint .local/recover-after.json
python runtime.py --fixture fixtures/audit.json --provider openai --checkpoint .local/budget.json --max-tool-calls 1
```

The injected interruption returns 75; rerunning without the injection flag returns the same terminal assessment with three reserved tool calls and four mock model decisions. Budget exhaustion returns 1 and a structured stop reason. The suite also tests malformed and unauthorized actions, cross-candidate and uncaptured evidence, blocked/pass evidence rejection, zero model budget, no progress, corrupted checkpoint and immutable provider/budget selection.

## Integration and limitations

Future M0 integration alone joins producer fixtures and reconciles candidate identities. Preserve this input shape and explicit unknown/stop semantics; use an adapter if the integration needs a richer report. No real hardware/provider preflight, website/source coverage, latency/RAM or production readiness conclusion follows from these mock runs. Independent human review and actual Windows checkout verification remain required. See [historical record](https://github.com/vsph-global/vsph-leads/blob/a1df24f23131595b8b5ea3f0467404991356cab2/docs/tickets/LEADS-004-bounded-research-spike.md) for execution evidence.

Historical IDs in this README refer to retired records only. See [M0 feasibility](../../../docs/M0_FEASIBILITY.md) for the surviving contract and outstanding gates.
