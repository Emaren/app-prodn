import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
const read = (name: string) => readFileSync(new URL("../components/contact/" + name, import.meta.url), "utf8");
const panel = read("ContactInboxPanel.tsx");

test("edit remains inline and waits for explicit successful acknowledgement", () => {
  assert.doesNotMatch(panel, /window\.prompt\("Edit private message"/);
  assert.match(panel, /<textarea aria-label="Edit private message" value=\{editDraft\}/);
  assert.match(panel, /const saved = await onInboxAction\(/);
  assert.match(panel, /if \(saved === true\) setEditDraft\(null\);\s*else setEditFailed\(true\)/);
  assert.match(panel, /Edit not saved\. Your changes are still here\./);
  assert.match(panel, /editBusyRef\.current = true/);
  assert.match(panel, /disabled=\{editPending\}/);
});

test("both existing handlers preserve admission and reject mismatched edit responses", () => {
  for (const name of ["ContactEmarenWorkspace.tsx", "HeaderInboxControl.tsx"]) {
    const source = read(name);
    assert.match(source, /if \(!legacyMutationsRef\.current\)/);
    assert.match(source, /action\.action === "edit_message" && \(selectedTargetUidRef\.current !==/);
    assert.match(source, /Edit result could not be confirmed in this conversation\./);
    assert.match(source, /return selectedTargetUidRef\.current === target/);
    assert.match(source, /catch \(actionError\) \{[\s\S]*?return false;/);
  }
});
