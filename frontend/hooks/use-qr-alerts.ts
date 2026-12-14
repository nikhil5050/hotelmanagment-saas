"use client";
import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { api } from "@/lib/api";

type Ev = { kind: "order" | "bill"; table: string | null; order_number: number | null; new: boolean };
const KEY = "qr-alert-sound";
let ctx: AudioContext | null = null;

// Browsers only allow audio after a user gesture, so the context is created/resumed on the first click or key press.
function audio(): AudioContext | null {
  if (typeof window === "undefined") return null;
  const AC = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AC) return null;
  ctx ??= new AC();
  if (ctx.state === "suspended") void ctx.resume();
  return ctx;
}

function tone(c: AudioContext, freq: number, start: number, dur: number) {
  const o = c.createOscillator(), g = c.createGain();
  o.type = "sine"; o.frequency.value = freq;
  g.gain.setValueAtTime(0.0001, c.currentTime + start);
  g.gain.exponentialRampToValueAtTime(0.4, c.currentTime + start + 0.02);
  g.gain.exponentialRampToValueAtTime(0.0001, c.currentTime + start + dur);
  o.connect(g).connect(c.destination);
  o.start(c.currentTime + start); o.stop(c.currentTime + start + dur + 0.05);
}

/** new order = rising two-note chime, bill request = three quick high beeps */
export function playAlert(kind: "order" | "bill") {
  const c = audio();
  if (!c || c.state !== "running") return false;
  if (kind === "bill") [0, 0.2, 0.4].forEach((s) => tone(c, 1320, s, 0.15));
  else { tone(c, 660, 0, 0.25); tone(c, 880, 0.22, 0.4); }
  return true;
}

/** Polls guest (QR) activity while a staff screen is open: sound + toast + refresh of tables/orders/kitchen. */
export function useQrAlerts(enabled: boolean) {
  const qc = useQueryClient();
  const [soundOn, setSoundOn] = useState(true);
  const soundRef = useRef(true);
  const cursor = useRef<string | null>(null);

  useEffect(() => { const v = localStorage.getItem(KEY) !== "off"; setSoundOn(v); soundRef.current = v; }, []);
  useEffect(() => {
    const unlock = () => audio();
    window.addEventListener("pointerdown", unlock, { once: true });
    window.addEventListener("keydown", unlock, { once: true });
    return () => { window.removeEventListener("pointerdown", unlock); window.removeEventListener("keydown", unlock); };
  }, []);

  const toggle = useCallback(() => {
    const v = !soundRef.current;
    soundRef.current = v; setSoundOn(v); localStorage.setItem(KEY, v ? "on" : "off");
    if (v) playAlert("order"); // preview, and unlocks audio
  }, []);

  useEffect(() => {
    if (!enabled) return;
    let stop = false;
    const poll = async () => {
      if (document.hidden && cursor.current) return; // still catches up when the tab is shown again
      try {
        const r = await api<{ events: Ev[]; cursor: string }>("/orders/qr-alerts", { params: { since: cursor.current } });
        if (stop) return;
        cursor.current = r.cursor;
        if (!r.events.length) return;
        qc.invalidateQueries({ queryKey: ["tables"] }); qc.invalidateQueries({ queryKey: ["orders"] }); qc.invalidateQueries({ queryKey: ["kitchen"] });
        const bill = r.events.some((e) => e.kind === "bill");
        if (soundRef.current) playAlert(bill ? "bill" : "order");
        for (const e of r.events.slice(0, 3)) {
          const t = e.table ? `Table ${e.table}` : "A table";
          toast(e.kind === "bill" ? `${t} is coming to the counter to pay` : e.new ? `New QR order — ${t}` : `${t} added more items`, { duration: 8000 });
        }
      } catch { /* offline / signed out: try again next tick */ }
    };
    poll();
    const id = setInterval(poll, 5000);
    return () => { stop = true; clearInterval(id); };
  }, [enabled, qc]);

  return { soundOn, toggle };
}
