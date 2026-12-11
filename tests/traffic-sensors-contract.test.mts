import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const read = (path: string) =>
  readFileSync(new URL("../" + path, import.meta.url), "utf8");

test("public Traffic chart retains its three series, sensors remain canonical", () => {
  const page = read("app/traffic/page.tsx");
  const chart = page.match(/<PremiumTimeSeriesChart[\s\S]*?\/>/)?.[0];
  assert.equal(chart, [
    '<PremiumTimeSeriesChart',
    '            title="Traffic"',
    '            points={displayPoints}',
    '            series={SERIES}',
    '            variant="traffic"',
    '            speedReadyRoute="/traffic"',
    '          />',
  ].join("\n"));
  assert.ok(page.indexOf("<ObservedTrafficSensors") > page.indexOf(chart!));
  assert.match(page, /const lastPublishedDay = points\.at\(-1\)\?\.date/);
  assert.match(page, /color: "#f5c65b"/);
  assert.match(page, /color: "#5aa9ff"/);
  assert.match(page, /color: "#42f1b5"/);
  assert.doesNotMatch(page, /"use client"/);
});

test("Traffic Sensors are a subsystem, not a replacement for independent Kingdom Sensors", () => {
  const page = read("app/kingdom-sensors/page.tsx");
  const trafficPage = read("app/traffic/page.tsx");
  const component = read("components/traffic/TrafficSensors.tsx");
  assert.match(page, /KingdomInstruments kind="sensors"/);
  assert.match(trafficPage, /<ObservedTrafficSensors/);
  assert.match(component, /Traffic Sensors/);
  assert.match(component, /KINGDOM SENSORS \/ TRAFFIC SUBSYSTEM/);
  assert.match(component, /href="\/kingdom-sensors"/);
  assert.doesNotMatch(component, /\/api\/admin\/|\.env|127\.0\.0\.1/);
});

test("missing public country, path and dwell aggregates remain unavailable rather than fabricated", () => {
  const component = read("components/traffic/TrafficSensors.tsx");
  assert.match(component, /TOP FIVE COUNTRIES/);
  assert.match(component, /TOP FIVE PAGES/);
  assert.match(component, /OBSERVED TIME ON SITE/);
  assert.match(component, /NOT CERTIFIED/);
  assert.match(component, /BROWSER OBSERVED/);
  assert.match(component, /excluded at zero seconds/);
  assert.match(read("lib/publicTrafficInsights.ts"), /positiveDurationSessions/);
  assert.match(read("lib/publicTrafficInsights.ts"), /"OBSERVED_ONLY"/);
  assert.match(component, /Not yet verified/);
  assert.match(component, /21_618_093/);
  assert.match(component, /756_819/);
  assert.match(component, /86_956/);
  assert.match(component, /37_399/);
  assert.match(component, /originalPoints\.every/);
  assert.match(component, /originalTotals\.confirmedHuman === originalSeal\.totals\.confirmedHuman/);
  assert.match(component, /HISTORICAL SNAPSHOT MATCH/);
  assert.match(component, /Published snapshot digest \(reference\)/);
  assert.match(component, /request rows, not visitors/);
  assert.match(component, /const available = points\.length > 0/);
  assert.match(component, /HISTORICAL ARCHIVE \/ READ ONLY/);
  assert.doesNotMatch(component, /fetch\(|setInterval|traffic_browser_events/);
});

test("Traffic instrumentation defaults open and uses only the canonical server-loaded points", () => {
  const component = read("components/traffic/TrafficSensors.tsx");
  const page = read("app/traffic/page.tsx");
  assert.match(component, /<details open/);
  assert.match(component, /points\.reduce/);
  assert.match(component, /points\.slice\(-30\)/);
  assert.match(component, /lastPublishedDay/);
  assert.match(component, /lagDays/);
  assert.match(page, /await loadPublicTraffic\(\)/);
  assert.match(page, /await loadTrafficBrowserInsights\(\)/);
  assert.match(page, /<Suspense fallback=/);
  assert.match(page, /async function ObservedTrafficSensors/);
  assert.doesNotMatch(page, /Promise\.allSettled/);
  assert.match(read("lib/publicTrafficInsights.ts"), /controller\.abort\(\), 16000/);
});


test("Traffic keeps provenance available without repeated warning banners", () => {
  const page = read("app/traffic/page.tsx");
  const sensors = read("components/traffic/TrafficSensors.tsx");
  const chart = read("components/observatory/PremiumTimeSeriesChart.tsx");
  assert.match(page, /<details[\s\S]*?Data coverage and methodology[\s\S]*?provisional reconstructed days[\s\S]*?awaiting independent certification[\s\S]*?Certified replacements take precedence[\s\S]*?<\/details>/);
  assert.match(page, /Published archive delayed/);
  assert.doesNotMatch(page, /RECONSTRUCTED — NOT CERTIFIED|CERTIFICATION DELAYED —/);
  assert.match(chart, /hoveredPoint\.provenance === "reconstructed" \? " · RECONSTRUCTED \/ PROVISIONAL"/);
  assert.match(sensors, /Visitor insights/);
  assert.doesNotMatch(sensors, /The people behind the signal/);
});


test("country ranks show real aggregate counts and decorative flags, not simulated arrivals", () => {
  const component = read("components/traffic/TrafficSensors.tsx");
  assert.match(component, /Last 7 completed UTC days · browser IDs/);
  assert.match(component, /flagEmojiForCountryRegion\(row\.name\)/);
  assert.match(component, /country\.observedBrowserIds \?\? country\.uniqueBrowserIds/);
  assert.match(component, /row\.smallCohort \? "1–4" : compact\(row\.amount\)/);
  assert.doesNotMatch(component, /recentVisitors|Math\.random|setInterval|traffic_browser_events/);
});
