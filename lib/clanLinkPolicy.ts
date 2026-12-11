// Text links never cause a server fetch. Only strict YouTube IDs become embeds.
export function clanHttpUrl(raw: string): string | null {
  if (raw.length > 4096 || /[\u0000-\u0020\u007f]/.test(raw)) return null;
  try {
    const url = new URL(/^www\./i.test(raw) ? "https://" + raw : raw);
    if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) return null;
    return url.href;
  } catch { return null; }
}
export function appendClanLink(draft: string, raw: string): string | null {
  const url = clanHttpUrl(raw);
  if (!url) return null;
  const next = draft + (draft.trim() ? "\n" : "") + url;
  return next.length <= 1200 ? next : null;
}
function directYouTube(raw: string): string | null {
  const normalized = clanHttpUrl(raw);
  if (!normalized) return null;
  const url = new URL(normalized);
  if (url.protocol !== "https:" || url.port) return null;
  const host = url.hostname.toLowerCase();
  const parts = url.pathname.split("/").filter(Boolean);
  const id = host === "youtu.be" ? parts[0] :
    ["youtube.com","www.youtube.com","m.youtube.com","music.youtube.com","youtube-nocookie.com","www.youtube-nocookie.com"].includes(host)
      ? url.searchParams.get("v") ?? (["embed","live","shorts"].includes(parts[0]) ? parts[1] : null) : null;
  return id && /^[A-Za-z0-9_-]{11}$/.test(id) ? id : null;
}
export function clanYouTubeId(raw: string): string | null {
  const direct = directYouTube(raw);
  if (direct) return direct;
  const normalized = clanHttpUrl(raw);
  if (!normalized) return null;
  const url = new URL(normalized);
  // Bing search result wrappers carry a URL in a1-prefixed base64url form.
  // Decode locally, no redirect, no DNS lookup, no SSRF, no other embed hosts.
  if (url.protocol !== "https:" || url.port || !["www.bing.com","bing.com"].includes(url.hostname) || url.pathname !== "/ck/a") return null;
  const encoded = url.searchParams.get("u");
  if (!encoded || !/^a1[A-Za-z0-9_-]{1,2048}={0,2}$/.test(encoded)) return null;
  try {
    return directYouTube(atob(encoded.slice(2).replace(/-/g,"+").replace(/_/g,"/")));
  } catch { return null; }
}
