# M0 website audit feasibility — LEADS-033

Standalone Python 3.12+ standard-library fixture replay; no dependency installation, browser, sockets, live DNS or external HTTP client. It cannot audit real sites. `--url` must be an explicit synthetic `.test` HTTP(S) URL (default port, no userinfo). Same-origin redirect/navigation only. Responses inject DNS addresses, connected peer, HTTP status, UTF-8 body, content type, simulated duration and optional redirect location. The timestamp is the recorded fixture capture time, not a fresh live observation.

## Reproduce

From `spikes/m0/website/`:

```powershell
python --version
python -m unittest discover -s tests -v
python -m compileall -q audit.py tests
python audit.py --url https://shop.example.test/ --fixture fixtures/healthy.json
python audit.py --url https://shop.example.test/ --fixture fixtures/broken.json
python audit.py --url https://shop.example.test/ --fixture fixtures/blocked.json
```

Stdout is M0 interchange v1 JSON (see `fixtures/expected_broken.json`); stderr is a separate metrics JSON line: tool/Python version, simulated requests/duration/body bytes, actual local replay wall time, zero live requests. Wall time is not live website latency. Exit 0 means an audit document was produced, not that a website is healthy; invalid fixture/URL exits 2. Results are deterministic for identical fixture and limits; wall time is not. Evidence IDs are unique within each document and deterministic for the same input. No cross-probe imports.

## Coverage and limits

- A-01: recorded HTTP status/reachability. 401/403/429 blocked, missing replay unknown, non-success root status error, successful 2xx pass (HTTP only).
- A-04: sampled homepage static title/description/H1 heuristic, one nonempty title and description, at least one nonempty H1. No search ranking inference.
- A-07: labeled same-origin links in document order, deduplicated, up to five targets. Recorded 404/410 is a finding, access denial blocked, missing replay unknown, other failed statuses error. External or over-cap links not fetched; HTML base causes unknown. No complete site navigation claim.
- A-10: static labeled mail/telephone link, labeled contact/enquiry link or form with enquiry-related label/action. Does not submit or verify reachability/deliverability of a channel. Absence is limited to sampled static markup. CSS/JS visibility, dynamic content, malformed markup and semantic relevance require human/browser review; no business-intent conclusion.
- All other catalog checks explicitly not_run; required checks also not_run if homepage HTML unavailable, unknown when static body is unusable. No browser, HTTPS certificate, robots, performance, accessibility, technology or visual measurement.

Recorded public-only IP checks reject private/link-local/loopback/reserved/multicast, mapped IPv6 and mismatched peers; destination URL validation precedes replay. The DNS/peer simulation is not proof of real connection pinning, DNS rebinding defense, TLS or network egress enforcement. CLI input capped at 256 KiB and 50 records. Defaults: 3 redirects per fetch, 12 requests per run, 1 s simulated request / 5 s simulated total, 32 KiB response / 128 KiB total body, 5 sampled links, 128 markup nesting levels. No retries. No decompression or streaming network path; resource checks are simulated, not a production timeout mechanism. The parser does not execute scripts. Only synthetic fixtures and minimal evidence are committed.

Rollback: revert this isolated spike and ticket change; no migration, external effects or shared contract changes. Independent review and future M0 cross-probe joining remain separate.

Historical IDs in this README refer to retired records only. See [M0 feasibility](../../../docs/M0_FEASIBILITY.md) for the surviving contract and outstanding gates.
