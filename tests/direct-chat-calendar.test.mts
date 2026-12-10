import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const panel = readFileSync(new URL("../components/contact/ContactInboxPanel.tsx", import.meta.url), "utf8");

test("calendar separators render in both inbox surfaces and all view modes", () => {
  assert.match(panel, /function formatDateDivider[\s\S]*?year: "numeric"/);
  assert.match(panel, /const dateChanged = !sameCalendarDay\(previous\?\.createdAt \?\? null, message\.createdAt\)/);
  assert.doesNotMatch(panel, /row\.type === "date" && mode !== "page"/);
  assert.match(panel, /<DateDivider label=\{row\.label\} viewMode=\{chatViewMode\}/);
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
