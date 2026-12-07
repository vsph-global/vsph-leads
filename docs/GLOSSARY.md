# Domain Glossary

Use these terms in tickets, contracts, code and user interfaces. Definitions are draft working vocabulary, not final business policy. Update through approved domain discussion; reference [PRD](03_PRD.md), [data](10_DATA.md) and [decisions](14_DECISIONS.md).

| Term | Meaning / distinction |
| --- | --- |
| Candidate | A discovered business hint not necessarily verified; not a qualified lead. |
| Company | Stable resolved business identity; aliases and domains may be multiple. |
| Discovery | Acquiring candidate records from permitted sources or operator seeds. |
| Source adapter | Bounded connector for one approved data source; not a model provider. |
| Website resolution | Establishing whether a domain belongs to a company; not_discovered is not confirmed missing. |
| Screen | Cheap deterministic first-pass checks. |
| Audit | Timestamped public-page observation under a documented environment. |
| Finding | A measured or observed issue/check result with evidence and coverage. |
| Signal | Business observation potentially relevant to a service; not proof of demand. |
| Evidence | Attributable source excerpt or measured artifact supporting a proposition. |
| Claim | Observed fact, inference or unknown with verification state. |
| Opportunity | Potential service fit supported by claims; not a confirmed customer. |
| Research-qualified | Passed deterministic business/evidence gates; still subject to human review. |
| Review | Human disposition independent of machine qualification. |
| Website health | Observed technical/UX condition and measurement coverage. |
| Opportunity score | Versioned fit/priority estimate or interval; not a purchase probability. |
| Confidence | Strength and freshness of evidence, separate from score. |
| Campaign | Operator-defined targeting, constraints and objective. |
| Run | Durable execution of one frozen campaign configuration. |
| Research job | Bounded investigation of one candidate within a run. |
| Harness | Runtime that manages authorized model/tool execution, state and budgets. |
| Provider | OpenAI cloud or local Ollama model adapter; not discovery source. |
| Tool | Typed permitted action implemented outside the model. |
| Checkpoint | Persisted state that enables safe recovery, not a promise of exactly-once remote calls. |
| Trace | Observable ordered execution events; not private model reasoning. |
| Baseline | Deterministic or fixed comparison used to test whether agent adaptation adds value. |
| Vertical slice | Narrow independently verifiable outcome through the layers it actually needs. |
| Ticket | Development work record, not an application research job. |
| Owner / reviewer | Human accountable implementer / other human assessing integration readiness. |

Ambiguous words to avoid: "lead" without qualification/review state; "verified email" without verification method; "offline" when live discovery needs network; "complete" without acceptance and review evidence; "agent" without distinguishing coding agent from application research runtime.

## Discovery-first vocabulary

| Term | Meaning |
| --- | --- |
| Research skill | Versioned trusted application capability selecting workflow, tools, limits and typed output; not arbitrary prompt. |
| Stored search | Deterministic lookup of stored intelligence, not new discovery. |
| Workspace | Query, filters, selected records and contextual presentation state. |
| Collection | Saved group, independent of qualification and review. |
| Intelligence canvas | Contextual summary, progress, details or comparison; no mandatory map. |
| Assistant | Optional conversational entry point to draft or explain within scope, not separate autonomous agent. |
| A2UI catalog | Allowlisted component/function definitions for optional presentation, not research permissions. |
| Surface | Bounded presentation instance, not canonical domain state. |

LEADS IDs refer to retired records; TCT-001 onward is the new development tracker. A shared-writer slot is a temporary coordination boundary for common files, not a permanent owner or claim PR.
