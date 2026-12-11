// Owner-native aggregate export, 2026-11-28T19:13:11.769291Z.
// No certification, no database writes. The original certified API remains authoritative.
import type { PublicTrafficPoint } from "./publicTraffic.ts";
export const RECONSTRUCTED_AS_OF = "2026-11-28T19:13:11.769291Z";
export const RECONSTRUCTED_ROWS = [
[5795,138,8],[6820,149,8],[6327,182,14],[8838,594,29],[6837,585,70],[5745,193,29],[5779,545,106],[6761,603,143],[6858,813,231],[7546,933,338],[10545,1963,634],[11043,1662,434],
[12953,1707,524],[15322,2060,686],[15199,1816,619],[12862,1866,590],[10111,967,349],[8136,90,13],[8078,310,11],[10525,302,18],[11009,696,21],[13833,693,33],[9645,501,23],[11095,484,76],[9071,466,76],[10308,393,75],[10439,615,85],[14263,1205,111],[14253,828,45],[10401,523,23],[9012,284,12],[7466,241,4],[7236,232,9],[9281,321,7],[19786,1355,125],[17410,998,82],[11942,803,113],[11204,665,95],[9706,469,112],
] as const;
export type DisplayTrafficPoint = PublicTrafficPoint & { provenance: "published" | "reconstructed" };
export function extendTrafficDisplay(published: readonly PublicTrafficPoint[], todayUtc: string): DisplayTrafficPoint[] {
  const byDay = new Map<string, DisplayTrafficPoint>();
  // Certified points always win, including later V3 replacements.
  for (const p of published) byDay.set(p.date, {...p, provenance: "published"});
  RECONSTRUCTED_ROWS.forEach(([totalTraffic, suspectedHuman, confirmedHuman], i) => {
    const date = new Date(Date.UTC(2026,9,20+i)).toISOString().slice(0,10);
    if (date >= todayUtc || byDay.has(date)) return;
    if (![totalTraffic,suspectedHuman,confirmedHuman].every(v=>Number.isSafeInteger(v)&&v>=0) || totalTraffic<suspectedHuman || suspectedHuman<confirmedHuman) throw new Error("Invalid reconstruction snapshot");
    byDay.set(date,{date,provenance:"reconstructed",values:{totalTraffic,suspectedHuman,confirmedHuman}});
  });
  return [...byDay.values()].sort((a,b)=>a.date.localeCompare(b.date));
}
