# CarePoint LTC evaluation import — December 21, 2026

The observatory now includes the latest frozen 449-case CarePoint LTC evaluation, including acceptance checks, observations, failure and blocker explanations, historical attempts, and available screenshot evidence.

## Source and current results

- Repository: `KateK77/pointclickcare-clone`
- Branch: `evaluation/carepoint-v3-independent-cua-449`
- Pinned commit: `35b1a065215ccd53a414b2113a6b8e7230b66eac`
- Source directory: `experiments/round-03/cua-evaluation/independent-449/`
- Current dispositions: **386 PASS, 22 FAIL, 21 BLOCKED, 20 NOT_RUN**.
- The suite contains 439 required cases and 10 optional cases.

Current dispositions come from the latest canonical `results.jsonl`. Earlier final summary files report 384 PASS and 23 BLOCKED; those files remain available as historical evidence. Recovery review resolved CP3-180 and CP3-309 to PASS, while their earlier BLOCKED records remain visible.

CP3-191 through CP3-210 are explicitly marked `ARCHIVAL_GAP`. Their original individual results and screenshots were not recovered in the source review. This import does not infer outcomes, represent those cases as passed, or rerun the evaluation.

## Preservation and evidence

The import preserves 1,308 historical records and mirrors 2,377 distinct available JPEG screenshots. Mirrored image bytes were verified against both their source Git blob hashes and archive SHA-256 checksums. The previous observatory import's source bytes are retained in the new archive.

Seventeen original source files remain linked at the pinned GitHub commit: fifteen parts of the older split ZIP bundle and two legacy raw `.bin` records. The individual structured records and all available JPEG images are mirrored separately. The raw `.bin` files are linked without publishing a transcoded replacement. Thirty-nine historical screenshot references point to files absent from the pinned source tree; these remain explicitly unresolved rather than being silently removed or replaced.

Original records and screenshots are preserved. English presentation translations are separate from the source archive, including English explanations and escaped Unicode for the few literal non-English test inputs.

## Validation and scope

All 449 frozen test definitions remain unchanged. The catalog entries for the other ten projects are unchanged, and the observatory still contains 4,362 cases across eleven projects.

The local fixture test suite passed all 16 tests. Checks cover current result counts, both recovered cases and their history, all twenty archival gaps, acceptance-check presentation, preserved prior sources, and byte integrity for every mirrored CarePoint screenshot. Deployment uses the existing immutable snapshot import so earlier database snapshots remain available.

The selective importer is `scripts/import_project_snapshot.py`. Future imports should use a new verified source commit and retain explicit gap and blocker reporting.
