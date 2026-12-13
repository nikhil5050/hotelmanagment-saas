"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Users } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import OrderPanel from "@/features/orders/order-panel";
import { Button, Empty, ErrorState, Field, Input, Modal, PageHeader, Skeleton, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";
import { cn, money } from "@/lib/utils";
import type { TableRow } from "@/types";

const ring = { available: "border-emerald-300 bg-emerald-50 hover:border-emerald-500", occupied: "border-amber-300 bg-amber-50 hover:border-amber-500", bill_pending: "border-red-300 bg-red-50 hover:border-red-500" };

export default function Tables() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["tables"], queryFn: () => api<TableRow[]>("/tables"), refetchInterval: 15_000 });
  const [open, setOpen] = useState<TableRow | null>(null);
  const [edit, setEdit] = useState<any>(null);
  const save = useMutation({
    mutationFn: (t: any) => t.id ? api(`/tables/${t.id}`, { method: "PUT", body: { table_number: t.table_number, capacity: Number(t.capacity) } }) : api("/tables", { body: { table_number: t.table_number, capacity: Number(t.capacity) } }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["tables"] }); setEdit(null); toast.success("Table saved"); }, onError: (e: any) => toast.error(e.message),
  });
  const deactivate = useMutation({ mutationFn: (id: string) => api(`/tables/${id}`, { method: "DELETE" }), onSuccess: () => { qc.invalidateQueries({ queryKey: ["tables"] }); setEdit(null); toast.success("Table deactivated"); }, onError: (e: any) => toast.error(e.message) });
  const counts = (s: string) => q.data?.filter((t) => t.status === s).length ?? 0;
  return (
    <>
      <PageHeader title="Tables" description="Tap a table to take or review an order" actions={<Button onClick={() => setEdit({ table_number: "", capacity: 4 })}><Plus className="h-4 w-4" />Add table</Button>} />
      <div className="mb-4 flex flex-wrap gap-3 text-sm"><span>🟢 Available {counts("available")}</span><span>🟠 Occupied {counts("occupied")}</span><span>🔴 Bill pending {counts("bill_pending")}</span></div>
      {q.isLoading ? <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">{Array.from({ length: 10 }).map((_, i) => <Skeleton key={i} className="h-28" />)}</div> :
        q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> :
        !q.data?.length ? <Empty title="No tables yet" hint="Add your tables (1, 2, 3, A1…) to start taking orders." action={<Button onClick={() => setEdit({ table_number: "1", capacity: 4 })}>Add first table</Button>} /> :
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {q.data.map((t) => (
            <div key={t.id} className={cn("relative rounded-xl border-2 p-3 transition-colors", ring[t.status])}>
              <button onClick={() => setOpen(t)} className="block w-full text-left" aria-label={`Table ${t.table_number}, ${t.status.replace("_", " ")}`}>
                <div className="text-2xl font-bold">{t.table_number}</div>
                <div className="mt-1 flex items-center gap-1 text-xs text-slate-600"><Users className="h-3.5 w-3.5" />{t.capacity}</div>
                <div className="mt-2"><StatusBadge status={t.status} /></div>
                {t.active_order_total && <div className="mt-1 text-sm font-semibold tabular-nums">{money(t.active_order_total)}</div>}
              </button>
              <button onClick={() => setEdit(t)} aria-label={`Edit table ${t.table_number}`} className="absolute right-2 top-2 rounded p-1 text-slate-400 hover:bg-white hover:text-slate-700"><Pencil className="h-4 w-4" /></button>
            </div>))}
        </div>}
      {open && <OrderPanel table={open} onClose={() => setOpen(null)} />}
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? "Edit table" : "Add table"}>
        {edit && <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(edit); }}>
          <Field label="Table number / name"><Input required maxLength={20} value={edit.table_number} onChange={(e) => setEdit({ ...edit, table_number: e.target.value })} /></Field>
          <Field label="Seating capacity"><Input type="number" min={1} max={100} required value={edit.capacity} onChange={(e) => setEdit({ ...edit, capacity: e.target.value })} /></Field>
          <div className="flex justify-between gap-2">
            {edit.id ? <Button type="button" variant="ghost" className="text-red-600" loading={deactivate.isPending} onClick={() => deactivate.mutate(edit.id)}>Deactivate</Button> : <span />}
            <div className="flex gap-2"><Button type="button" variant="secondary" onClick={() => setEdit(null)}>Cancel</Button><Button type="submit" loading={save.isPending}>Save</Button></div></div>
        </form>}
      </Modal>
    </>
  );
}
