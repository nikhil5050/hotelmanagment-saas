"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Badge, Button, Card, Empty, ErrorState, Field, Input, Modal, PageHeader, Pager, Select, Skeleton, Table, Td, Textarea, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate, money } from "@/lib/utils";
import type { Page, Plan, SubPayment } from "@/types";

const blank = () => ({ restaurant_id: "", plan_id: "", amount: "", method: "upi", reference_number: "", payment_date: new Date().toISOString().slice(0, 10), notes: "", verify: true, renew: true, billing_cycle: "monthly" });

export default function Payments() {
  const qc = useQueryClient();
  const [page, setPage] = useState(1);
  const [f, setF] = useState<any>(null);
  const q = useQuery({ queryKey: ["admin", "payments", page], queryFn: () => api<Page<SubPayment>>("/admin/subscription-payments", { aud: "admin", params: { page, page_size: 25 } }), placeholderData: (p) => p });
  const rests = useQuery({ queryKey: ["admin", "restaurants", "all"], queryFn: () => api<any>("/admin/restaurants", { aud: "admin", params: { page_size: 100 } }), enabled: !!f });
  const plans = useQuery({ queryKey: ["admin", "plans"], queryFn: () => api<Plan[]>("/admin/plans", { aud: "admin" }), enabled: !!f });
  const inv = () => qc.invalidateQueries({ queryKey: ["admin"] });
  const rec = useMutation({
    mutationFn: () => api("/admin/subscription-payments", { aud: "admin", body: {
      restaurant_id: f.restaurant_id, plan_id: f.plan_id || null, amount: String(f.amount), method: f.method,
      reference_number: f.reference_number || null, payment_date: f.payment_date, notes: f.notes || null,
      verify: f.verify, renew: f.verify && f.renew, billing_cycle: f.billing_cycle } }),
    onSuccess: () => { inv(); setF(null); toast.success("Payment recorded"); },
    onError: (e: any) => toast.error(e.fieldErrors?.[0]?.message ?? e.message),
  });
  const verify = useMutation({ mutationFn: (id: string) => api(`/admin/subscription-payments/${id}/verify`, { aud: "admin", method: "POST" }), onSuccess: () => { inv(); toast.success("Verified"); }, onError: (e: any) => toast.error(e.message) });
  return (
    <>
      <PageHeader title="Subscription payments" description="Manually received payments (UPI, bank transfer, cash). No payment gateway is used." actions={<Button onClick={() => setF(blank())}><Plus className="h-4 w-4" />Record payment</Button>} />
      <Card>
        {q.isLoading ? <Skeleton className="m-5 h-40" /> : q.isError ? <ErrorState error={q.error} /> : !q.data?.items.length ? <Empty title="No payments recorded" /> : (
          <>
            <Table>
              <thead><tr><Th>Date</Th><Th>Restaurant</Th><Th>Plan</Th><Th>Method</Th><Th>Reference</Th><Th>Verified</Th><Th className="text-right">Amount</Th></tr></thead>
              <tbody>
                {q.data.items.map((p) => (
                  <tr key={p.id}>
                    <Td>{fmtDate(p.payment_date)}</Td><Td className="font-medium">{p.restaurant_name}</Td><Td>{p.plan_name ?? "—"}</Td>
                    <Td className="capitalize">{p.method.replace("_", " ")}</Td><Td>{p.reference_number ?? "—"}</Td>
                    <Td>{p.is_verified ? <Badge color="green">by {p.verified_by_name}</Badge> : <Button size="sm" variant="secondary" onClick={() => verify.mutate(p.id)}>Verify</Button>}</Td>
                    <Td className="text-right">{money(p.amount)}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <Pager page={page} pageSize={25} total={q.data.total} onChange={setPage} />
          </>
        )}
      </Card>
      <Modal open={!!f} onClose={() => setF(null)} title="Record received payment">
        {f && (
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); rec.mutate(); }}>
            <Field label="Restaurant">
              <Select required value={f.restaurant_id} onChange={(e) => setF({ ...f, restaurant_id: e.target.value })}>
                <option value="">Select…</option>
                {rests.data?.items.map((r: any) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </Select>
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Plan"><Select value={f.plan_id} onChange={(e) => setF({ ...f, plan_id: e.target.value })}><option value="">Current plan</option>{plans.data?.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
              <Field label="Billing cycle"><Select value={f.billing_cycle} onChange={(e) => setF({ ...f, billing_cycle: e.target.value })}><option value="monthly">Monthly</option><option value="yearly">Yearly</option></Select></Field>
              <Field label="Amount (₹)"><Input required type="number" min={1} step="0.01" value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} /></Field>
              <Field label="Method"><Select value={f.method} onChange={(e) => setF({ ...f, method: e.target.value })}><option value="upi">UPI</option><option value="bank_transfer">Bank transfer</option><option value="cash">Cash</option></Select></Field>
              <Field label="Reference / transaction no."><Input value={f.reference_number} onChange={(e) => setF({ ...f, reference_number: e.target.value })} /></Field>
              <Field label="Payment date"><Input required type="date" value={f.payment_date} onChange={(e) => setF({ ...f, payment_date: e.target.value })} /></Field>
            </div>
            <Field label="Notes"><Textarea value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.verify} onChange={(e) => setF({ ...f, verify: e.target.checked })} />I have verified this payment in my bank/UPI app</label>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" disabled={!f.verify} checked={f.verify && f.renew} onChange={(e) => setF({ ...f, renew: e.target.checked })} />Activate / renew the subscription now</label>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setF(null)}>Cancel</Button>
              <Button type="submit" loading={rec.isPending}>Save</Button>
            </div>
          </form>
        )}
      </Modal>
    </>
  );
}
