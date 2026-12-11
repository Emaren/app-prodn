import assert from "node:assert/strict";
import test from "node:test";
import { flagEmojiForCountryRegion } from "../lib/countryRegionFlags.ts";

test("known aggregate country names render their existing shared flag", () => {
  for (const [country, flag] of [["Canada","🇨🇦"],["United States","🇺🇸"],["United Kingdom","🇬🇧"],["Germany","🇩🇪"],["Brazil","🇧🇷"]]) {
    assert.equal(flagEmojiForCountryRegion(country), flag);
  }
});

test("unrecognized or absent geography uses a neutral globe", () => {
  for (const country of [null, undefined, "", "Unknown"]) assert.equal(flagEmojiForCountryRegion(country), "🌐");
});
