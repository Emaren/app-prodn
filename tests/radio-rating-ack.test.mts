import assert from "node:assert/strict";
import test from "node:test";
import {radioRatingBinding, ratingAckMatches, readBoundRating} from "../lib/radioWoloRatingAck.ts";
const id="123e4567-e89b-42d3-a456-426614174000";
const epoch="2026-11-24T22:00:00.000Z";
const url="/api/radio/station/audio/"+id;
const binding=radioRatingBinding(url,epoch)!;
const feedback={rating:7,assetPublicId:id,stationStartedAt:epoch};
const good={ok:true,stored:true,feedback};
test("exact binding",()=>assert.deepEqual(binding,{expectedAssetPublicId:id,expectedStationStartedAt:epoch}));
for(const [name,media,start] of [["query",url+"?x=1",epoch],["other route","/api/radio/tracks/"+id,epoch],["bad ID","/api/radio/station/audio/no",epoch],["missing epoch",url,null],["noncanonical epoch",url,"2026-11-24T22:00:00Z"],["invalid epoch",url,"x"],["off-air",null,epoch]] as const)
 test(name,()=>assert.equal(radioRatingBinding(media,start),null));
test("committed exact ACK",()=>assert.equal(ratingAckMatches(good,binding,7),true));
for(const [name,p] of [["legacy HTTP success",{ok:true,rating:7}],["ignored",{...good,stored:false}],["missing stored",{...good,stored:undefined}],["string stored",{...good,stored:"true"}],["false ok",{...good,ok:false}],["wrong rating",{...good,feedback:{...feedback,rating:8}}],["string rating",{...good,feedback:{...feedback,rating:"7"}}],["wrong track",{...good,feedback:{...feedback,assetPublicId:"other"}}],["wrong epoch",{...good,feedback:{...feedback,stationStartedAt:"2026-11-24T21:00:00.000Z"}}],["missing feedback",{ok:true,stored:true}],["null",null]] as const)
 test(name,()=>assert.equal(ratingAckMatches(p,binding,7),false));
test("invalid requested rating",()=>assert.equal(ratingAckMatches({...good,feedback:{...feedback,rating:11}},binding,11),false));
test("bound read",()=>assert.deepEqual(readBoundRating({feedback},binding),{rating:7}));
test("bound no rating",()=>assert.deepEqual(readBoundRating({feedback:{...feedback,rating:null}},binding),{rating:null}));
test("unbound read denied",()=>assert.equal(readBoundRating({feedback:{rating:7}},binding),null));
test("stale read denied",()=>assert.equal(readBoundRating({feedback:{...feedback,stationStartedAt:"old"}},binding),null));
test("invalid read rating denied",()=>assert.equal(readBoundRating({feedback:{...feedback,rating:0}},binding),null));


test("rating controls wait for a bound read and do not queue writes to a legacy backend", async () => {
  const { readFileSync } = await import("node:fs");
  const hook = readFileSync(new URL("../hooks/useRadioWoloFeedback.ts", import.meta.url), "utf8");
  const player = readFileSync(new URL("../components/radio/RadioWoloGlobalPlayer.tsx", import.meta.url), "utf8");
  assert.match(hook, /ratingReadyRef\.current = false;\s*setRatingReady\(false\)/);
  assert.match(hook, /if \(current\(\)\) \{\s*committedRatingRef\.current = result\.rating;\s*ratingReadyRef\.current = true/);
  assert.match(hook, /if \(!ratingReadyRef\.current\) return/);
  assert.match(hook, /generation !== ratingGenerationRef\.current \|\| !ratingReadyRef\.current/);
  assert.match(player, /disabled=\{!radioFeedback\.ratingReady\}/);
});

test("account context invalidates ratings without authorizing playback or entering the request", async () => {
  const { readFileSync } = await import("node:fs");
  const hook = readFileSync(new URL("../hooks/useRadioWoloFeedback.ts", import.meta.url), "utf8");
  const player = readFileSync(new URL("../components/radio/RadioWoloGlobalPlayer.tsx", import.meta.url), "utf8");
  assert.match(hook, /input\.stationAuthenticated !== Boolean\(user\?\.uid\)/);
  assert.match(hook, /ratingActorKey, assetPublicId, stationStartedAt/);
  assert.match(hook, /postFeedback\(\{listenerId, event:"rate", rating:nextRating, \.\.\.expected\}\)/);
  assert.doesNotMatch(player, /useUserAuth/);
});
