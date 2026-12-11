---
id: "aoe2war.app-prodn.traffic-reconstructed-display-20261128"
title: "Traffic reconstructed display successor, 2026-11-28"
type: "reference"
status: "draft"
owner: "aoe2war-web"
systems: ["app-prodn", "traffic-api"]
audience: ["developers", "operators", "ai-agents"]
source_of_truth: "git"
authority: "nonfinancial-source-review-only"
reviewed_at: "2026-11-28"
review_interval_days: 7
sensitivity: "restricted"
---

# Traffic reconstructed display successor, 2026-11-28


The owner explicitly prioritizes current original three-series Traffic visibility over waiting for historical independent certification. This supersedes the earlier certified-only *display* policy, not the certified ledger, signature, or append policy. Native root-owned reconstruction receipt exporter returned all 39 days October 20 through November 27 at 19:13:11.769291 UTC; no gaps, counts satisfy total >= potential >= confirmed. Source `lib/reconstructedTraffic.ts` contains the aggregate-only snapshot; no raw visitor identities or private logs are published. Preserve original published history and certified API without changes. One graph only, explicit reconstructed provenance in hover with continuous curves across consecutive dates sharing the same metric definition, certified points win on date collision. No incomplete UTC day, zero interpolation, or GET/IP substitute. Sensor aggregates remain on the original certified rail. The snapshot is static; ongoing daily reconstruction and publication remain separate outstanding work. Nov 27 = 9706 / 469 / 112. 35/35 focused native Node tests passed on implementation 9ff8c6d93df8bbe1fcba6f5363184c0fb97b8b4e. This is not native production acceptance. Exact source CI and protected release remain required. No financial scope or storage retirement.
