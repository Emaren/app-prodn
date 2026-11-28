import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  normalizePublicTrafficPayload,
  normalizeArchiveCalculationUtc,
} from "../lib/publicTraffic.ts";

test("public Traffic normalization excludes the partial current UTC day", () => {
  const result = normalizePublicTrafficPayload(
    {
      coverage_started_at: "2026-09-09T00:00:00Z",
      coverage_ended_at: "2026-09-11T12:00:00Z",
      archive_calculated_at: "2026-09-11T12:00:00Z",
      points: [
        {
          date: "2026-09-10",
          values: {
            totalTraffic: 100,
            suspectedHuman: 70,
            confirmedHuman: 40,
          },
        },
        {
          date: "2026-09-11",
          values: {
            totalTraffic: 9,
            suspectedHuman: 7,
            confirmedHuman: 4,
          },
        },
      ],
    },
    "2026-09-11",
  );

  assert.deepEqual(
    result.points.map((point) => point.date),
    ["2026-09-10"],
  );
});

test("public Traffic normalization fails closed on impossible audience hierarchy", () => {
  assert.throws(
    () =>
      normalizePublicTrafficPayload(
        {
          points: [
            {
              date: "2026-09-10",
              calculatedAt: "2026-09-11T06:15:00Z",
              values: {
                totalTraffic: 5,
                suspectedHuman: 7,
                confirmedHuman: 4,
              },
            },
          ],
        },
        "2026-09-11",
      ),
    /Canonical Traffic hierarchy failed/,
  );
});


