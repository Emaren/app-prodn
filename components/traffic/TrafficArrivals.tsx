"use client";
import { useEffect, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { countryFlag, countryName, normalizeTrafficArrivals, type TrafficArrivalsSnapshot } from "@/lib/trafficArrivals";

function countryGradient(code: string) {
  const hue = (code.charCodeAt(0) * 31 + code.charCodeAt(1) * 17) % 360;
  return `linear-gradient(105deg, hsl(${hue} 53% 26% / .65), hsl(${(hue + 34) % 360} 42% 15% / .38) 55%, #07121c 100%)`;
}
export default function TrafficArrivals() {
  const [snapshot, setSnapshot] = useState<TrafficArrivalsSnapshot | null>(null);
  const [online, setOnline] = useState(false);
  const reduced = useReducedMotion();
  useEffect(() => {
    let stopped = false, pending: ReturnType<typeof setTimeout> | undefined;
    let controller: AbortController | undefined;
    const run = async () => {
      if (stopped || document.hidden || controller) return;
      controller = new AbortController();
      const timeout = setTimeout(() => controller?.abort(), 4000);
      try {
        const result = await fetch("/api/traffic/arrivals", { cache: "no-store", signal: controller.signal });
        if (!result.ok) throw new Error("Unavailable");
        const next = normalizeTrafficArrivals(await result.json());
        if (!stopped) {
          setSnapshot(previous => previous && (next.counter < previous.counter ||
            Date.parse(next.generatedAt) < Date.parse(previous.generatedAt)) ? previous : next);
          setOnline(true);
        }
      } catch { if (!stopped) setOnline(false); }
      finally {
        clearTimeout(timeout); controller = undefined;
        if (!stopped && !document.hidden) pending = setTimeout(run, 15000);
      }
    };
    const visible = () => { if (pending) clearTimeout(pending); if (document.hidden) controller?.abort(); else void run(); };
    document.addEventListener("visibilitychange", visible);
    void run();
    return () => { stopped = true; if (pending) clearTimeout(pending); controller?.abort(); document.removeEventListener("visibilitychange", visible); };
  }, []);
  return <section aria-labelledby="traffic-arrivals-heading" className="rounded-[1.35rem] border border-white/10 bg-black/20 px-4 py-5 sm:px-6">
    <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
      <div><h3 id="traffic-arrivals-heading" className="font-mono text-[11px] font-bold tracking-[0.21em] text-sky-200">WORLD ARRIVALS</h3>
        <p className="mt-1 text-xs text-slate-400">Recent classified visits · country only</p></div>
      <span role="status" className="font-mono text-xs text-slate-300">{online ? "RECENT ARRIVALS" : snapshot ? "LAST AVAILABLE" : "AWAITING VERIFIED FEED"}</span>
    </div>
    {snapshot && snapshot.rows.length ? <ol className="space-y-2 overflow-hidden">
      <AnimatePresence initial={false}>
        {snapshot.rows.map(row => <motion.li key={row.sequence} layout={!reduced} initial={reduced ? false : { opacity: 0, y: -16 }} animate={{ opacity: 1, y: 0 }} exit={reduced ? undefined : { opacity: 0 }} transition={{ duration: reduced ? 0 : .35 }}
          style={{ background: countryGradient(row.countryCode) }} className="flex min-h-[74px] items-center gap-4 rounded-xl border border-white/10 px-4 py-3">
          <span aria-hidden="true" className="text-4xl sm:text-5xl">{countryFlag(row.countryCode)}</span>
          <div className="min-w-0 flex-1"><div className="font-mono text-[10px] uppercase tracking-[.18em] text-slate-300">Visitor from</div>
          <div className="truncate text-lg font-semibold text-white">{countryName(row.countryCode)}</div></div>
          <div className="text-right"><div className="font-mono text-sm font-bold tabular-nums text-white">#{row.sequence.toLocaleString("en-CA")}</div>
          {row.visits !== null ? <div className="text-xs text-slate-300">{row.visits === 1 ? "First recorded visit" : row.visits === 10 ? "10+ recorded visits" : `Visit ${row.visits}`}</div> : null}</div>
        </motion.li>)}
      </AnimatePresence>
    </ol> : <p className="py-5 text-sm text-slate-400">{online ? "No qualifying visits recorded yet." : "Arrival feed unavailable."}</p>}
    <p className="mt-3 text-[10px] text-slate-500">Counter covers qualifying visits since this feed began, not unique people. Arrivals are delayed for classification and privacy; return counts are recorded browser visits, when available.</p>
  </section>;
}
