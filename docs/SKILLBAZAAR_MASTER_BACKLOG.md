# Skillbazaar.pk — Master Backlog (Single Source of Truth)
Version: 1.1 | Updated: 2026-11-24 | Status: DRAFT for PO ratification (platform change GCP to AWS pending) | Basis: SRS v3.0 (BASELINE, 2026-10-08)
SRS v3.1 (PROPOSED, 2026-11-01) has been read. It is inconsistent with v3.0 (BR summaries, original state list, FR-JOB-08/09/10 wording; §8.2 DDL uses BIGINT keys and an undefined function). v3.0 stays the baseline. Items marked [v3.1?] stay provisional until v3.1 is reconciled.

## 0. How to use this file across chat sessions
1. Paste this file at the start of every new session.
2. Say which story and task to work on (see Section 0a).
3. After each session, update Section 16 (change log) and commit to `main` via PR.
4. If this file and chat history disagree, this file wins.

## 0a. Prompt template for new sessions
"Please work on story `<ID>`, task `<Tn>`. Keep replies concise and step-by-step: first explain your plan, then give the code for this task only, then give the single check to run."

## 1. Product summary
Two-sided home-services marketplace, Pakistan. Customers book Providers (electrician, plumber, AC technician, etc.).
Payments: cash-on-service plus JazzCash/Easypaisa-class rails. Quote comes after arrival.
Flow: ARRIVED → DIAGNOSING → QUOTED → IN_PROGRESS → completion.

## 2. Locked decisions
| # | Decision | Status |
|---|---|---|
| D1 | Backend: Python, Django, DRF, GeoDjango; modular monolith | Locked |
| D2 | DB: PostgreSQL 18 + PostGIS 3.7 locally (image `postgis/postgis:18-3.7`), gate host PostgreSQL 18 self-managed on AWS EC2 (PostGIS package version: verify); SRID 4326, GiST | Locked (SRS §1.7); versions decided after SB-E00-013 T3. Gate measured on PostgreSQL 18.6 / PostGIS 3.6.2 (Ubuntu 26.04, EC2, 2026-11-23); local is 18.7 / 3.7.0. Both recorded. |
| D3 | Redis-class store for live GPS (Tier 1), PostGIS for Tier 2 | Locked (SRS §1.7) |
| D4 | Customer: Next.js PWA/Web. Provider: React Native (Expo dev builds), Android-first | Locked |
| D5 | Admin: Django Admin, guard-railed | Locked |
| D6 | Payments via PaymentPort + adapters: Fake → JazzCash + Easypaisa → Raast (P2) → Card (later) | Locked |
| D7 | Number masking and ranked dispatch are Phase 2; build seams now | Locked |
| D8 | Validation chain: Frontend → Service → DB trigger/constraint | Locked |
| D9 | CLOSED is terminal; rework = new job (job_type=REWORK, parent_job_id) | Locked |
| D10 | Commission base NOT NULL for new settlements via job_settlements table | Locked |
| D11 | Dev: local Docker Compose (Windows 11, Docker Desktop with WSL2 backend; repo on D: drive, used from Git Bash). Sprint 0 gate + staging: AWS free plan, $100 credit, ends 21 May 2027 (console, checked 2026-11-21). Gate runs are same-day: create, measure, delete. No AWS resources before gate scripts are ready. What happens to servers and data at plan end is not stated (PO question). GCP dropped: billing failed. | PROPOSED by PO 2026-11-21, ratification pending (was Locked) |
| D12 | Pilot host: decide using real gate cost numbers and the PO's answer on plan-end behaviour (AWS vs alternatives such as a VPS; all prices verify). The 2026-12-31 deadline no longer applies; the PO sets the new one. Staging after the free plan = local + tunnel unless budget approved. Guardrail: Upstash Free is gate-only, never the pilot Redis answer. A pilot needs a backup copy outside the AWS account. | OPEN |
| D13 | Hostinger shared plan cannot run the stack; landing page/email only | Locked |
| D14 | Job verification state name: PENDING_VERIFICATION vs COMPLETION_VERIFYING | OPEN (recommend rename; collides with Provider status in SRS §7.3) |
| D15 | Gate and pilot dispatch latency tolerance: p95 ≤ 550 ms (500 ms + 10%) at 2, 5 and 10 km. Covers latency only; connection errors are NOT covered. Results are always reported against the 500 ms target and the 550 ms tolerance. | Accepted by PO (reported by the engineer, 2026-11-24) |

