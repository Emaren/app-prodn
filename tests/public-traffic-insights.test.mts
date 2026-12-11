import assert from "node:assert/strict";
import test from "node:test";
import { normalizeTrafficBrowserInsights } from "../lib/publicTrafficInsights.ts";

const valid = () => ({
  ok: true,
  status: "OBSERVED_ONLY",
  source: "browser_beacon",
  scope: "last_7_completed_utc_days",
  from_day: "2026-10-14",
  through_day: "2026-10-20",
  coverage: {
    browser_page_views: 120,
    geolocated_page_views: 110,
    observed_browser_sessions: 30,
    positive_duration_sessions: 22,
    excluded_zero_duration_sessions: 8,
    rows_scanned: 370,
  },
  top_countries: [{ name: "Canada", unique_browser_ids: 20, small_cohort: false }],
  top_pages: [{ path: "/traffic", page_views: 19 }],
  average_visible_seconds: 94,
});

test("a bounded completed-day observed browser cohort normalizes without implying human certification", () => {
  const result = normalizeTrafficBrowserInsights(valid(), "2026-10-21");
  assert.equal(result.status, "OBSERVED_ONLY");
  assert.equal(result.coverage.positiveDurationSessions, 22);
  assert.equal(result.coverage.excludedZeroDurationSessions, 8);
  assert.equal(result.averageVisibleSeconds, 94);
  assert.deepEqual(result.topPages, [{ path: "/traffic", pageViews: 19 }]);
});

test("rejects a report containing the current UTC day", () => {
  assert.throws(
    () => normalizeTrafficBrowserInsights(
      { ...valid(), through_day: "2026-10-21" }, "2026-10-21",
    ),
    /current\/invalid UTC day/,
  );
});

test("rejects inconsistent qualifying and excluded duration cohorts", () => {
  const raw = valid();
  raw.coverage.excluded_zero_duration_sessions = 4;
  assert.throws(
    () => normalizeTrafficBrowserInsights(raw, "2026-10-21"),
    /Inconsistent observed browser coverage/,
  );
});

test("rejects countries below the five-identifier privacy floor", () => {
  const raw = valid();
  raw.top_countries[0].unique_browser_ids = 4;
  assert.throws(
    () => normalizeTrafficBrowserInsights(raw, "2026-10-21"),
    /privacy threshold/,
  );
});

test("accepts exact observed country aggregates while preserving compatible legacy fields", () => {
  const raw = valid();
  raw.top_countries = [
    { name: "Canada", unique_browser_ids: 19, small_cohort: false, observed_browser_ids: 19 },
    { name: "United States", unique_browser_ids: 14, small_cohort: false, observed_browser_ids: 14 },
    { name: "Netherlands", unique_browser_ids: 6, small_cohort: false, observed_browser_ids: 6 },
    { name: "Germany", unique_browser_ids: null, small_cohort: true, observed_browser_ids: 3 },
    { name: "France", unique_browser_ids: null, small_cohort: true, observed_browser_ids: 1 },
  ] as unknown as typeof raw.top_countries;
  const result = normalizeTrafficBrowserInsights(raw, "2026-10-21");
  assert.equal(result.topCountries.length, 5);
  assert.deepEqual(result.topCountries.at(-1), {
    name: "France", uniqueBrowserIds: null, smallCohort: true, observedBrowserIds: 1,
  });
});

test("rejects unsuppressed tiny counts or mismatched privacy marker", () => {
  const raw = valid();
  raw.top_countries = [{
    name: "Germany", unique_browser_ids: null, small_cohort: false,
  }] as unknown as typeof raw.top_countries;
  assert.throws(
    () => normalizeTrafficBrowserInsights(raw, "2026-10-21"),
    /Invalid country small-cohort suppression/,
  );
  raw.top_countries[0] = {
    name: "Germany", unique_browser_ids: 3, small_cohort: false,
  };
  assert.throws(
    () => normalizeTrafficBrowserInsights(raw, "2026-10-21"),
    /privacy threshold/,
  );
});

test("rejects an inconsistent exact country aggregate before public rendering", () => {
  const raw = valid();
  raw.top_countries = [{
    name: "Germany", unique_browser_ids: null, small_cohort: true,
    observed_browser_ids: 6,
  }] as unknown as typeof raw.top_countries;
  assert.throws(
    () => normalizeTrafficBrowserInsights(raw, "2026-10-21"),
    /Country aggregate disagrees/,
  );
  raw.top_countries = [{
    name: "Canada", unique_browser_ids: 7, small_cohort: false,
    observed_browser_ids: 4,
  }] as unknown as typeof raw.top_countries;
  assert.throws(
    () => normalizeTrafficBrowserInsights(raw, "2026-10-21"),
    /Country aggregate disagrees/,
  );
});

test("continues accepting the old API until the exact aggregate backend deploys", () => {
  const raw = valid();
  raw.top_countries = [{
    name: "China", unique_browser_ids: null, small_cohort: true,
  }] as unknown as typeof raw.top_countries;
  const result = normalizeTrafficBrowserInsights(raw, "2026-10-21");
  assert.deepEqual(result.topCountries[0], {
    name: "China", uniqueBrowserIds: null,
    smallCohort: true, observedBrowserIds: null,
  });
});

test("rejects fabricated zero duration when qualifying visits exist", () => {
  const raw = valid();
  raw.average_visible_seconds = null as unknown as number;
  assert.throws(
    () => normalizeTrafficBrowserInsights(raw, "2026-10-21"),
    /Average duration\/qualifying cohort disagreement/,
  );
});

test("rejects unapproved status or invalid public path", () => {
  assert.throws(
    () => normalizeTrafficBrowserInsights(
      { ...valid(), status: "CERTIFIED_HUMAN" }, "2026-10-21",
    ),
    /Unexpected browser evidence status/,
  );
  const raw = valid();
  raw.top_pages[0].path = "/admin/secret";
  assert.throws(
    () => normalizeTrafficBrowserInsights(raw, "2026-10-21"),
    /Invalid page/,
  );
});

test("optional returning-browser aggregates preserve old reports and suppress small cohorts", () => {
  assert.equal(normalizeTrafficBrowserInsights(valid(), "2026-10-21").returningBrowserCounts, null);
  for (const returning of [5, 10, 15, null]) {
    const result = normalizeTrafficBrowserInsights({ ...valid(),
      returning_browser_counts: [{ name: "Canada", returning_browser_ids: returning }],
    }, "2026-10-21");
    assert.deepEqual(result.returningBrowserCounts, [{ name: "Canada", returningBrowserIds: returning }]);
  }
});

test("invalid optional returning evidence is discarded without hiding valid rankings", () => {
  for (const rows of [
    [], null, {}, [{ name: "Canada", returning_browser_ids: 0 }],
    [{ name: "Canada", returning_browser_ids: 4 }],
    [{ name: "Canada", returning_browser_ids: 16 }],
    [{ name: "Canada", returning_browser_ids: 21 }],
    [{ name: "Canada", returning_browser_ids: "8" }],
    [{ name: "Canada", returning_browser_ids: 5.5 }],
    [{ name: "Germany", returning_browser_ids: 8 }],
    [{ name: "Canada", returning_browser_ids: 8, visitor_id: "synthetic" }],
    [{ name: "Canada", returning_browser_ids: 8 }, { name: "Canada", returning_browser_ids: 8 }],
  ]) {
    const result = normalizeTrafficBrowserInsights({ ...valid(), returning_browser_counts: rows }, "2026-10-21");
    assert.equal(result.returningBrowserCounts, null);
    assert.equal(result.topCountries[0].name, "Canada");
  }
});
