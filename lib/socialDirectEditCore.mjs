// Candidate contract only. No route or production SQL admission in this change.
// The WE1-reviewed fixed RPC must enforce ownership, pair membership,
// ordinary private text only, system-record protection and atomic translation
// invalidation. The adapter must never substitute legacy table DML.
const CALL = "SELECT aoe2war_direct_edit_hd_v1.edit_own_text($1::text,$2::text,$3::integer,$4::text,$5::text,$6::text) AS decision";
const uid = v => typeof v === "string" && /^[A-Za-z0-9_.:-]{1,100}$/.test(v);
const id = v => Number.isSafeInteger(v) && v > 0 && v <= 2147483647;
const fail = (status, detail) => ({status, body:{detail}});
const exact = (v, keys) => v && typeof v === "object" && !Array.isArray(v) &&
  Object.keys(v).length === keys.length && keys.every(k=>Object.hasOwn(v,k));
const text = v => typeof v === "string" && v.length <= 1000 &&
  Buffer.byteLength(v,"utf8") <= 4000 && !v.includes("\0");
// A dedicated reader must provide the exact UTC microsecond version, not
// a Date-normalized (millisecond precision) UI timestamp. Null is unedited.
const version = v => v === null || (typeof v === "string" &&
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$/.test(v) &&
  Number.isFinite(Date.parse(v)) && new Date(v).toISOString() === v.slice(0,23)+"Z");
function request(input) {
  if (!exact(input,["targetUid","messageId","expectedBody","expectedEditedAt","body"]) ||
      !uid(input.targetUid) || !id(input.messageId) ||
      !text(input.expectedBody) || !input.expectedBody.trim() || !version(input.expectedEditedAt) || !text(input.body)) return null;
  const body = input.body.replace(/\r\n?/g,"\n").trim();
  if (!body) return null;
  return {targetUid:input.targetUid,messageId:input.messageId,expectedBody:input.expectedBody,expectedEditedAt:input.expectedEditedAt,body};
}
export async function executeSocialDirectEdit({pool,verifySession,sessionToken,input,onError}) {
  const a=request(input);
  if (!a) return fail(400,"INVALID_DIRECT_EDIT_REQUEST");
  if (typeof sessionToken !== "string" || sessionToken.length < 32 || sessionToken.length > 4096)
    return fail(401,"SIGNED_SESSION_REQUIRED");
  let actor;
  try { actor=await verifySession(sessionToken); if(!uid(actor)) throw Error(); }
  catch { return fail(401,"INVALID_SIGNED_SESSION"); }
  if (actor===a.targetUid) return fail(403,"DIRECT_EDIT_DENIED");
  let db,began=false,discard=false;
  try {
    db=await pool.connect();
    await db.query("BEGIN ISOLATION LEVEL SERIALIZABLE"); began=true;
    await db.query("SET LOCAL statement_timeout = '1500ms'");
    await db.query("SET LOCAL lock_timeout = '350ms'");
    const rows=(await db.query(CALL,[actor,a.targetUid,a.messageId,a.expectedBody,a.expectedEditedAt,a.body]))?.rows;
    const d=rows?.length===1 ? rows[0].decision : null;
    if (exact(d,["status","body"]) && d.status===200 &&
        exact(d.body,["ok","messageId","changed"]) && d.body.ok===true &&
        d.body.messageId===a.messageId && typeof d.body.changed==="boolean") {
      await db.query("COMMIT"); began=false;
      return {status:200,body:{ok:true,messageId:a.messageId,changed:d.body.changed}};
    }
    if (exact(d,["status","body"]) && [400,401,403,404,409,429,503].includes(d.status) &&
        exact(d.body,["detail"]) && typeof d.body.detail==="string" &&
        /^[A-Z0-9_]{2,80}$/.test(d.body.detail)) {
      await db.query("ROLLBACK"); began=false;
      return fail(d.status,d.body.detail);
    }
    throw Error("INVALID_DIRECT_EDIT_DECISION");
  } catch(error) {
    if (began) { try { await db.query("ROLLBACK"); } catch { discard=true; } }
    else discard=true;
    if (error?.code==="40001" || error?.code==="55P03") return fail(409,"SOCIAL_EDIT_REFRESH_BEFORE_RETRY");
    onError?.("SOCIAL_DIRECT_EDIT_UNAVAILABLE");
    return fail(503,"SOCIAL_EDIT_REFRESH_BEFORE_RETRY");
  } finally { db?.release(discard); }
}