## 3. Hard constraints from SRS v3.0
- §1.7: PostGIS binding; modular monolith; single cross-platform Provider codebase; Customer = Web/PWA; location pings never written one-by-one synchronously to the durable store.
- §3.5: host "within or with low-latency access to Pakistan". No in-country storage rule found. BR-025 is PII data-minimization, not residency.
- §14.8: avoid vendor-proprietary services beyond PostgreSQL/PostGIS and the in-memory store.
- REL-04 RPO ≤ 15 min | REL-05 RTO ≤ 4 h | AVL-01 99.5% monthly | TEST-07 restore drill before launch.
- SEC-INFRA-01 secrets manager | SEC-DATA-01 PII encrypted at rest.
- DR-01 money = integer minor units | DR-02 UTC | DR-04 SRID 4326 | DR-05 PINs hashed.
- BR-001 one phone per account type | BR-003 CNIC unique via hash | BR-008 ledger sole financial truth.
- BR-009..011 overdraft ceiling/suspension | BR-012 four-eyes wallet adjustments | BR-013 four-eyes high-impact disputes.
- BR-015 min two Super Admins | BR-019 PIN override Super Admin only | BR-027 commission configurable.
- FR-AUTH-02 OTP: 5 min expiry, 60 s resend, 5 attempts, 10 req/IP/h | FR-AUTH-04 access ~1 h, refresh ~30 d rotated.
- FR-COM-02 SOS notifies Admin | NET-01 offline queue | PR-DAT-01 retention 6 y financial/audit, 3 y job/identity (interim, OD-09).
- OD-07 (Legal) open: data-protection law. Lawyer confirmation needed before real CNIC data goes live.

## 4. Architecture summary
Django apps: identity, verification, catalog, dispatch (Ranker interface + dispatch_decisions log), location, quoting, jobs (owns state machine), ledger (append-only), payments (port + adapters), disputes, warranty, safety, reviews, notifications, communications (contact-reveal port), audit, config, reporting.
Infra: PostgreSQL/PostGIS + PgBouncer; Redis (GPS GEOSEARCH, Celery broker, cache, rate limit); Celery queues sos-critical / notifications / money / media / reports; S3-compatible object storage behind StoragePort (KYC in separate bucket); OpenAPI via drf-spectacular → TS client via openapi-typescript.
Local dev environment: Windows 11 + Docker Desktop (WSL2 backend). Repo lives at D:\skillsbazar.pk\skillbazaar and is used from Git Bash, not from inside WSL. Django runs in a container for GDAL/GEOS/PROJ; images: postgis/postgis and redis:7-alpine. Host ports: PostGIS 5433, Redis 6380, Django 8001 (8000 is used by another local project).
Observability: OpenTelemetry, Sentry, Prometheus/Grafana, structured logs. Testing: pytest+Hypothesis, Playwright, Maestro, k6, Schemathesis.
Rejected: microservices now, SQLite on server, Rust now, NestJS in MVP, Django Channels in MVP (poll Redis 5–10 s), Material UI, offline PIN validation, django-fsm.

## 5. Ten modularity rules
1. Public services.py per module; import-linter/tach enforced.
2. Sync calls only when one transaction is needed; else transactional outbox + idempotent consumers.
3. Ledger is the only money writer; overdraft checked in-transaction under row lock; app DB role has no UPDATE/DELETE on ledger/audit.
4. Admin never writes tables directly; actions call services.
5. Adapters have circuit breakers; SMS has primary + secondary.
6. Queue isolation; sos-critical has dedicated workers.
7. Config is data.
8. Feature flags and kill switches per module.
9. Versioned contracts (/v1 APIs, versioned event schemas).
10. Reporting off the OLTP path.

## 6. Validation matrix (Frontend → Service → DB)
| Rule | Frontend | Service | DB |
|---|---|---|---|
| Completion photo | Complete disabled until photo | Check object, size, checksum | Trigger blocks COMPLETED if completion_photo_ref NULL |
| Geofence [v3.1?] | Pre-check | Authoritative distance | Trigger needs accepted geofence record |
| Four-eyes | Hide approve action | Policy check | CHECK approved_by <> flagged_by (chk_four_eyes, chk_dispute_four_eyes) |
| Warranty window [v3.1?] | Hide claim button | Compare with completed_at + config | BEFORE INSERT trigger (not a CHECK) |
| Overdraft | Warn | Row-locked check | CHECK balance_minor >= overdraft_ceiling_minor |
| Job transitions | — | Transition table | Trigger vs seeded table; test asserts tables identical |
| Ledger/audit immutability | — | — | REVOKE UPDATE, DELETE + trigger |
Triggers via django-pgtrigger with a trigger catalog. Zod schemas generated from OpenAPI.

