import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { radioWoloPlaybackFailure } from "../lib/radioWoloPlaybackPolicy.ts";

test("only browser activation denial is labelled autoplay blocked", () => {
  assert.equal(radioWoloPlaybackFailure(new DOMException("activation", "NotAllowedError")), "blocked");
  for (const failure of [new DOMException("bad source", "NotSupportedError"), new DOMException("interrupted", "AbortError"), new Error("network"), null, "NotAllowedError"]) {
    assert.equal(radioWoloPlaybackFailure(failure), "media");
  }
});

test("media failure resets intent and retries the source, while stale play promises cannot change state", () => {
  const hook = readFileSync(new URL("../hooks/useRadioWoloListener.ts", import.meta.url), "utf8");
  assert.match(hook, /await audio\.play\(\);\s*if \(!stillCurrent\(\)\) return false/);
  assert.match(hook, /catch \(caught\) \{\s*if \(!stillCurrent\(\)\) return false/);
  assert.match(hook, /const handleMediaError = [\s\S]*?mediaKeyRef\.current = null;[\s\S]*?setPlaybackBlocked\(false\);[\s\S]*?setPlaybackError/);
  assert.match(hook, /addEventListener\("error", handleMediaError\)/);
  assert.match(hook, /removeEventListener\("error", handleMediaError\)/);
  assert.match(hook, /"playing",\s*handlePlay/);
  assert.match(hook, /addEventListener\("waiting", handlePause\)/);
  const player = readFileSync(new URL("../components/radio/RadioWoloGlobalPlayer.tsx", import.meta.url), "utf8");
  assert.match(player, /playbackError \? \(\s*<div role="status"/);
});
