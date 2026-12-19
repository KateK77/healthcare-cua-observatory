# Public demo hosting — December 18, 2026

Render Free hosts each application and Neon Free stores its PostgreSQL data. The observatory also uses Render + Neon. No paid plan was selected.

| Application | Public website | Application source branch |
| --- | --- | --- |
| CareFlow EHR | [https://careflow-ehr-demo.onrender.com](https://careflow-ehr-demo.onrender.com) | `hosting/render-neon` |
| MedEvidence AI | [https://medevidence-ai-v3.onrender.com](https://medevidence-ai-v3.onrender.com) | `v3-round-03` |
| CareConnect | [https://careconnect-demo-rc0t.onrender.com](https://careconnect-demo-rc0t.onrender.com) | `main` |
| MedResearch | [https://medresearch-cljd.onrender.com](https://medresearch-cljd.onrender.com) | `main` |
| RevenuePath RCM | [https://revenuepath-demo.onrender.com](https://revenuepath-demo.onrender.com) | `hosting/render-neon` |
| AthenaFlow | [https://athenaflow-demo.onrender.com](https://athenaflow-demo.onrender.com) | `main` |
| ClinicalBridge AI | [https://clinicalbridge-demo.onrender.com](https://clinicalbridge-demo.onrender.com) | `hosting/render-neon` |
| CarePoint LTC | [https://carepoint-ltc-demo.onrender.com](https://carepoint-ltc-demo.onrender.com) | `main` |
| CareMatch | [https://carematch-demo.onrender.com](https://carematch-demo.onrender.com) | `main` |
| AdaCare AI | [https://adacare-demo.onrender.com](https://adacare-demo.onrender.com) | `hosting/render-neon` |
| CareFlow Rover | [https://careflow-rover-demo.onrender.com](https://careflow-rover-demo.onrender.com) | `hosting/render-neon` |

## Preservation and scope

- MyChart was rebuilt using its original synthetic demonstration data with owner approval. The expired Render database was not deleted or upgraded; Render can still clean it up under its expiry policy. This was not an export of later online edits.
- The eight other newly hosted demos use their original synthetic seed routines in new databases. Previous local test databases and the old PythonAnywhere deployment were not modified or imported.
- PubMed and OpenEvidence already used Neon; their database connections and application code were retained.
- Evaluation snapshot `620aad472b595d4cb449`, all 4,362 indexed cases, detailed outcomes, histories, source archives and screenshot evidence remain unchanged. MyChart retains 660 tests; PubMed retains 500.
- Public application links and demonstration credentials are kept in config/hosting.json, separate from frozen evaluation data.
- Private uploads for RevenuePath, ClinicalBridge and Rover use PostgreSQL-backed storage to survive Render restarts. Existing authorized download views remain in use.
- CareFlow EHR hosting is deployed from its dedicated branch; PR #69 remains open for human review before merging.

## Verification

- All 12 Render resources, including this observatory, were checked and report plan `free`.
- All nine newly configured or rebuilt apps passed browser sign-in checks; their login sessions were independently confirmed in Neon. Existing PubMed and OpenEvidence demos were also checked and retained. ClinicalBridge passed after its optional demo role selector was disabled; standard password login remains enabled.
- Five applications passed local production security checks, migration consistency and static collection. Repeated initialization preserved accounts and an edited password.
- The three database file-storage implementations passed content, collision/isolation and private-access checks.
- Observatory checks: 10 passed. Every project route has a public website link. These hosting checks do not rerun or replace historical CUA results.

## Maintenance

New app services have automatic deployment disabled so uploading evaluation records does not silently rebuild or reset demonstration environments. Deploy the configured source branch explicitly after reviewing code changes. Startup never requests a reset. Keep database URLs and application secrets in Render environment settings, never Git.

Free hosting can sleep and both providers impose usage quotas. Render free web-service hours are shared across the workspace. Avoid keep-alive monitors that consume those hours. Neon is not the old 30-day Render database trial; free tiers still do not guarantee uninterrupted availability.
