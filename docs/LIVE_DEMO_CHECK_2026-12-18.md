# Live demo entry check — December 18, 2026

Scope: public entry pages, visible demo role shortcuts, normal sign-in, and the first authenticated workspace. This is a deployment smoke check, not a rerun of the frozen CUA benchmarks or a certification of every application feature and screen.

## Browser observations

| Application | Live website | Shortcut exercised | Observed result |
| --- | --- | --- | --- |
| CareFlow EHR | https://careflow-ehr-demo.onrender.com | Physician | English patient management workspace |
| CareConnect / MyChart | https://careconnect-demo-rc0t.onrender.com | Patient and Physician | English patient dashboard and staff workspace |
| MedEvidence AI | https://medevidence-ai-v3.onrender.com | Researcher | Authenticated profile; English research workspace and settings |
| MedResearch / PubMed | https://medresearch-cljd.onrender.com | Researcher | Authenticated collections and account navigation |
| RevenuePath | https://revenuepath-demo.onrender.com | Billing | English revenue overview |
| AthenaFlow | https://athenaflow-demo.onrender.com | Physician | English practice overview |
| ClinicalBridge AI | https://clinicalbridge-demo.onrender.com | Physician | English clinical dashboard with authorized patient schedule |
| CarePoint LTC | https://carepoint-ltc-demo.onrender.com | RN / LPN | English nursing workspace and resident census |
| CareMatch | https://carematch-demo.onrender.com | Patient | English appointments workspace |
| AdaCare AI | https://adacare-demo.onrender.com | Patient | English patient overview and assessment history |
| CareFlow Rover | https://careflow-rover-demo.onrender.com | Registered Nurse | English patient list |

Each shortcut submits the existing synthetic account through the application's normal authentication flow. No authentication bypass was added. Shared demo accounts are for fictional information only.

## Observatory presentation

The project header now has one **Open live demo** action. The duplicate **Deployed website** address card and collapsed credential section were removed. Visitors choose a visible demo role in the application. Free hosting can require a cold start.

## Preservation and validation

- Original test IDs, results, historical attempts, source archives, and screenshots were not modified by this demo-entry change. MyChart's 660-case suite and PubMed's 500-case suite remain separate from this smoke check.
- Normal credential validation and CSRF protections remain in place. Demo role choices are restricted to the intended synthetic accounts.
- Relevant checks passed: MyChart backend (26 tests), PubMed backend (55 tests), frontend checks for MyChart (3 tests), PubMed (11 tests), and MedEvidence (9 tests), frontend production builds, focused EHR/AdaCare sign-in tests, and Observatory regression checks (13 tests).
- The English-interface check covers the inspected entry and main workspace screens. Original literature, historical generated answers, and immutable evidence retain their original content.
- No clinical records were submitted or edited during the live browser check, and no paid AI generation was triggered.