## 7. Key designs
**Job verification state (proposed, not ratified).** COMPLETION_PENDING → verification state once PIN is server-validated and geofence passes (PIN needs connectivity; only photo upload may defer). Exit to COMPLETED when photo is confirmed. Exit to Support review after repeated geofence failure or hard mock signal. Timeout escalates to Support. Settlement, dispute and warranty windows start at COMPLETED.
**Rework.** REWORK_PENDING removed. jobs.job_type in (STANDARD, REWORK), parent_job_id self-FK, per-type transition tables. REWORK: pre-assigned provider, no customer charge, ignored by settlement.
**job_settlements.** settlement_id, job_id UNIQUE NOT NULL, labor_minor >= 0, materials_minor >= 0, commission_base_amount_minor NOT NULL (= labor_minor), commission_rate_bps, commission_minor (0..base). wallet_transactions gets nullable settlement_id with CHECK (type <> 'JOB_SETTLEMENT' OR settlement_id IS NOT NULL). Integer basis-point math; rounding rule OPEN.
**Payments.** PaymentPort: initiate, confirm/status, refund/reverse, payout, verify_payee_title. Webhooks: signed → raw-stored inbox → idempotent processing. Daily reconciliation. Manual top-up with four-eyes as contingency. Cash-on-service handled as a payment method (FR-PAY-05).
**Phase 2 seams (build now).** No raw phone in API responses (use gated, audited GET /jobs/{id}/contact). Ranker interface (MVP = nearest-first behind hard filters). Log every dispatch decision from day 1.

## 8. Scrum setup
- **Team:** 1 full-stack engineer (solo; covers backend, web, mobile, QA/DevOps, and wears the Scrum Master hat) + client Product Owner (manages backlog priorities, business verifications, and scope trade-offs).
- **Capacity:** 40 h/week on Skillbazaar (engineer, 2026-11-24). Planning uses 7 h/point until measured again.
- **Cadence:** Sprint 0 = 3 weeks (2026-11-16 to 2026-12-04). Subsequent sprints = 2 weeks.
- **Ceremonies (solo-adapted):** Sprint Planning + Review Demo with client PO; weekly written Done / Next / Blocked summary to the PO, with hours logged as a comment on each story issue; Sprint Retrospective note. No scope enters a running sprint without swapping out equal work.
- **Hierarchy:** Theme → Epic → Story → Task. Story ID: `SB-E07-012`. Every story cites SRS IDs.
- **Story template:** As a / I want / So that; SRS refs; Given/When/Then; validation layers; events; NFR notes; dependencies; estimate.
- **Definition of Ready:** SRS refs identified; AC testable; dependencies known; estimate agreed; UX attached; SRS text available.
- **Definition of Done:** PR self-reviewed against checklist (peer-reviewed once a second engineer joins); tests pass; import-linter passes; migration tested on PostGIS; OpenAPI updated and TS client regenerated; validation layers per matrix; audit/event emission verified; strings externalized (en/ur) and RTL checked; a11y check; metrics/logs/Sentry wired; feature-flagged if risky; deployed to staging; accepted by PO.

## 8a. Working method (incremental execution)
- Keep WIP = 1 task at a time (all tasks assigned to the solo engineer).
- Each story is split into tasks of half a day or less just before work starts, tracked as a checklist in the story's GitHub issue.
- Loop per task: **explain plan → write code for this task only → run verification check → open PR & Squash-and-Merge → next task**.
- Branch naming: `SB-E00-001-t1-short-name`. PR body: `Part of #<issue>` for intermediate tasks; `Closes #<issue>` on the final task only.
- `SB-E00-001` tasks: T1 repo skeleton | T2 Compose (PostGIS, Redis) | T3 backend container | T4 health endpoint + pytest | T5 pnpm workspace | T6 README cold-run.

## 9a. MVP milestones (PROPOSED 2026-11-24; PO approved in writing on 2026-12-04)
Each milestone ends in something the client can click. Scope stays the full SRS v3.0; only the order changes. Plumbing stories (SB-E00-101 to 104, 108) are built when the first story needs them, not up front.
| M | Name | Client can see | Stories | Status |
|---|---|---|---|---|
| M0 | Trust report | Restore works; benchmark result stated honestly | SB-E00-002, 004 (re-pointed), 012 | In progress |
| M1 | I can log in | OTP login (fake SMS), customer web shell, provider app on a real Android phone, admin login | SB-E01-105, 106, 107, SB-E17-109, 110 | In progress, 1 of 5 stories done (SB-E01-105) |
| M2 | Book and accept | Customer creates a fixed-price job; nearest provider gets an offer and accepts; job reaches ARRIVED with PIN | Catalog, location, dispatch, job state machine, outbox (Sprint 2+, unsized) | Not started |
| M3 | Finish and pay | AC-01 end to end: completion, cash settlement, ledger and commission, fake digital adapter, review, notifications | Ledger, payments, reviews, notifications (unsized) | Not started |
| M4 | Real rails | Real SMS, JazzCash/Easypaisa, provider KYC review, SOS, pilot host, restore drill on it | Long-lead items (Section 11), E02, E10, E18 (unsized) | Not started |
| M5 | Pilot | Closed pilot (R1) | | Not started |

