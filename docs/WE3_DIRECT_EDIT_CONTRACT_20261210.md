---
id: "aoe2war.app-prodn.we3-direct-edit-contract-20261210"
title: "Direct Chat own-text edit candidate contract"
type: "working"
status: "draft"
owner: "aoe2war-web"
systems: ["app-prodn"]
audience: ["developers","operators"]
source_of_truth: "git"
authority: "source-only-unadmitted-db-operation"
reviewed_at: "2026-12-10"
review_interval_days: 14
sensitivity: "internal"
---

# Direct Chat own-text edit candidate contract

The live restricted inbox sends legacyMutations=false and the legacy PATCH
route holds. Do not remove either gate. The source-only adapter in
lib/socialDirectEditCore.mjs is not wired into the socket or HTTP routes.

The proposed independently admitted fixed RPC takes verified session actor,
target UID, positive message ID, exact observed previous body, exact previous
edit version (null for never edited or UTC with six fractional digits), and
normalized replacement body. Initial scope: actor's own ordinary private text only.
No admin override, attachments, shared Lobby copies, AI/system protocol
records, challenge notices, other participants' messages or arbitrary SQL.

WE1 must independently enforce authenticated actor/target pair membership,
author ownership, supported message class, immutable system record protection
on old and new bodies, and compare the exact current body AND edit version under transaction
locking. A changed edit must strictly advance the version; no-op does not. A stale value must return 409, not overwrite. An unchanged value
is an explicit no-op. On a genuine edit, only body and edited_at change;
invalidate that message's translations atomically. Preserve all original
creation/read/delivery timestamps, replies, pins, reactions and attachments.
No broad table grants or raw ACL changes; review triggers, ownership,
fixed search_path, role privileges, exact inverse and real isolated PostgreSQL
negative tests. No financial effect. The proposed function is not installed.

Success returns only status 200 and body {ok:true,messageId,changed:boolean}.
Denials return a bounded error code. No private body in the response or logs.
The source adapter returns success only after commit and requires readback
before retry on uncertain outcomes. The version prevents body-only ABA if the independently reviewed database
operation strictly advances it. The existing UI timestamp is rounded to
milliseconds; add a dedicated exact readback version before exposing editing.

Before wiring the exact HTTP and socket routes: agree a bounded request
encoding limit covering both old and new 1000-character bodies (including
JSON escaping), preserve origin/session checks, independent DB admission,
and publish an explicit capability only after the actual backend exists.
Refresh the authorized thread after success without discarding older pages.
Do not enable other legacy mutations or broaden current security policy.

Eight adapter fixture tests plus 31 existing focused Chat/receipt tests
passed on UID650. Fixture denials are not proof of actual PostgreSQL
authorization. No actual user message, database, role, listener or service
was changed. The production edit remains unavailable.
