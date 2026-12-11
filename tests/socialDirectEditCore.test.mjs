import test from "node:test";
import assert from "node:assert/strict";
import {executeSocialDirectEdit as run} from "../lib/socialDirectEditCore.mjs";
const input={targetUid:"Zodiac",messageId:17,expectedBody:"Original",expectedEditedAt:null,body:" Revised "};
const good={status:200,body:{ok:true,messageId:17,changed:true}};
function fixture({decision=good,actor="Emaren",sqlError,commitError=false,rollbackError=false}={}) {
  const events=[];
  const db={async query(q,p){events.push([q,p]);if(q.startsWith("SELECT")){if(sqlError)throw Object.assign(Error(),{code:sqlError});return {rows:[{decision}]};}if(q==="COMMIT"&&commitError)throw Error();if(q==="ROLLBACK"&&rollbackError)throw Error();},release(discard){events.push(["release",discard]);}};
  return {events,args:{pool:{connect:async()=>db},verifySession:async()=>actor,sessionToken:"x".repeat(40),input}};
}
test("own-text edit uses fixed operation, verified actor and expected body; success follows commit",async()=>{
  const f=fixture();assert.deepEqual(await run(f.args),good);
  assert.deepEqual(f.events.find(e=>e[0].startsWith("SELECT"))[1],["Emaren","Zodiac",17,"Original",null,"Revised"]);
  assert.deepEqual(f.events.slice(-2),[["COMMIT",undefined],["release",false]]);
});
test("extra actor, invalid IDs, oversized or empty text fail before DB",async()=>{
  for(const i of [{...input,actorUid:"Zodiac"},{...input,messageId:0},{...input,messageId:2147483648},{...input,body:" "},{...input,body:"x".repeat(1001)},{...input,expectedBody:null},{...input,body:"\0"}]){
    const f=fixture();assert.equal((await run({...f.args,input:i})).status,400);assert.equal(f.events.length,0);
  }
});
test("exact edit version preserves submillisecond precision; truncated or malformed versions fail",async()=>{
  const exact="2026-12-10T23:01:02.123456Z";
  const f=fixture();assert.equal((await run({...f.args,input:{...input,expectedEditedAt:exact}})).status,200);
  assert.equal(f.events.find(e=>e[0].startsWith("SELECT"))[1][4],exact);
  for(const v of ["2026-12-10T23:01:02.123Z","2026-02-30T23:01:02.123456Z","bad",undefined]){
    const g=fixture();assert.equal((await run({...g.args,input:{...input,expectedEditedAt:v}})).status,400);assert.equal(g.events.length,0);
  }
});
test("unsigned, invalid session and self-target never access DB",async()=>{
  for(const extra of [{sessionToken:"bad"},{verifySession:async()=>{throw Error();}},{verifySession:async()=>"Zodiac"}]){
    const f=fixture();assert.ok([401,403].includes((await run({...f.args,...extra})).status));assert.equal(f.events.length,0);
  }
});
test("RPC ownership, immutable record and stale-content denials roll back",async()=>{
  for(const [status,detail] of [[403,"DIRECT_EDIT_DENIED"],[404,"DIRECT_EDIT_NOT_FOUND"],[409,"DIRECT_EDIT_STALE"]]){
    const f=fixture({decision:{status,body:{detail}}});assert.deepEqual(await run(f.args),{status,body:{detail}});assert.ok(f.events.some(e=>e[0]==="ROLLBACK"));assert.ok(!f.events.some(e=>e[0]==="COMMIT"));
  }
});
test("foreign or malformed success cannot be committed",async()=>{
  for(const body of [{...good.body,messageId:18},{...good.body,changed:"true"},{...good.body,privateBody:"secret"}]){
    const f=fixture({decision:{status:200,body}});assert.equal((await run(f.args)).status,503);assert.ok(!f.events.some(e=>e[0]==="COMMIT"));
  }
});
test("unchanged edit permits explicit no-op result",async()=>{
  const f=fixture({decision:{status:200,body:{...good.body,changed:false}}});assert.equal((await run(f.args)).body.changed,false);
});
test("serialization and uncertain commit require refresh, failed rollback discards connection",async()=>{
  const a=fixture({sqlError:"40001"});assert.equal((await run(a.args)).status,409);
  const b=fixture({commitError:true,rollbackError:true});assert.equal((await run(b.args)).status,503);assert.deepEqual(b.events.at(-1),["release",true]);
});