## 9. Epics and releases
| Epic | Name | Release |
|---|---|---|
| E00 | Foundation / DevEx | R0 |
| E01 | Identity | R0 |
| E02 | Provider onboarding / verification | R1 |
| E03 | Catalog | R1 |
| E04 | Location / dispatch | R1 |
| E05 | Scheduling | R1 |
| E06 | Quoting | R1 |
| E07 | Job lifecycle / PIN / evidence | R1 |
| E08 | Payments integration | R1 |
| E09 | Ledger / wallet | R1 |
| E10 | Safety / SOS | R1 |
| E11 | Notifications | R1 |
| E12 | Reviews | R1 |
| E13 | Disputes | R1.1 |
| E14 | Warranty / rework | R1.1 |
| E15 | Admin / back-office | R0–R1 |
| E16 | Reporting / ops | R1 |
| E17 | Localization / a11y / low-bandwidth | cross-cutting |
| E18 | Security / privacy / compliance | cross-cutting |
| E19 | Tiered overdraft | R1.1 |
| P2 | Number masking, ranked dispatch, Raast, Cards, Customer native app | Phase 2 |
Roadmap: R0 walking skeleton | R1 closed pilot (one city, 3–4 categories, manual KYC, one live payment adapter) | R1.1 | Phase 2. (Sprint counts originally estimated for 5–6 engineers will be re-forecast after Sprint 0/1 solo velocity is measured.)

## 10. Sprint backlogs
### Sprint 0 (3 weeks, 2026-11-16 to 2026-12-04, commit 18 pts (4 MUST stories), stretch 011, 009, 007a) — Goal: prove the data tier on a verified platform (AWS gate); lock core ADRs
| ID | Pts | Priority | Story |
|---|---|---|---|
| SB-E00-001 | 3 | DONE | Monorepo scaffold: containerized Django backend + pnpm workspace (apps/web, apps/provider, packages/api-client, validation, tokens) |
| SB-E00-013 | 3 | MUST | Gate-in-a-box: scripted GCP create/teardown, benchmark and restore-drill scripts tested locally first so cloud window is 3–5 days |
| SB-E00-002 | 5 | MUST | AWS verification: PostgreSQL 18 + PostGIS on one EC2 instance, WAL archiving with archive_timeout (PITR is built by us), region situation (Sydney working region, Mumbai unverified), Redis option/price, latency from own connection, confirm free plan allows services |
| SB-E00-004 | 8 | MUST | Data-tier gate: PostGIS dwithin benchmark (50k synthetic providers, 100 concurrent, p95 target 500 ms; SRS v3.0 PERF-03 is 2 s), PITR restore drill (TEST-07), Redis-loss recovery via outbox sweeper, resumable 3 MB upload at 2G speed (PROPOSED re-point 2026-11-24: benchmark and PITR already measured in the SB-E00-002 evidence; remaining here: pooled run for the connection-slot failure, restore on a new server. Redis-loss recovery moves to M2 with SB-E00-103; resumable upload moves to the story that needs it. Points to be re-sized.) |
| SB-E00-012 | 2 | MUST | AWS cost guardrails: budget alert (created 2026-11-21), teardown verification (0 instances, 0 volumes, no leftover public address), gate evidence exported to repo, pilot-host cost comparison as input to D12 |
| SB-E00-007a | 3 | STRETCH 3 | Core ADRs: hosting/DR, job-state name, money representation (split from 007) |
| SB-E00-009 | 2 | STRETCH 2 | Client PO ratifies v3.2 amendments and answers OD-29/30/31 |
| SB-E00-011 | 1 | STRETCH 1 | Working agreements, solo PR self-review checklist, DoD, release-gate checklist |
| SB-E00-010 | 3 | SLIP FIRST | Start long-lead workstreams (Section 11) incl. asking gateways about data-location rules (kick-off minimum) |
| SB-E00-003 | 5 | SLIP FIRST | CI: lint, types, pytest on PostGIS container, import-linter, OpenAPI drift check, TS client generation |
Calibration note: Commit line = the four MUST stories above (18 pts; SB-E00-001 is done). STRETCH numbers give the order to pull them in. Measured pace after SB-E00-001: about 21 h for 3 pts, about 7 h per point, capacity 14 to 17 pts (verify). Checkpoint 2026-11-20: if SB-E00-013 takes more than about 21 h, cut scope from SB-E00-004. Go/no-go: if PostgreSQL 18 or PostGIS packages are unavailable on EC2, or WAL archiving misses REL-04, fall back to another host or a managed AWS database (verify); the PO decides.

