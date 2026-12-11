import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { sameCalendarDay, formatDateDivider } from "../components/contact/chatCalendar.ts";

const panel = readFileSync(new URL("../components/contact/ContactInboxPanel.tsx", import.meta.url), "utf8");

test("calendar separators render in both inbox surfaces and all view modes", () => {
  assert.match(panel, /import \{ sameCalendarDay, formatDateDivider \}/);
  assert.match(panel, /const dateChanged = !sameCalendarDay\(previous\?\.createdAt \?\? null, message\.createdAt\)/);
  assert.doesNotMatch(panel, /row\.type === "date" && mode !== "page"/);
  assert.match(panel, /<DateDivider label=\{row\.label\} viewMode=\{chatViewMode\}/);
});

test("viewer-local midnight, not UTC rollover, divides the conversation", () => {
  const previousTZ = process.env.TZ;
  process.env.TZ = "America/Edmonton";
  try {
    assert.equal(sameCalendarDay("2026-12-10T23:59:00Z", "2026-12-11T00:01:00Z"), true);
    assert.equal(sameCalendarDay("2026-12-11T06:59:00Z", "2026-12-11T07:00:00Z"), false);
    assert.equal(sameCalendarDay("2026-11-01T07:30:00Z", "2026-11-01T08:30:00Z"), true);
    assert.equal(sameCalendarDay("2027-01-01T06:59:00Z", "2027-01-01T07:00:00Z"), false);
    assert.match(formatDateDivider("2027-01-01T06:59:00Z"), /2026/);
    assert.match(formatDateDivider("2027-01-01T07:00:00Z"), /2027/);
    assert.equal(sameCalendarDay(null, "2026-12-11T07:00:00Z"), false);
    assert.equal(sameCalendarDay("bad", "bad"), false);
    assert.equal(formatDateDivider("bad"), "Unknown date");
  } finally {
    if (previousTZ === undefined) delete process.env.TZ;
    else process.env.TZ = previousTZ;
  }
});

test("message-action errors do not replace the conversation or change the fetch-error gate", () => {
  assert.match(panel, /\{actionError \? \([\s\S]*?role="alert"[\s\S]*?\{actionError\}/);
  assert.match(panel, /\) : error \? \(/);
  for (const name of ["ContactEmarenWorkspace.tsx", "HeaderInboxControl.tsx"]) {
    const source = readFileSync(new URL("../components/contact/" + name, import.meta.url), "utf8");
    assert.match(source, /actionError=\{actionError\}/);
    assert.match(source, /catch \(actionError\) \{\s*if \(selectedTargetUidRef\.current === target\) setActionError/);
    assert.match(source, /if \(!legacyMutationsRef\.current\)/);
  }
});
