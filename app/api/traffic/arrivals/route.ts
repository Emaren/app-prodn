import { NextResponse } from "next/server";
import { open } from "node:fs/promises";
import { constants } from "node:fs";
import { realpath } from "node:fs/promises";
import { normalizeTrafficArrivals } from "@/lib/trafficArrivals";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export async function GET() {
  const headers = { "Cache-Control": "no-store" };
  try {
    const root = "/var/lib/aoe2war-traffic-arrivals";
    const directory = root + "/public";
    const path = directory + "/current.json";
    for (const [name, uid] of [[root, 0], [directory, 1000]] as const) {
      const dir = await open(name, constants.O_RDONLY | constants.O_DIRECTORY | constants.O_NOFOLLOW);
      try {
        const st = await dir.stat();
        if (!st.isDirectory() || st.uid !== uid || (st.mode & 0o777) !== 0o755 ||
            await realpath(name) !== name) throw new Error("Invalid directory custody");
      } finally { await dir.close(); }
    }
    const file = await open(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
    try {
      const stat = await file.stat();
      // Require the dedicated Traffic operator publication; no raw traffic DB access.
      if (!stat.isFile() || stat.uid !== 1000 || stat.nlink !== 1 ||
          (stat.mode & 0o022) !== 0 || stat.size < 2 || stat.size > 8192) throw new Error("Invalid snapshot custody");
      const bytes = Buffer.alloc(stat.size + 1);
      const { bytesRead } = await file.read(bytes, 0, bytes.length, 0);
      const after = await file.stat();
      if (bytesRead !== stat.size || after.size !== stat.size || after.mtimeMs !== stat.mtimeMs ||
          after.ctimeMs !== stat.ctimeMs) throw new Error("Changed snapshot");
      return NextResponse.json(normalizeTrafficArrivals(JSON.parse(bytes.subarray(0, bytesRead).toString("utf8"))), { headers });
    } finally { await file.close(); }
  } catch {
    return NextResponse.json({ status: "unavailable" }, { headers, status: 503 });
  }
}
