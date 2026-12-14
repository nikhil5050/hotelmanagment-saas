"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, PackageCheck, Pencil, Plus, Printer, QrCode, RefreshCw, Users } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import { toast } from "sonner";
import TableVisual from "@/components/table-visual";
import OrderPanel from "@/features/orders/order-panel";
import { Button, Empty, ErrorState, Field, Input, Modal, PageHeader, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { cn, money, qrUrl } from "@/lib/utils";
import type { TableRow } from "@/types";

type Status = "available" | "occupied" | "bill_pending";

const theme: Record<Status, { label: string; cta: string; bar: string; badge: string; num: string; dot: string; card: string }> = {
  available: { label: "Available", cta: "Tap to start order", bar: "bg-emerald-500", badge: "bg-emerald-100 text-emerald-800", num: "bg-emerald-50 text-emerald-700", dot: "bg-emerald-500", card: "hover:border-emerald-400 hover:shadow-emerald-100" },
  occupied: { label: "Occupied", cta: "View order", bar: "bg-amber-500", badge: "bg-amber-100 text-amber-800", num: "bg-amber-50 text-amber-700", dot: "bg-amber-500", card: "hover:border-amber-400 hover:shadow-amber-100" },
  bill_pending: { label: "Bill pending", cta: "Collect payment", bar: "bg-rose-500", badge: "bg-rose-100 text-rose-800", num: "bg-rose-50 text-rose-700", dot: "bg-rose-500", card: "hover:border-rose-400 hover:shadow-rose-100" },
};

export default function Tables() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["tables"], queryFn: () => api<TableRow[]>("/tables"), refetchInterval: 15_000 });
  const [open, setOpen] = useState<TableRow | null>(null);
  const [edit, setEdit] = useState<any>(null);
  const [parcel, setParcel] = useState(false);
  const [qr, setQr] = useState<TableRow | null>(null);
  const [filter, setFilter] = useState<"all" | Status>("all");
  const save = useMutation({
    mutationFn: (t: any) => t.id ? api(`/tables/${t.id}`, { method: "PUT", body: { table_number: t.table_number, capacity: Number(t.capacity) } }) : api("/tables", { body: { table_number: t.table_number, capacity: Number(t.capacity) } }),
    onSuccess: (saved: any, vars: any) => { qc.invalidateQueries({ queryKey: ["tables"] }); setEdit(null); toast.success("Table saved"); if (!vars.id && saved?.qr_token) setQr(saved); }, onError: (e: any) => toast.error(e.message),
  });
  const regen = useMutation({
    mutationFn: (id: string) => api<TableRow>(`/tables/${id}/regenerate-qr`, { method: "POST" }),
    onSuccess: (t) => { qc.invalidateQueries({ queryKey: ["tables"] }); setQr(t); toast.success("New QR generated. The old printed QR no longer works."); }, onError: (e: any) => toast.error(e.message),
  });
  const deactivate = useMutation({ mutationFn: (id: string) => api(`/tables/${id}`, { method: "DELETE" }), onSuccess: () => { qc.invalidateQueries({ queryKey: ["tables"] }); setEdit(null); toast.success("Table deactivated"); }, onError: (e: any) => toast.error(e.message) });
  const counts = (s: string) => q.data?.filter((t) => t.status === s).length ?? 0;
  const shown = (q.data ?? []).filter((t) => filter === "all" || t.status === filter);

  const tabs: { key: "all" | Status; label: string; n: number; dot?: string }[] = [
    { key: "all", label: "All", n: q.data?.length ?? 0 },
    { key: "available", label: "Available", n: counts("available"), dot: theme.available.dot },
    { key: "occupied", label: "Occupied", n: counts("occupied"), dot: theme.occupied.dot },
    { key: "bill_pending", label: "Bill pending", n: counts("bill_pending"), dot: theme.bill_pending.dot },
  ];

  return (
    <>
      <PageHeader title="Tables" description="Tap a table to take or review an order" actions={<><Button onClick={() => setParcel(true)}><PackageCheck className="h-4 w-4" />Quick parcel</Button><Button variant="secondary" onClick={() => window.open("/print/qr", "_blank")}><QrCode className="h-4 w-4" />Print all QR</Button><Button variant="secondary" onClick={() => setEdit({ table_number: "", capacity: 4 })}><Plus className="h-4 w-4" />Add table</Button></>} />

      <div className="mb-5 -mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:px-0" role="tablist" aria-label="Filter tables by status">
        {tabs.map((t) => (
          <button key={t.key} role="tab" aria-selected={filter === t.key} onClick={() => setFilter(t.key)}
            className={cn("flex shrink-0 items-center gap-2 rounded-full border px-4 py-2 text-sm font-medium transition-colors", filter === t.key ? "border-slate-900 bg-slate-900 text-white" : "border-slate-200 bg-white text-slate-700 hover:border-slate-300")}>
            {t.dot && <span className={cn("h-2.5 w-2.5 rounded-full", t.dot)} />}{t.label}
            <span className={cn("rounded-full px-2 text-xs tabular-nums", filter === t.key ? "bg-white/20" : "bg-slate-100")}>{t.n}</span>
          </button>))}
      </div>

      {q.isLoading ? <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">{Array.from({ length: 10 }).map((_, i) => <Skeleton key={i} className="h-40 rounded-2xl" />)}</div> :
        q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> :
        !q.data?.length ? <Empty title="No tables yet" hint="Add your tables (1, 2, 3, A1…) to start taking orders." action={<Button onClick={() => setEdit({ table_number: "1", capacity: 4 })}>Add first table</Button>} /> :
        !shown.length ? <Empty title="No tables in this status" hint="Pick another filter above." /> :
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4 xl:grid-cols-5">
          {shown.map((t) => { const th = theme[t.status as Status] ?? theme.available; return (
            <div key={t.id} className={cn("group relative overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition-all hover:-translate-y-0.5 hover:shadow-lg", th.card)}>
              <div className={cn("h-1.5 w-full", th.bar)} />
              <button onClick={() => setOpen(t)} className="block w-full p-3 text-left sm:p-4" aria-label={`Table ${t.table_number}, ${th.label}`}>
                <div className="flex h-[150px] items-center justify-center rounded-xl bg-[radial-gradient(circle_at_50%_40%,#f8fafc,#e2e8f0)] ring-1 ring-inset ring-slate-200/70">
                  <TableVisual number={t.table_number} seats={t.capacity} status={(t.status as Status) in theme ? (t.status as Status) : "available"} />
                </div>
                <div className="mt-3 flex items-center justify-between gap-2">
                  <div className="min-w-0 truncate text-sm font-semibold text-slate-800">Table {t.table_number}</div>
                  <div className="flex shrink-0 items-center gap-1 text-xs text-slate-500"><Users className="h-3.5 w-3.5" />{t.capacity} seats</div>
                </div>
                <div className="mt-2 flex items-center justify-between gap-2">
                  <span className={cn("rounded-full px-2.5 py-1 text-xs font-medium", th.badge)}>{th.label}</span>
                  {t.active_order_total && <span className="text-sm font-bold tabular-nums text-slate-900">{money(t.active_order_total)}</span>}
                </div>
                <div className="mt-3 flex items-center gap-1 text-xs font-medium text-slate-500 group-hover:text-slate-900">{th.cta}<ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" /></div>
              </button>
              <div className="absolute right-3 top-4 flex rounded-lg bg-white/80 backdrop-blur">
                <button onClick={() => setQr(t)} aria-label={`QR code for table ${t.table_number}`} className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700"><QrCode className="h-4 w-4" /></button>
                <button onClick={() => setEdit(t)} aria-label={`Edit table ${t.table_number}`} className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700"><Pencil className="h-4 w-4" /></button>
              </div>
            </div>); })}
        </div>}
      {open && <OrderPanel table={open} onClose={() => setOpen(null)} />}
      {parcel && <OrderPanel table={null} onClose={() => setParcel(false)} />}
      <Modal open={!!qr} onClose={() => setQr(null)} title={`QR code · Table ${qr?.table_number ?? ""}`}>
        {qr && <div className="space-y-4 text-center">
          <div className="mx-auto w-fit rounded-xl border border-slate-200 p-3"><QRCodeSVG value={qrUrl(qr.qr_token)} size={220} level="M" marginSize={1} /></div>
          <p className="text-sm text-slate-600">Guests scan this at <b>Table {qr.table_number}</b> to see the menu and order from their phone.</p>
          <p className="break-all rounded-lg bg-slate-50 p-2 text-xs text-slate-500">{qrUrl(qr.qr_token)}</p>
          <div className="flex flex-wrap justify-center gap-2">
            <Button onClick={() => window.open(`/print/qr?table=${qr.id}`, "_blank")}><Printer className="h-4 w-4" />Print QR</Button>
            <Button variant="secondary" loading={regen.isPending} onClick={() => { if (window.confirm("Generate a new QR? The old printed QR for this table will stop working.")) regen.mutate(qr.id); }}><RefreshCw className="h-4 w-4" />New QR</Button>
          </div>
        </div>}
      </Modal>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? "Edit table" : "Add table"}>
        {edit && <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(edit); }}>
          <Field label="Table number / name"><Input required maxLength={20} value={edit.table_number} onChange={(e) => setEdit({ ...edit, table_number: e.target.value })} /></Field>
          <Field label="Seating capacity"><Input type="number" min={1} max={100} required value={edit.capacity} onChange={(e) => setEdit({ ...edit, capacity: e.target.value })} /></Field>
          <div className="flex flex-wrap justify-between gap-2">
            {edit.id ? <Button type="button" variant="ghost" className="text-red-600" loading={deactivate.isPending} onClick={() => deactivate.mutate(edit.id)}>Deactivate</Button> : <span />}
            <div className="flex gap-2"><Button type="button" variant="secondary" onClick={() => setEdit(null)}>Cancel</Button><Button type="submit" loading={save.isPending}>Save</Button></div></div>
        </form>}
      </Modal>
    </>
  );
}
