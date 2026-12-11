import assert from "node:assert/strict";
import test from "node:test";
import { readRadioFeedbackIngress } from "../lib/radioWoloFeedbackIngress.ts";
const origin = "https://aoe2war.com";
const valid = {listenerId:"123e4567-e89b-42d3-a456-426614174000",event:"rate",rating:7};
const body = JSON.stringify(valid);
function req(b: BodyInit = body, h: Record<string,string> = {}) {
  return new Request(origin+"/api/radio/feedback",{method:"POST",headers:{
    host:"aoe2war.com",origin,"content-type":"application/json",...h},body:b});
}
for (const [name,event] of [["rate",valid],["heartbeat",{listenerId:valid.listenerId,event:"heartbeat"}],["interaction",{listenerId:valid.listenerId,event:"interact",interaction:"volume"}]]) {
  test("normal client "+name,async()=>assert.deepEqual(await readRadioFeedbackIngress(req(JSON.stringify(event))),{ok:true,value:event}));
}
test("JSON charset",async()=>assert.equal((await readRadioFeedbackIngress(req(body,{"content-type":"application/json; charset=utf-8"}))).ok,true));
for(const [name,b,h,status] of [
  ["foreign origin",body,{origin:"https://foreign.example"},403],
  ["missing origin",body,{origin:""},403],
  ["text",body,{"content-type":"text/plain"},415],
  ["multipart",body,{"content-type":"multipart/form-data"},415],
  ["declared too large",body,{"content-length":"4097"},413],
  ["actual too large",JSON.stringify({value:"a".repeat(4096)}),{},413],
  ["invalid length",body,{"content-length":"no"},400],
  ["malformed","{",{},400],
  ["array","[]",{},400],
  ["null","null",{},400],
  ["invalid utf8",new Uint8Array([0xff]),{},400],
] as const) test(name,async()=>{
  const result=await readRadioFeedbackIngress(req(b,h));
  assert.equal(result.ok,false);
  assert.equal("status" in result && result.status,status);
});
test("exact 4096 bytes",async()=>{
  const text=JSON.stringify({v:"a".repeat(4088)});
  assert.equal(new TextEncoder().encode(text).length,4096);
  assert.equal((await readRadioFeedbackIngress(req(text))).ok,true);
});
