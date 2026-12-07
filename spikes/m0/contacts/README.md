# LEADS-034 — Synthetic contact research probe

Standalone Python 3.12+ standard-library experiment. No network, model, SMTP, storage, or other probe imports.

## Run

From this directory:

```sh
python -m unittest discover -s tests -v
python -m compileall -q contacts.py tests
python contacts.py --fixture fixtures/positive.json
python contacts.py --fixture fixtures/ambiguous.json
python contacts.py --fixture fixtures/missing.json
```

The CLI returns JSON on stdout, exit 0 for valid fixtures (including unknown), exit 2 for invalid/unavailable input. The public Python seam is `extract(document)`; invalid input raises ValueError for supported fixture input types.

## Input and interpretation

Use fictional synthetic data only. The fixture declares a `synthetic-...` candidate ID, explicit ASCII company name, synthetic `.test` website URL and UTC capture time, and up to 16 page records. Each page carries its own candidate ID, source URL, UTC capture time, format (`text` or `html`) and supplied content. Only pages matching both the candidate ID and exact website origin contribute. No source is fetched or authenticated. Capture timestamps are supplied fixture data, not actual clock readings.

This intentionally narrow experiment recognizes complete text lines or static HTML blocks in these forms:

- `Example Shop business enquiries: sales@shop.example.test` (also accepts `business inquiries`).
- `Example Shop public role: Owner`.

The company prefix must match. Only same-host generic role mailboxes (sales, business, enquiries, inquiries, contact, info, hello) and explicitly allowlisted role titles are returned. Names, private or guessed emails, phone numbers, link targets, forms, and arbitrary natural-language inference are excluded. Script/style/quoted/code and explicitly hidden markup is omitted; malformed nesting and self-closing non-void HTML elements are rejected under the strict fixture parser. Valid self-closing void elements remain accepted. Table cells, rows and other table blocks preserve separate evidence boundaries; a complete claim inside one cell is eligible, but labels and values in different cells are not joined. This is not a browser, CSS visibility check or proof that a source really belongs to a company. A deliberately deceptive page can still publish a false explicit label; the synthetic fixture association is an input assumption.

## Output and deterministic policy

M0 v1: `schema_version`, `candidate_id`, `contacts`. Each supported observation contains `status: supported`, a `channel` or `role`, `source_url`, `captured_at`, `excerpt`, `relevance_reason`, and `limitations`. A supported observation means the literal rule matched supplied evidence, not that the contact is independently verified. An unknown observation contains no contact value; its excerpt is a diagnostic, not a quotation. Ambiguous/unsupported labelled values are omitted and produce an unknown per source, even if another label succeeds. If no matching source was examined, the unknown uses the fixture target URL/time, explicitly labelled as metadata, not a source capture.

Normalize case and whitespace; deduplicate by field and normalized value within one candidate. Prefer newest capture, then lexicographically smallest source URL and excerpt. Rank roles by owner/founder/managing director, digital/marketing heads, marketing/business development managers, operations manager, then generic mailbox; ties alphabetical. Unknowns follow supported rows, ordered by URL. This is a synthetic relevance heuristic, not production ranking or purchase intent. `expected_positive.json` is a literal expected output. The other fixtures demonstrate ambiguous/private/irrelevant and missing cases.

Bounds: 256 KiB CLI fixture and total content, 32 KiB per page, 16 pages, 64 nested HTML tags, 512 text blocks per page. Duplicate JSON keys and non-standard JSON constants (`NaN`, `Infinity`, `-Infinity`) are rejected. No resource benchmark or production security guarantee is inferred.

## Privacy and limitations

Only minimal matched evidence is emitted; rejected values are never echoed in unknown observations. Do not provide real personal or prospect data. Public visibility is not permission to collect/reuse. Source permissions, lawful use, retention periods, deletion/backup policy and encryption requirements remain subject to VSPH approval. No live contact verification, deliverability, freshness or real-world recall/precision claims. No phone/form channel, named person, JS rendering, mailto-only or unrestricted language parsing; these intentionally conservative limitations may reduce recall. No cross-probe joining; future M0 integration owns that work. No production readiness claim.

Historical IDs in this README refer to retired records only. See [M0 feasibility](../../../docs/M0_FEASIBILITY.md) for the surviving contract and outstanding gates.
