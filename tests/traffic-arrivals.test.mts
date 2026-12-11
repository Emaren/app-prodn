import assert from "node:assert/strict";
import test from "node:test";
import { acceptTrafficArrivalProgress, countryFlag, countryName, normalizeTrafficArrivals } from "../lib/trafficArrivals.ts";
const now=Date.parse("2026-11-28T23:00:00Z");
type MutableRow = Record<string, unknown>;
type MutableFeed = {schema:number;project:string;generatedAt:string;counter:number;rows:MutableRow[]};
const valid=(): MutableFeed=>({schema:1, project:"aoe2hdbets",generatedAt:new Date(now).toISOString(), counter:42, rows:[{sequence:42,countryCode:"CA",visits:10},{sequence:41,countryCode:"US",visits:null}]});
test("projects only bounded anonymous numbered visits",()=>{const p=normalizeTrafficArrivals(valid(),now);assert.equal(p.rows[0].sequence,42);assert.equal(countryFlag("CA"),"🇨🇦");assert.equal(countryName("US"),"United States");});
test("no leakage, duplicate rows, invalid geography, false counters or stale publication",()=>{
  for(const edit of [
    (p:MutableFeed)=>p.rows[0].ip="127.0.0.1",
    (p:MutableFeed)=>p.rows[0].visitorId="private",
    (p:MutableFeed)=>p.rows[0].countryCode="ZZ",
    (p:MutableFeed)=>p.rows[0].visits=11,
    (p:MutableFeed)=>p.rows[1].sequence=42,
    (p:MutableFeed)=>p.counter=41,
    (p:MutableFeed)=>p.generatedAt=new Date(now-181000).toISOString(),
    (p:MutableFeed)=>p.generatedAt=new Date(now+6000).toISOString(),
    (p:MutableFeed)=>p.rows=Array.from({length:6},()=>p.rows[0]),
  ]) {const p=valid();edit(p);assert.throws(()=>normalizeTrafficArrivals(p,now));}
});
test("empty starts at zero; missing data is never zero",()=>{assert.equal(normalizeTrafficArrivals({...valid(),counter:0,rows:[]},now).counter,0);assert.throws(()=>normalizeTrafficArrivals(null,now));assert.throws(()=>normalizeTrafficArrivals({...valid(),rows:[]},now));});

test("regressed snapshots cannot mark the retained arrival feed current",()=>{
  const prior=normalizeTrafficArrivals(valid(),now);
  assert.equal(acceptTrafficArrivalProgress(null,prior),prior);
  assert.equal(acceptTrafficArrivalProgress(prior,prior),prior);
  const lower=normalizeTrafficArrivals({...valid(),counter:41,rows:[{sequence:41,countryCode:"US",visits:null}]},now);
  const older=normalizeTrafficArrivals({...valid(),generatedAt:new Date(now-1000).toISOString()},now);
  assert.throws(()=>acceptTrafficArrivalProgress(prior,lower),/Regressed/);
  assert.throws(()=>acceptTrafficArrivalProgress(prior,older),/Regressed/);
  const higher=normalizeTrafficArrivals({...valid(),counter:43,rows:[{sequence:43,countryCode:"CA",visits:1}]},now);
  assert.equal(acceptTrafficArrivalProgress(prior,higher),higher);
});
