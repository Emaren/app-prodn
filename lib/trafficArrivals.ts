/** Strict, public-only projection. Numbers enumerate admitted visits since the
 * feed began, not all-time unique persons or certified Traffic sessions. */
export type TrafficArrival = { sequence: number; countryCode: string; visits: number | null };
export type TrafficArrivalsSnapshot = { schema: 1; project: "aoe2hdbets"; generatedAt: string; counter: number; rows: TrafficArrival[] };
const regionNames = new Intl.DisplayNames(["en"], { type: "region", fallback: "none" });
const regionCodes = new Set("AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW".split(" "));
function record(raw: unknown, keys: string[]): Record<string, unknown> {
  if (!raw || typeof raw !== "object" || Array.isArray(raw) ||
      Object.keys(raw).sort().join(",") !== [...keys].sort().join(",")) throw new Error("Invalid arrival fields");
  return raw as Record<string, unknown>;
}
function integer(v: unknown, min: number, max = Number.MAX_SAFE_INTEGER): number {
  if (!Number.isSafeInteger(v) || (v as number) < min || (v as number) > max) throw new Error("Invalid arrival count");
  return v as number;
}
export function countryName(code: string) {
  return regionCodes.has(code) ? regionNames.of(code) ?? null : null;
}
export function countryFlag(code: string) {
  if (!countryName(code)) return "";
  return String.fromCodePoint(...Array.from(code, char => char.charCodeAt(0) + 127397));
}
export function normalizeTrafficArrivals(raw: unknown, now = Date.now()): TrafficArrivalsSnapshot {
  const p = record(raw, ["schema","project","generatedAt","counter","rows"]);
  if (p.schema !== 1 || p.project !== "aoe2hdbets" ||
      typeof p.generatedAt !== "string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z$/.test(p.generatedAt)) throw new Error("Invalid arrival authority");
  const at = Date.parse(p.generatedAt);
  if (!Number.isFinite(at) || at > now + 5000 || now - at > 180000) throw new Error("Stale arrival feed");
  const counter = integer(p.counter, 0);
  if (!Array.isArray(p.rows) || p.rows.length > 5 || p.rows.length > counter) throw new Error("Invalid arrival rows");
  const rows = p.rows.map(rawRow => {
    const row = record(rawRow, ["sequence","countryCode","visits"]);
    const sequence = integer(row.sequence, 1, counter);
    if (typeof row.countryCode !== "string" || !countryName(row.countryCode)) throw new Error("Unknown country");
    const visits = row.visits === null ? null : integer(row.visits, 1, 10);
    return { sequence, countryCode: row.countryCode, visits };
  });
  if (rows.some((row, i) => i > 0 && row.sequence >= rows[i-1].sequence) ||
      (rows.length > 0 && rows[0].sequence !== counter) || (counter > 0 && rows.length === 0)) throw new Error("Invalid arrival order");
  return { schema: 1, project: "aoe2hdbets", generatedAt: p.generatedAt, counter, rows };
}

/** A stale or regressed feed must never mark cached rows as current. */
export function acceptTrafficArrivalProgress(previous: TrafficArrivalsSnapshot | null, next: TrafficArrivalsSnapshot): TrafficArrivalsSnapshot {
  if (previous && (next.counter < previous.counter || Date.parse(next.generatedAt) < Date.parse(previous.generatedAt))) {
    throw new Error("Regressed arrival feed");
  }
  return next;
}
