# Agent Skill Integration Guide

**Status:** Imported; Git-level integrity verified, 2026-12-04.

## References inspected

- [CRM reference repository](https://github.com/ThunderKhan/crm-vsph/tree/c273c8afc3bc9f7ad569ca1a08881837d657fcfc): ENGINEERING.md, AGENTS.md, STATE.md (active ledger sections), docs/tickets/README.md, TEMPLATE.md, CRM-067 example, docs/AGENT_INFRASTRUCTURE.md and skills catalog.
- [No AI Slop Manifesto](https://www.slopmanifesto.com/): collective AIE Code Summit 2026 statement, used for quality/accountability principles.
- [Matt Pocock's skills](https://github.com/mattpocock/skills): upstream README reviewed for workflow and skill roles; not installed or executed.
- Reference skill entrypoints read from pinned CRM snapshot: grill-with-docs, to-tickets, implement, tdd, code-review, verification-before-completion, writing-for-agents. Their principles informed the local workflow; no application code or skill scripts executed.

## Verified import

- Import commit: [e930a3299e13dce05fbcf9cf61f589dd7577fd98](https://github.com/ThunderKhan/vsph-leads/commit/e930a3299e13dce05fbcf9cf61f589dd7577fd98).
- Reference: CRM pinned commit above. Complete non-truncated recursive Git trees compared; all 4,450 library blob paths, content hashes and file modes match; no missing, extra or differing files. 219 SKILL.md entrypoints in 22 categories; 219 provenance records. Catalog and installation report each resolve to the same 219 unique entrypoints; all 46 AGENTS.md routes exist. Installation report records zero warnings/failures (not a separate execution test).
- The import preserved non-library files compared with the engineering baseline 91aebc4913c262266cb36be1ecf1c6b4aee526fc (previous integrity audit). No skill scripts or installers executed. This is not a full license, security, dependency or runtime compatibility audit; review relevant vendored tooling before execution.
- Start each directed session with [START.md](../START.md); read only task-relevant skill entrypoints. For this bootstrap documentation change, writing-for-agents and verification-before-completion were read from the installed library.

## Import checklist (for authorized future import)

1. Confirm source repository/commit, destination branch and whether vendored licenses allow intended public redistribution. Inspect existing .agents before adding anything; preserve provenance, source licenses, relative paths, modes and reference files.
2. Count unique SKILL.md entrypoints and compare to catalog/installation report. Compare relative path, blob/hash and file mode against intended source snapshot, record mismatches and resolve deliberately.
3. Review nested instructions, example media, optional packages, binaries and scripts. Treat them as untrusted reference content, scoped to the vendored material. Never run install/launch scripts automatically. Do not add to application runtime dependencies, lint scans, build outputs, test discovery or packaging.
4. Verify relevant path routing in AGENTS.md; adapt if actual categories differ. If a tool cannot discover nested skills, read exact entrypoint manually. Read supporting references only when needed. No need to load every skill.
5. Record source commit, verified counts, discrepancies, license/compatibility findings, checks and import commit here or in a focused linked record. Do not claim full audit from count alone.

## Workflow configuration

Tracker: local Markdown under [docs/tickets](tickets/README.md), TCT IDs and one PR per ticket; [parallel rules](tickets/PARALLEL.md) coordinate shared paths. No duplicate GitHub issues or generic tracker config. Use approved scope, [glossary](GLOSSARY.md), [decisions](14_DECISIONS.md); skill suggestions never override authorization. Historical LEADS records retired.

Use grill-with-docs to clarify unresolved decisions, to-spec to consolidate approved discussion, to-tickets for coordinator-approved backlog changes, implement/tdd for authorized work, code-review for standards and spec, verification-before-completion for evidence. Consider improve-codebase-architecture only when actual code exists and observed design problems warrant scoped review. Keep human review and approval distinct from agent reviews. No automatic extra skill installation.