### Sprint 1 (2 weeks, starts 2026-12-07 — commit line to be sized at Sprint 1 Planning using measured solo velocity)
Re-plan 2026-11-24 (PO accepted in principle, reported by the engineer): Sprint 1 = M1 (I can log in). Commit candidates: SB-E01-105, 106, 107, SB-E17-109, 110 (34 pts, about 238 h at 7 h per point, so M1 likely spans Sprints 1 to 3; verify after the first measured story). Plumbing stories marked JIT are built just in time inside the first story that needs them.

| ID | Pts | Story |
|---|---|---|
| SB-E00-005 | 5 | RN spike: mock-location, Play Integrity, background upload on low-end Android (moved from S0; do not slip past S1) (move before the location story in M2) |
| SB-E00-006 | 2 | RN UI spike (NativeWind) and shared tokens (moved from S0) (fold into SB-E17-110) |
| SB-E00-007b | 2 | Remaining ADRs: modular monolith, validation layering + trigger catalog, outbox, state machine (split from 007) (write each ADR when its story starts) |
| SB-E00-008 | 3 | Data-flow inventory (processors, data categories, PII) for OD-07 / PR-07 (moved from S0) (move before real CNIC data, M4) |
| SB-E00-101 | 5 | Module skeletons + import-linter contracts (JIT: build inside the first story that needs it, not a Sprint 1 commit) |
| SB-E00-102 | 5 | Config service (JIT: build inside the first story that needs it, not a Sprint 1 commit) |
| SB-E00-103 | 8 | Transactional outbox (JIT: needed first by M2; Redis-loss recovery from SB-E00-004 moves here) |
| SB-E00-104 | 5 | Append-only audit log (built inside SB-E01-106: T1a to T1c merged, PRs #47 to #49; PO 2026-12-04) |
| SB-E01-105 | 8 | Phone-OTP login (FR-AUTH-01, 02, 03, 11), fake SMS. DONE (#36 closed, PRs #33 to #42). Session token is in 106 |
| SB-E01-106 | 5 | Sessions and devices (opaque token, rotating refresh, device limits) (FR-AUTH-04, FR-AUTH-05, FR-AUTH-08); device limits 3 customer, 2 provider (PO decision 2026-12-01); includes the audit log (SB-E00-104) and device-loss recovery. NEEDS RE-SIZING: 5 pts is the old scope |
| SB-E01-107 | 5 | RBAC, staff MFA, hardened Django Admin; admin device limit 1 (PO decision 2026-12-01) |
| SB-E00-108 | 2 | Feature flags + kill switches (JIT: build inside the first story that needs it, not a Sprint 1 commit) |
| SB-E17-109 | 8 | Next.js customer shell, en/ur, RTL |
| SB-E17-110 | 8 | RN Provider shell |
Also front-load in R0: observability baseline; CD pipeline with one-command rollback (plus `SB-E00-003` CI if not completed in Sprint 0).

### Sprints 2+ (candidate stories, unestimated — refine incrementally; SRS refs to be attached)
- E02: provider signup and docs upload; CNIC hash uniqueness (BR-003); admin review queue; status machine UNVERIFIED → PENDING_VERIFICATION → VERIFIED/REJECTED, DEVERIFIED.
- E03: category/service catalog; pilot categories; provider skill mapping.
- E04: live location ping ingest (Redis); nearest-first dispatch with hard filters; dispatch_decisions log; offer/accept/timeout.
- E05: instant vs scheduled booking; slot rules.
- E06: post-arrival quote; customer accept/decline; labor vs materials split.
- E07: job state machine + transition table; arrival; completion PIN; photo evidence; geofence [v3.1?]; verification state.
- E08: PaymentPort; Fake adapter; JazzCash; Easypaisa; webhook inbox; reconciliation; cash-on-service.
- E09: ledger tables; wallet; commission via job_settlements; overdraft/suspension; four-eyes adjustments.
- E10: SOS trigger → Admin alert (FR-COM-02); SMS fallback [v3.1?].
- E11: push (FCM), SMS, in-app; templates en/ur.
- E12: ratings and reviews.
- E13: dispute flow; four-eyes for high-impact (BR-013).
- E14: warranty claim; rework job; OD-29/30/31.
- E15–E16: admin tooling; dashboards; reports off OLTP.
- E18: PII encryption, secrets manager, retention jobs, legal review gate before real CNIC data; retention periods read from settings (PO 2026-12-04).
- E19: tiered overdraft.
- E01 (ID to be assigned): FR-AUTH-07 lockout. The lock itself goes through set_account_status (106 T7). Failure-count triggers need the slow-down story. Fraud-signal triggers need E04. Owner: open PO question.
- E01 (ID to be assigned): FR-AUTH-09 re-authentication. 106 T2 stores last_strong_auth_at. Every sensitive-action story (change phone, new payout account, admin wallet adjustment) cites FR-AUTH-09 as an acceptance criterion.
- E01/E18 (ID to be assigned): FR-AUTH-12 deactivation request endpoint, with retention per E18. DEACTIVATED goes through set_account_status.
- E04 (ID to be assigned): provider device-fingerprint mismatch raises a fraud signal. It is a warning only (FR-AUTH-10, OD-19).
- E18 (ID to be assigned): restricted production database user. It does not own the tables, has no UPDATE or DELETE on ledger and audit, and has no TRUNCATE. This is a pilot gate (M5), PO 2026-12-04.
- E01 (ID to be assigned): production refuses to start if the fake SMS sender is configured (PO 2026-12-04); DONE in PR #51.
- E01 (ID to be assigned): OTP Option 1 (codes stay valid until expiry, cap on live codes per phone, wrong guesses counted per phone). Replaces option 3. PO 2026-12-09. Cap number open.

## 11. Long-lead non-engineering workstreams (start Sprint 0 — owned with client PO)
1. JazzCash/Easypaisa merchant onboarding (ask about data-location rules).
2. SMS gateway + sender-ID registration + secondary provider.
3. Google Play, Apple, FCM accounts (Play verification requirements unverified).
4. Legal brief: data protection (OD-07), stored-value wallet regulation, KYC handling.

## 12. Open questions / decisions (defaults in brackets)
| Q | Item | Status / Default |
|---|---|---|
| Q1 | Team size, PO, sprint length | **RESOLVED:** 1 solo full-stack engineer + client PO; 3-week S0, 2-week S1+ |
| Q2 | Pilot city and categories | OPEN (TBD with client PO) |
| Q3 | Job state name | OPEN [COMPLETION_VERIFYING] |
| Q4 | OD-29 rework cost bearer | OPEN (TBD with client PO) |
| Q5 | OD-30 claim effect on streak/ratings/dispatch | OPEN (TBD with client PO) |
| Q6 | OD-31 claim/dispute limits | OPEN [one active claim/dispute per job; max 1 rework; no window extension] |
| Q7 | Commission rounding | OPEN [half-up] |
| Q8 | Support geofence exception counts as four-eyes? | OPEN [No] |
| Q9 | Ops approach for solo engineer | Managed DB/Redis preferred; Dockerized local + scripted cloud setups |
| Q10 | Supply SRS v3.1 text | OPEN — needed to verify `[v3.1?]` items |
| Q11 | Pilot host (D12) | OPEN — PO sets the new deadline |

## 13. v3.2-draft SRS amendments (for client PO ratification)
1. Provider client native-capable (EIR-DEV-01/05; FR-DSP-16 integrity checks).
2. Validation-layering requirement; replace chk_warranty_window DDL.
3. Job verification state in Table 7.1-1; amend FR-JOB-13/14, BR-018, BR-032.
4. Remove REWORK_PENDING; add job_type, parent_job_id, per-type transitions.
5. Add job_settlements; amend FR-PAY-06 and §8.2.
6. Add OD-29/30/31 and Support-geofence-override question.
7. OD-12/13 "Phase 2 committed" with MVP seams.
8. Record chosen hosting in SRS hosting section.
(Amendments 1–3 cite IDs from v3.1 and must be re-checked against it.)

## 14. Risks (initial)
| Risk | Mitigation |
|---|---|
| Solo engineer capacity / bus factor | Strict WIP=1, scripted setups, ADRs in repo, re-forecast roadmap after S0 velocity check |
| PITR on chosen host misses REL-04 | Sprint 0 gate; fallback host |
| AWS free plan ends 21 May 2027 or when $100 is used; plan-end behaviour for servers and data not stated | Budget alert (a notification, not a cap); same-day create/delete; ask the PO; D12 decision |
| Backups in the same AWS account do not survive account loss | Second backup location for the pilot (SB-E00-007a) |
| Self-managed WAL archiving can miss REL-04 on a quiet database | archive_timeout set; restore drill (TEST-07) |
| Gateway onboarding delays | Fake adapter first; client PO starts onboarding in Sprint 0 |
| Gateway sets data-location rule | Docker portability; ask in Sprint 0 |
| Play Integrity / mock-location unreliable on low-end phones | RN spike in Sprint 1 |
| v3.1 conflicts with this file | Supply v3.1; re-verify `[v3.1?]` items |

## 15. Tracking tool mapping (GitHub Projects)
Epic = GitHub label `epic:E07` + Epic field. Story = Issue titled `SB-E07-012 …`. Tasks = checklist inside Story issue. Sprint = GitHub Iteration field. Points = Number field.

## 16. Change log
- 0.1 — Initial master backlog; hosting moved to GCP credit for gate/staging.
- 0.2 — GCP credit expiry fixed at 2026-12-31; added SB-E00-013.
- 0.3 — Sprint 0 set to 3 weeks (2026-11-16 to 2026-12-04); 007 split into 007a/007b; 005/006/008 moved to Sprint 1.
- 0.4 — Added prompt template (0a), incremental working method (8a), and SB-E00-001 tasks T1–T6.
- 0.5 — Updated for solo full-stack engineer + client PO (Windows 11 + WSL2 + Docker); cleaned duplicate rows; added Sprint 0 MUST/SHOULD priorities.
- 0.6 — T1 and T2 done. Host ports: PostGIS 5433, Redis 6380, Django 8001 (8000 is used by another local project). Repo lives at D:\skillsbazar.pk\skillbazaar, used from Git Bash, not WSL (decided; revisit only if reload or speed problems appear).
- 0.7 — SB-E00-001 done (PRs #2 to #7). Cold run from a fresh clone passed: first run about 20 minutes (backend build about 6 min, stack start about 20 s, plus image downloads). Measured pace about 21 h for 3 pts. Sprint 0 recut: commit line = the four MUST stories (18 pts); SB-E00-011, 009, 007a are stretch in that order; SB-E00-010 and 003 slip first. Backend has no healthcheck, so Django needs about 6 to 10 s after up (follow-up task).
- 0.8 — Database versions decided: local PostgreSQL 18.7 / PostGIS 3.7.0 and Cloud SQL POSTGRES_18 (PR #13). Cloud SQL sets its own PostGIS version, so record `postgis_full_version()` in the gate evidence (verify). Local data volume is now `pgdata18`, mounted at `/var/lib/postgresql`. The old PG16 volume `skillbazaar_pgdata` is kept unused until a removal decision. SB-E00-013 T1 to T3 are done (PRs #10 to #12) and were re-tested on PG18. T4 to T6 remain.
- 0.9 — Process change: the daily 5-minute written log is replaced by a weekly written Done / Next / Blocked summary to the PO; hours are logged as a comment on each story issue. SB-E00-013 done and closed (T1 to T7, PRs #10 to #18; T7 = benchmark warm-up, added after T6). Hours about 10.5 h of the ~21 h estimate (author's estimate).
- 1.0 — Platform change GCP to AWS (PO decision, ratification pending). GCP billing failed (card rejected). AWS free plan checked in the console 2026-11-21: $100 credit, ends 21 May 2027; behaviour of servers and data at plan end not stated (PO question). Working region Sydney (ap-southeast-2) for the gate only; no region selector seen after 2 attempts, Mumbai unverified. t3.small marked Free tier eligible; larger sizes and public IPv4 cost unverified. Budget sb-gate-monthly-gross created ($5/month, Excludes Credit, alerts at 40% and 100% actual; a notification, not a cap). D11 changed from Locked to PROPOSED; D12 re-scoped (2026-12-31 deadline removed; Upstash Free gate-only). SB-E00-002 and SB-E00-012 re-scoped to AWS within the same points; issue #21 renamed. SB-E00-013 row left as delivered: its GCP scripts are superseded and AWS scripts are still to be written (owner to be agreed). Neon and Upstash were evaluated and not adopted; the Upstash test was never run. Open: Q9 (managed DB preferred) conflicts with the EC2 layout; PO to decide.
- 1.1 — AWS gate run 2026-11-23 (evidence PR #29, docs/gate-evidence/aws-verification.md). Gate checks (named D1-D4 in the evidence file, not the backlog decisions D1-D4): D1 GO: PostgreSQL 18.6 + PostGIS 3.6.2 on EC2 t3.small Ubuntu 26.04 (local is 18.7 / 3.7.0). D2 PASS: WAL archiving, archive_timeout proven on a quiet database. D4 PITR PASS (same server, tiny DB; restore on a new server and at pilot size untested). D3 measured FAIL at the 500 ms target: 10 km p95 529.2 ms, and 4 of 100 connections refused (connection slots). PO decision 2026-11-24 (reported by engineer; see D15): latency tolerance 10%, p95 <= 550 ms, latency only, applies to the gate and the pilot; the pilot host must be re-measured. Connection-slot failure not covered, still open. PO confirmed SRS scope: cash plus at least one digital payment method in the MVP; provider app is hybrid mobile as in the SRS. Engineer capacity 40 h/week. SRS v3.1 read; inconsistent with v3.0; v3.0 stays the baseline. SB-E00-002: gate evidence merged (PR #29); T5 Redis comparison not done; issue #21 open.
- 1.2 — SB-E01-105 done: GitHub #36 closed, 7 of 7 tasks merged (PRs #33 to #42), 80 tests pass on main fbb1ae8 (counted). Built: request and verify code endpoints with fake SMS, User + Account split, OTP limits. NOT built: session token (SB-E01-106), screens (109, 110), admin login (107). So M1 is not complete and FR-AUTH-01 is not complete. PO decisions 2026-12-01 (email "Decisions on open points SB-E01-105 / 106 / 107", reported by engineer): per IP 40 codes per hour; global cap 5,000 codes per hour as a setting, active before any real SMS provider, tell PO before changing if the real peak is above 2,500 per hour for a week; per phone 1 code per 60 s and 5 per hour (REPLACES the earlier per-phone 3 codes per 10 min, which was in the first version of task 5 and never reached main); five wrong guesses from any network cancel the current code; a phone alone never causes a lockout; a login does not reset counters; slow-down per (phone, IP) 3 failures = 30 s, 5 = 5 min, 10 = 1 h is NOT built yet; device limits 3 customer, 2 provider, 1 admin, block when full (FR-AUTH-10 in 106, admin limit in 107); FR-AUTH-05 moves into 106, which needs re-sizing; support unlock needs an identity check and is logged; IP and global counters may overshoot, money logic must never use them. SUPERSEDED: the rule "a sent code stays valid, a new request never cancels it" is replaced by option 3 (PO choice, reported by engineer, 2026-12-01): one live code per phone, a new request after 60 s replaces the old code; no code change was needed. Identity decision (one User per normalized phone, separate Customer and Provider accounts) supersedes SRS 8.1 users table; ADR later; date of that PO message: verify.
- 1.3 — PO email 2026-12-04. Section 9a (M0 to M5) approved in writing; this replaces "accepted in principle, reported by the engineer". Scope stays the full SRS v3.0; a scope change needs a written change request. Retention: audit logs and the financial ledger 6 years, job and identity records 3 years (PR-DAT-01 interim defaults), confirmed by the PO. OD-09 stays open until a lawyer confirms. A purge after the window needs its own reviewed migration (the audit DELETE trigger blocks deletion) and reads the period from a setting added with the purge code; no code reads a retention setting today. SB-E01-106 retitled and still to be re-sized (it now includes the audit log, FR-AUTH-05 and device-loss recovery). Device limits credited to PO 2026-12-01 (3 customer, 2 provider, 1 admin), not FR-AUTH-10. New candidate entries in Sprints 2+ for FR-AUTH-07, 09, 12, the FR-AUTH-10 fraud signal, the restricted database user and the fake SMS guard. Not decided: the OTP rule (item 6 of the PO email carries an unresolved PO note). Checked 2026-12-04: no "6 months" or "15 months" in docs or backend, no retention number in the ADR or the T1c migration comment. Progress at 7536bf2: T0 and T1a to T1c merged (PRs #46 to #49), 102 tests pass (counted).
- 1.4 — PO reply on the OTP rule, devices and pilot host (PO, in writing, 2026-12-09). OTP rule: Option 1 chosen. A sent code stays valid until it expires and a new request never cancels it; one row per code, with a cap on live codes per phone. This replaces "option 3, one live code per phone" from entry 1.2 (old text stays). The cap number was not given: open question for the PO, no number assumed. Wrong guesses are counted per phone, not per code. It is a separate task in accounts, to be sized from its own tasks. Device definition: a browser profile or an app install counts as one device (SB-E01-106 T3). Pilot-host recommendation with the SB-E00-012 costs is due 2026-12-18. Fake SMS startup guard merged (PR #51, PO email 2026-12-04 item 7); 105 tests pass on main 6cdcd4e (counted). Still open: the cap number, who owns FR-AUTH-07, who owns support unlock and reactivation, the re-size of SB-E01-106.
