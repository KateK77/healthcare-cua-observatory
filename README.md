# Healthcare CUA Observatory

### [Explore the live website →](https://healthcare-cua-observatory.onrender.com)

**11 healthcare environments · searchable CUA test cases · traceable results**

[Browse workflows](https://healthcare-cua-observatory.onrender.com/#environments) · [View results](https://healthcare-cua-observatory.onrender.com/#results) · [Database readiness](https://healthcare-cua-observatory.onrender.com/api/status)

An evidence-linked website for 11 independently built healthcare software prototypes and their computer-use agent evaluations. It explains the research idea, links application demos and local setup instructions, and provides searchable test cases with recorded outcomes, source commits, CSV/JSON exports and explicit rate denominators.

## The idea

Healthcare tasks involve context, navigation, role boundaries, multi-step actions and persistent state. These synthetic environments provide a way to examine those interactions across hospital EHRs, patient portals, clinical evidence, documentation, revenue cycle, long-term care, scheduling, symptom assessment and bedside workflows.

Referenced commercial product names describe workflow inspiration only. These are independent educational prototypes, not evaluations of those commercial products. No affiliation, clinical readiness or medical accuracy is claimed.

## English evaluation records

All 4,550 displayed cases, detailed observations, failure reasons, acceptance findings, history entries and CSV/JSON downloads use the English edition. The 2,867 reviewed translations are versioned in `data/english/strings.json`; `python scripts/build_english.py` rebuilds the complete downloads before startup. Eight source repositories also provide the English edition under `docs/evaluation/english/`.

Translation does not rerun tests or change verdicts. Original source snapshots, source hashes, exact test inputs and screenshot bytes remain preserved. Historical source links are explicitly labeled; Chinese query inputs in English records use literal Unicode escapes to preserve their exact characters. The immutable source snapshot and English language revision are reported separately by `/api/status`.

## Data policy

- 11 selected suites, 4,550 indexed cases: CareFlow now selects the frozen 288 suite, alongside the original MyChart 660 and PubMed 500 suites.
- CareFlow EHR uses the December 22 frozen 288 result at `0f5b50a84afee7024f1604143fb85a4ec267cd4f`: 245 PASS, 13 FAIL, 30 BLOCKED. The prior 100-case native suite remains archived and is excluded from the new denominator. All 288 detailed acceptance records and 1,580 original screenshot paths are preserved; blockers and historical evidence gaps remain visible.
- PASS / all = PASS divided by every case in the selected suite, including optional and N/A cases. Wholly unrun suites show no rate.
- PASS / assessed = PASS / (PASS + FAIL). Blocked and unrun cases remain separately visible.
- Latest recorded result per test ID determines the headline outcome. Detailed pages retain original fields, historical attempts, snapshots, scoped reviews, criterion verdicts and evidence references. Identical records are grouped with all original source locations; history count is not a rerun count.
- MyChart uses the original CareConnect 660-case suite (34 recovered batch archives): 485 PASS, 32 FAIL and 143 BLOCKED. PubMed uses the original MedResearch 500-case suite (23 batches plus the scoped blocked-item review): 331 PASS, 23 FAIL and 146 BLOCKED. The previously selected 100-case suites are retained in the source archives and excluded from these denominators.
- Epic Rover displays the explicitly selected 360-case CFR3 suite, separate from the original 387-case benchmark.
- AthenaFlow uses the current 305 PASS / 61 FAIL / 106 BLOCKED records; its older summary with 294 PASS is superseded.
- PointClickCare uses the December 20 recovery-review conclusion at `35b1a065215ccd53a414b2113a6b8e7230b66eac`: 386 PASS, 22 FAIL, 21 BLOCKED, and 20 historical evidence gaps (CP3-191–210), retained as NOT_RUN placeholders. The frozen suite has 439 required and 10 optional cases. The older final summary predates the last two resolved blockers.
- Recorded verdicts are not a fresh evidence audit. Some projects disclose missing screenshots, recovered results, tool/environment blockers and mixed browser interaction methods. Do not label all records pure visual CUA.
- Cross-project rates are descriptive, not a controlled model ranking. Suites differ in task mix, method, execution date and environment.

`config/projects.json` pins GitHub sources or content-addressed recovered archives. `data/catalog.json.gz` contains the case index; `data/details/*.jsonl.gz` preserve detailed records. `data/archives` stores recovered source bytes in indexed ZIP parts. `/sources/<project>` lists every archived path, including duplicate locations and files not linked to a specific case. Public GitHub evidence remains linked to pinned commits; unrecovered private links require repository access. Missing or ambiguous original references remain visible and are never replaced with invented evidence. Existing source applications and frozen benchmarks are unchanged.

## Stack

Flask + server-rendered Jinja templates + dependency-free browser JavaScript. Gunicorn serves the app on Render Free. Neon Free PostgreSQL stores immutable catalog snapshots, project metadata and case records. The browser never receives the database credential. No public write endpoint exists.

Production requires `DATABASE_URL`; it does not silently fall back to fixtures. The start command seeds an immutable snapshot in a single transaction and verifies the case count before starting workers. `/api/status` checks database counts; `/healthz` is a lightweight process/readiness response that avoids continually waking Neon.

## Run locally

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
DATA_MODE=fixture python app.py
```

Open http://127.0.0.1:10000. Fixture mode is explicitly prohibited on Render.

With PostgreSQL, set `DATABASE_URL` securely in your environment and run `sh start.sh`. Do not commit `.env` files.

## Validation

```sh
pip install pytest
DATA_MODE=fixture python -m pytest -q
```

Checks cover suite identity, source counts, original outcomes, history preservation, archive checksums, evidence routing, filtering, pagination, exports and production database requirements. `data/import-audit.json` records per-project import coverage.

## Refresh recorded results

You can publish partial results after each completed batch. Upload the frozen suite and accumulated results to the existing evaluation branch, refresh that project, review the source notes and counts, then commit the catalog to this repository's `main` branch. Render automatically redeploys and imports the new snapshot into Neon; the public URL stays the same. Previous snapshots remain in the database.

For future updates to the PointClickCare evaluation:

```sh
python scripts/sync_sources.py --latest --project pointclickcare
DATA_MODE=fixture python -m pytest -q
# Review config/projects.json and data/catalog.json.gz before committing.
```

`--project` only advances the selected branch head; the other projects keep their pinned commits. Fetching their pinned source files still requires repository access. Repeat `--project` to update several projects. These commands import existing records; they do not run or alter the CUA tests. The dashboard shows the imported snapshot date, recorded outcomes and pending cases, so a partial evaluation does not appear complete.

For all sources:


```sh
# Rebuild the exact pinned source snapshot. Private sources require a read-only token.
python scripts/sync_sources.py
# Deliberately advance the configured evaluation branches, then review the diff.
python scripts/sync_sources.py --latest
```

A rebuild restores archived inputs first, retaining recovered MyChart/PubMed suites. Those two suites must be refreshed from their original result archives; a GitHub 100-case branch is never substituted. Set `GITHUB_TOKEN` privately only for the sync command. It is not needed on Render. Verify changed statuses, definition counts, source notes and suite identity before publishing an updated catalog. `--latest` does not search for or switch benchmarks. This website does not automatically run CUA tests or poll private repositories.

## Deployment

`render.yaml` documents the reproducible single-service configuration. The initial service is created via Render's API with the same settings and a secret `DATABASE_URL` from a dedicated Neon project. Render service configuration is the live source of truth; the Blueprint is a recovery template, not a second active manager. No Render Postgres instance is provisioned.

Free Render services can sleep and share workspace usage limits. Neon is in the account's Free plan. No paid resources, keep-alive jobs, or subscription upgrades are configured.

## Interface and navigation

The four hero links filter the collection by workflow. Category links, search, clear filters and browser back/forward work together; URLs preserve the selected workflow and search. Workflow links also work without JavaScript. `config/workflows.json` contains the overlapping category membership, independently of benchmark definitions.

## Existing application availability

All 11 applications have deployed demo URLs recorded in `config/hosting.json`. Application links and synthetic demo sign-in details appear on each project page. Render Free services may sleep when idle; Neon supplies persistent PostgreSQL storage. Hosting metadata is separate from immutable historical evaluation snapshots.

## CarePoint result refresh — December 21, 2026

[Import verification and preservation notes](docs/CAREPOINT_IMPORT_2026-12-21.md) cover the latest canonical results, criterion checks, historical records and locally served screenshot evidence. The other ten projects remain unchanged.

## CareFlow result refresh — December 22, 2026

[Import verification and preservation notes](docs/CAREFLOW_IMPORT_2026-12-22.md) document the explicit 100→288 suite transition, full criterion records, 885 historical records and 1,580 original screenshot paths. The other ten project catalogs are unchanged.
