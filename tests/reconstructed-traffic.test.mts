import assert from "node:assert/strict";
import test from "node:test";
import { extendTrafficDisplay, RECONSTRUCTED_ROWS } from "../lib/reconstructedTraffic.ts";
import { trafficCertifiedRuns } from "../lib/trafficChartCalendar.ts";
test("39 contiguous native aggregates, latest exact, incomplete day absent",()=>{
 const p=extendTrafficDisplay([],"2026-11-28"); assert.equal(RECONSTRUCTED_ROWS.length,39); assert.equal(p.length,39); assert.equal(p[0].date,"2026-10-20"); assert.equal(p.at(-1)?.date,"2026-11-27"); assert.deepEqual(p.at(-1)?.values,{totalTraffic:9706,suspectedHuman:469,confirmedHuman:112}); assert.ok(p.every(x=>x.provenance==="reconstructed")); assert.equal(extendTrafficDisplay([],"2026-11-27").length,38);
});
test("published wins, original unchanged, consecutive provenance change preserves every curve",()=>{
 const source=[{date:"2026-10-19",values:{totalTraffic:10695,suspectedHuman:615,confirmedHuman:283}},{date:"2026-10-20",values:{totalTraffic:10,suspectedHuman:2,confirmedHuman:1}}]; const before=JSON.stringify(source);const p=extendTrafficDisplay(source,"2026-11-28");assert.equal(p.length,40);assert.equal(p[1].values.totalTraffic,10);assert.equal(p[1].provenance,"published");assert.equal(JSON.stringify(source),before);for (const key of ["totalTraffic","suspectedHuman","confirmedHuman"]) { assert.deepEqual(trafficCertifiedRuns(p,key),[p.map((_,i)=>i)]); } assert.equal(p[1].provenance,"published"); assert.equal(p[2].provenance,"reconstructed");
});
