import assert from "node:assert/strict";
import test from "node:test";
import {appendClanLink,clanHttpUrl,clanYouTubeId} from "../lib/clanLinkPolicy.ts";
test("Yarn and GIF URL remain sendable text without a remote fetch",()=>{
 const url="https://memes.yarn.co/yarn-clip/example/gif";
 assert.equal(appendClanLink("Jim!",url),"Jim!\n"+url);
 assert.equal(appendClanLink("x".repeat(1200),url),null);
 assert.equal(clanHttpUrl("javascript:alert(1)"),null);
 assert.equal(clanHttpUrl("https://user:secret@example.com/"),null);
});
test("Bing wrapped YouTube can be previewed locally, unknown destinations cannot",()=>{
 const target="https://www.youtube.com/watch?v=90WD_ats6eE";
 const wrap=(url:string)=>"https://www.bing.com/ck/a?u=a1"+Buffer.from(url).toString("base64url");
 assert.equal(clanYouTubeId(wrap(target)),"90WD_ats6eE");
 assert.equal(clanYouTubeId(target),"90WD_ats6eE");
 assert.equal(clanYouTubeId(wrap("https://127.0.0.1/private")),null);
 assert.equal(clanYouTubeId(wrap("https://youtube.com.evil.example/watch?v=90WD_ats6eE")),null);
 assert.equal(clanYouTubeId("https://evil.example/ck/a?u="+wrap(target).split("=")[1]),null);
});
