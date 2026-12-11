import { isUserOnlineSameOrigin, readUserOnlineJsonBody } from "@/lib/userOnlinePresenceGuards";

export const RADIO_FEEDBACK_MAX_JSON_BYTES = 4096;

/** Only the request boundary. Database and listener ownership remain separately admitted. */
export async function readRadioFeedbackIngress(request: Request) {
  if (!isUserOnlineSameOrigin(request)) {
    return { ok: false as const, status: 403, error: "Same-origin request required" };
  }
  const contentType = request.headers.get("content-type")?.split(";", 1)[0].trim().toLowerCase();
  if (contentType !== "application/json") {
    return { ok: false as const, status: 415, error: "JSON body required" };
  }
  return readUserOnlineJsonBody(request, RADIO_FEEDBACK_MAX_JSON_BYTES);
}