test("Traffic page preloads canonical data on the server without a client fetch waterfall", () => {
  const page = readFileSync("app/traffic/page.tsx", "utf8");
  const route = readFileSync("app/api/traffic/public/route.ts", "utf8");

  assert.doesNotMatch(page, /^"use client"/m);
  assert.doesNotMatch(page, /useEffect|fetch\("\/api\/traffic\/public/);
  assert.match(page, /await loadPublicTraffic\(\)/);
  assert.match(page, /await loadTrafficBrowserInsights\(\)/);
  assert.match(page, /<Suspense fallback=/);
  assert.ok(page.indexOf("<ObservedTrafficSensors") > page.indexOf("<PremiumTimeSeriesChart"));
  assert.match(route, /await loadPublicTraffic\(\)/);
});

test("a 06:15 archive cannot publish today's partial result after UTC midnight", () => {
  const result = normalizePublicTrafficPayload({
    archive_calculated_at: "2026-10-19T06:15:00Z",
    points: [
      { date: "2026-10-18", values: { totalTraffic: 700, suspectedHuman: 65, confirmedHuman: 27 } },
      { date: "2026-10-19", values: { totalTraffic: 21, suspectedHuman: 2, confirmedHuman: 1 } },
    ],
  }, "2026-10-20");
  assert.deepEqual(result.points.map(p => p.date), ["2026-10-18"]);
});

test("completed previous day appears when next-day calculation proves midnight", () => {
  const result = normalizePublicTrafficPayload({
    archive_calculated_at: "2026-10-20T06:15:00Z",
    points: [{ date: "2026-10-19", values: { totalTraffic: 800, suspectedHuman: 90, confirmedHuman: 50 } }],
  }, "2026-10-20");
  assert.equal(result.points[0].values.totalTraffic, 800);
});

test("legacy backend without timestamps omits the risky previous day", () => {
  const result = normalizePublicTrafficPayload({
    points: [
      { date: "2026-10-18", values: { totalTraffic: 100, suspectedHuman: 40, confirmedHuman: 12 } },
      { date: "2026-10-19", values: { totalTraffic: 1, suspectedHuman: 0, confirmedHuman: 0 } },
    ],
  }, "2026-10-20");
  assert.deepEqual(result.points.map(p => p.date), ["2026-10-18"]);
});

test("missing counts must never be interpreted as observed zero", () => {
  assert.throws(() => normalizePublicTrafficPayload({
    archive_calculated_at: "2026-10-20T06:15:00Z",
    points: [{ date: "2026-10-19", values: { totalTraffic: 100, confirmedHuman: 10 } }],
  }, "2026-10-20"), /Invalid canonical Traffic potential/);
});

test("invalid calendar dates and future dates cannot appear on chart", () => {
  const result = normalizePublicTrafficPayload({
    archive_calculated_at: "2026-10-20T06:15:00Z",
    points: [
      { date: "2026-10-40", values: { totalTraffic: 1, suspectedHuman: 1, confirmedHuman: 1 } },
      { date: "2026-10-21", values: { totalTraffic: 1, suspectedHuman: 1, confirmedHuman: 1 } },
    ],
  }, "2026-10-20");
  assert.equal(result.points.length, 0);
});

test("legacy archive frozen on October 14 hides its unverified last day even on October 20", () => {
  const result = normalizePublicTrafficPayload({
    coverage_ended_at: "2026-10-14",
    points: [
      { date: "2026-10-12", values: { totalTraffic: 7050, suspectedHuman: 648, confirmedHuman: 292 } },
      { date: "2026-10-13", values: { totalTraffic: 6971, suspectedHuman: 330, confirmedHuman: 190 } },
      { date: "2026-10-14", values: { totalTraffic: 907, suspectedHuman: 115, confirmedHuman: 60 } },
    ],
  }, "2026-10-20");
  assert.deepEqual(result.points.map(p => p.date), ["2026-10-12", "2026-10-13"]);
});

test("per-row calculation timestamp permits last day only if its UTC day ended before calculation", () => {
  const result = normalizePublicTrafficPayload({
    points: [
      { date: "2026-10-13", calculatedAt: "2026-10-14T06:17:00Z", values: { totalTraffic: 6971, suspectedHuman: 330, confirmedHuman: 190 } },
      { date: "2026-10-14", calculatedAt: "2026-10-14T06:17:00Z", values: { totalTraffic: 907, suspectedHuman: 115, confirmedHuman: 60 } },
    ],
  }, "2026-10-20");
  assert.deepEqual(result.points.map(p => p.date), ["2026-10-13"]);
});

test("Traffic archive provenance is exact UTC metadata, never synthetic daily points",()=>{
  const value=normalizePublicTrafficPayload({
    coverage_started_at:"2026-06-11",
    coverage_ended_at:"2026-10-19",
    archive_calculated_at:"2026-10-20T21:36:55.213038+00:00",
    points:[
      {date:"2026-10-19",values:{totalTraffic:100,suspectedHuman:20,confirmedHuman:5}},
    ],
  },"2026-11-11");
  assert.equal(value.archiveCalculatedAt,"2026-10-20T21:36:55.213Z");
  assert.deepEqual(value.points.map(p=>p.date),["2026-10-19"]);
  assert.equal(value.points.length,1);
});

test("invalid/missing archive calculation is unavailable, not inferred from today",()=>{
  for(const invalid of [undefined,null,"","yesterday","2026-99-99T12:00:00Z",
                        "2026-10-20","2026-10-20T21:00:00"]) {
    assert.equal(normalizeArchiveCalculationUtc(invalid),null);
    assert.equal(normalizePublicTrafficPayload({archive_calculated_at:invalid,points:[]},
      "2026-11-11").archiveCalculatedAt,null);
  }
});

test("original Traffic page distinguishes certified and reconstructed coverage and source stamps",()=>{
  const s=readFileSync("app/traffic/page.tsx","utf8");
  assert.match(s,/LAST PUBLISHED UTC DAY:/);
  assert.match(s,/\(CERTIFIED\)/);
  assert.match(s,/THROUGH \{lastDisplayedDay/);
  assert.match(s,/reconstructed, not independently certified days/);
  assert.match(s,/Archive calculated:/);
  assert.match(s,/archiveCalculatedAt = report\.archiveCalculatedAt/);
  assert.match(s,/timestamp identifies the source snapshot, not certification/);
  assert.match(s,/<PremiumTimeSeriesChart/);
  assert.doesNotMatch(s,/Recent observations graph|backfillMissingDays/);
});

const versionedTrafficFixture = () => ({
  archive_calculated_at: "2026-11-27T01:00:00Z",
  metric_transition: { first_date: "2026-11-25", from_version: "legacy-canonical-session",
    to_version: "v3-utc-day-slice", description: "V3 day-local model" },
  points: [
    { date: "2026-10-19", values: { totalTraffic: 100, suspectedHuman: 20, confirmedHuman: 4 } },
    { date: "2026-11-25", metricVersion: "v3-utc-day-slice", values: { totalTraffic: 110, suspectedHuman: 22, confirmedHuman: 5 } },
  ],
});

test("V3 proxy preserves the real first certified metric transition without backfill", () => {
  const result = normalizePublicTrafficPayload(versionedTrafficFixture(), "2026-11-27");
  assert.deepEqual(result.metricTransition, { firstDate: "2026-11-25",
    fromVersion: "legacy-canonical-session", toVersion: "v3-utc-day-slice" });
  assert.equal(result.points[0].metricVersion, undefined);
  assert.equal(result.points[1].metricVersion, "v3-utc-day-slice");
  assert.deepEqual(result.points.map(p => p.date), ["2026-10-19", "2026-11-25"]);
  const page = readFileSync("app/traffic/page.tsx", "utf8");
  assert.match(page, /metricTransition = report.metricTransition/);
  assert.match(page, /Metric definition changes on/);
});

test("V3 proxy rejects absent, orphan, premature and mixed metric transition evidence", () => {
  const make = versionedTrafficFixture;
  const f = make();
  assert.throws(() => normalizePublicTrafficPayload({ ...f, metric_transition: undefined }, "2026-11-27"), /metric transition/);
  assert.throws(() => normalizePublicTrafficPayload({ ...f, points: f.points.slice(0,1) }, "2026-11-27"), /metric transition/);
  assert.throws(() => normalizePublicTrafficPayload({ ...f, metric_transition: {...f.metric_transition, first_date: "2026-11-24"} }, "2026-11-27"), /metric transition/);
  assert.throws(() => normalizePublicTrafficPayload({ ...f, points: [...f.points, {...f.points[0], date:"2026-11-26"}] }, "2026-11-27"), /metric transition/);
  assert.throws(() => normalizePublicTrafficPayload({ ...f, points: [{...f.points[0], metricVersion:"unknown"}, f.points[1]] }, "2026-11-27"), /metric transition/);
  assert.throws(() => normalizePublicTrafficPayload(f, "2026-11-25"), /metric transition/);
  assert.throws(() => normalizePublicTrafficPayload({...f, points:[f.points[0], {...f.points[1], calculatedAt:"2026-11-25T01:00:00Z"}]}, "2026-11-27"), /metric transition/);
});

test("legacy-only history has no invented metric transition", () => {
  const f = versionedTrafficFixture();
  const result = normalizePublicTrafficPayload({archive_calculated_at:f.archive_calculated_at,points:[f.points[0]]},"2026-11-27");
  assert.equal(result.metricTransition, undefined);
  assert.equal(result.points.length, 1);
});
