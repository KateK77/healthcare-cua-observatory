# CareFlow EHR evaluation import — December 22, 2026

The primary CareFlow page now selects the frozen V3 288-case suite. Its recorded results are **245 PASS, 13 FAIL and 30 BLOCKED**, with no pending classifications. Blocked criteria remain unverified; classification does not mean every case passed or every workflow was fully verified.

## Source and suite transition

- Repository: `KateK77/careflow-ehr`
- Branch: `evaluation/careflow-v3-independent-cua-288`
- Pinned commit: `0f5b50a84afee7024f1604143fb85a4ec267cd4f`
- Definitions: `docs/testing/cua288-v3/frozen-suite/all_tests.json`
- Definition SHA-256: `fd130d558f151cf2191385a0501257d654cc5574eb79abfee8a51192bee95a7e`
- Results: `docs/testing/cua288-v3/runs/cfe3-20261221-local-a/results.jsonl`
- Test instance: `cfe3-local-c17488af629b`, local port 8015, America/Chicago.

This is an explicit selection of the new frozen suite, not a modification of the previous 100 tasks or a new CUA execution. The importer requires an explicit `--replace-suite` option and verifies the previous and new definition hashes. All 105 previously mirrored source entries remain available at their content-addressed URLs; the old 100-case suite remains in the source archive and previous immutable database snapshots. The other ten project catalogs are unchanged. The observatory now contains 4,550 selected cases across 11 projects.

## Detailed records and evidence

All 288 case pages include actual observations, operations, per-criterion results, original definitions and current source records. Failures and blockers retain their explanations. The import preserves 885 distinct historical records, including started/final attempts and recorded snapshots. This number is not a rerun count.

The archive contains all 1,580 original JPEG paths from the source run, representing 1,293 distinct byte sequences because some captures are identical. The archive deduplicates identical bytes while preserving every source path. Each image is verified against its pinned Git blob and SHA-256 digest. Every screenshot referenced by a current acceptance criterion is present in that case's evidence gallery. Shared images retain provenance and are not represented as new test executions.

The gallery has 1,570 case/image links after per-case deduplication; this is not the total number of original capture paths. The source archive remains the complete file inventory. All passwords, private credential files and databases are excluded from the imported evaluation archive.

## Limitations retained

- CFE3-247 previously disclosed five missing original captures. Existing read-only recovery images are retained and are not represented as the lost originals.
- CFE3-009 fails because some application error screens omit the required DEMO notice. Its partially documented compound screen states and incomplete historical route/role pairings are retained.
- CFE3-288 remains blocked because legitimate preprovisioned mixed-case legacy account fixtures were unavailable.
- All other fixture, authentication, session, environment, UI-path and evidence blockers remain visible. CSRF denials are not relabeled as proof of a different concurrency guard.
- The 14 supplementary journey traces retain their own recorded limitations and are not upgraded to complete PASS by closing the 288-case matrix.

## Publication checks

Validation covers all 288 IDs and canonical verdicts; exact criterion preservation; actual operation presentation; every criterion's screenshot reference; all 1,580 screenshot paths and byte integrity; the prior 100-case archive; unchanged catalogs for the other ten projects; English exports; filtering; detail pages; and screenshot serving. The existing startup process imports a new immutable Neon snapshot and retains earlier snapshots. Application code and the CUA test environment are unchanged.

Local validation: **19 tests passed**. The exact new catalog snapshot is `f18e0d141337ace6b65a`.
