"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Printer } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import Receipt from "@/components/receipt";
import { Button, Confirm, ErrorState, Field, Input, PageHeader, Skeleton, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";
import type { Bill } from "@/types";

export default function BillDetail() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["bill", id], queryFn: () => api<Bill>(`/bills/${id}`) });
  const [voiding, setVoiding] = useState(false); const [reason, setReason] = useState("");
  const voidIt = useMutation({ mutationFn: () => api(`/bills/${id}/void`, { body: { reason } }), onSuccess: () => { qc.invalidateQueries(); setVoiding(false); toast.success("Bill voided"); }, onError: (e: any) => toast.error(e.fieldErrors?.[0]?.message ?? e.message) });
  if (q.isLoading) return <Skeleton className="h-96" />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const b = q.data!;
  return (
    <>
      <Link href="/bills" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-600"><ArrowLeft className="h-4 w-4" />All bills</Link>
      <PageHeader title={`Bill #${b.bill_number}`} description={`Table ${b.table_number} · Order #${b.order_number}`} actions={<>
        <StatusBadge status={b.status} />
        <Link href={`/print/bill/${b.id}?auto=1`} target="_blank"><Button><Printer className="h-4 w-4" />Print / Reprint</Button></Link>
        {b.status === "final" && <Button variant="danger" onClick={() => setVoiding(true)}>Void bill</Button>}</>} />
      {b.status === "voided" && <p className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-800">Voided: {b.void_reason}. Voided bills are excluded from sales reports.</p>}
      <div className="overflow-x-auto rounded-xl bg-slate-100 p-4"><div className="mx-auto shadow" style={{ width: "fit-content" }}><Receipt bill={b} /></div></div>
      <Confirm open={voiding} danger title="Void this bill?" message="The bill stays in history marked VOID and is removed from sales totals. This cannot be undone and is audit-logged." confirmLabel="Void bill" loading={voidIt.isPending} onClose={() => setVoiding(false)} onConfirm={() => voidIt.mutate()}>
        <div className="mt-4"><Field label="Reason (required)"><Input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={300} /></Field></div>
      </Confirm>
    </>
  );
}
