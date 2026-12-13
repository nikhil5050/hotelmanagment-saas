"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { Badge, Button, Card, CardBody, CardHeader, CardTitle, Confirm, Empty, ErrorState, Input, PageHeader, Select, Skeleton, StatusBadge, Table, Td, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate, money } from "@/lib/utils";
import type { Plan } from "@/types";

export default function RestaurantDetail() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin", "restaurant", id], queryFn: () => api<any>(`/admin/restaurants/${id}`, { aud: "admin" }) });
  const plans = useQuery({ queryKey: ["admin", "plans"], queryFn: () => api<Plan[]>("/admin/plans", { aud: "admin" }) });
  const [plan, setPlan] = useState("");
  const [cycle, setCycle] = useState("monthly");
  const [days, setDays] = useState("30");
  const [confirmSuspend, setCS] = useState(false);
  const [note, setNote] = useState("");
  const inv = () => qc.invalidateQueries({ queryKey: ["admin"] });
  const err = (e: any) => toast.error(e.message);
  const sid = q.data?.subscription?.id;

  const assign = useMutation({ mutationFn: () => api("/admin/subscriptions", { aud: "admin", body: { restaurant_id: id, plan_id: plan, billing_cycle: cycle } }), onSuccess: () => { inv(); toast.success("Plan assigned and activated"); }, onError: err });
  const renew = useMutation({ mutationFn: () => api(`/admin/subscriptions/${sid}/renew`, { aud: "admin", body: { billing_cycle: cycle } }), onSuccess: () => { inv(); toast.success("Subscription renewed"); }, onError: err });
  const act = useMutation({ mutationFn: (v: any) => api(`/admin/subscriptions/${sid}/action`, { aud: "admin", body: { ...v, notes: note || undefined } }), onSuccess: () => { inv(); toast.success("Updated"); }, onError: err });
  const status = useMutation({ mutationFn: (is_active: boolean) => api(`/admin/restaurants/${id}/status`, { aud: "admin", method: "PATCH", body: { is_active } }), onSuccess: () => { inv(); setCS(false); toast.success("Account updated"); }, onError: err });
  const verify = useMutation({ mutationFn: (pid: string) => api(`/admin/subscription-payments/${pid}/verify`, { aud: "admin", method: "POST" }), onSuccess: () => { inv(); toast.success("Payment verified"); }, onError: err });

  if (q.isLoading) return <Skeleton className="h-96" />;
  if (q.isError) return <ErrorState error={q.error} />;
  const r = q.data;
  const s = r.subscription;
  return (
    <>
      <Link href="/admin/restaurants" className="mb-3 inline-block text-sm text-slate-600">← Restaurants</Link>
      <PageHeader
        title={r.name}
        description={`${r.owner_name} · ${r.owner_email} · ${r.owner_phone ?? ""}`}
        actions={<>
          <StatusBadge status={r.is_active ? "active" : "suspended"} />
          <Button variant={r.is_active ? "danger" : "primary"} onClick={() => (r.is_active ? setCS(true) : status.mutate(true))}>{r.is_active ? "Suspend account" : "Restore account"}</Button>
        </>}
      />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Subscription</CardTitle><StatusBadge status={s.status} /></CardHeader>
          <CardBody className="space-y-3 text-sm">
            <p>Plan: <b>{s.plan_name ?? "—"}</b> ({s.billing_cycle}) · Expires <b>{fmtDate(s.expiry_date)}</b> {s.days_remaining != null && `(${s.days_remaining} days)`}</p>
            <div className="flex flex-wrap items-end gap-2">
              <Select aria-label="Plan" className="w-44" value={plan} onChange={(e) => setPlan(e.target.value)}>
                <option value="">Select plan…</option>
                {plans.data?.filter((p) => p.is_active).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </Select>
              <Select aria-label="Cycle" className="w-32" value={cycle} onChange={(e) => setCycle(e.target.value)}>
                <option value="monthly">Monthly</option><option value="yearly">Yearly</option>
              </Select>
              <Button disabled={!plan} loading={assign.isPending} onClick={() => assign.mutate()}>Assign &amp; activate</Button>
              <Button variant="secondary" disabled={!sid || !s.plan_id} loading={renew.isPending} onClick={() => renew.mutate()}>Renew</Button>
            </div>
            <div className="flex flex-wrap items-center gap-2 border-t pt-3">
              <Input aria-label="Extend days" type="number" min={1} className="w-24" value={days} onChange={(e) => setDays(e.target.value)} />
              <Button variant="secondary" disabled={!sid} onClick={() => act.mutate({ action: "extend", extend_days: Number(days) })}>Extend days</Button>
              <Button variant="secondary" disabled={!sid} onClick={() => act.mutate({ action: "suspend" })}>Suspend</Button>
              <Button variant="secondary" disabled={!sid} onClick={() => act.mutate({ action: "reactivate" })}>Reactivate</Button>
              <Button variant="ghost" className="text-red-600" disabled={!sid} onClick={() => act.mutate({ action: "cancel" })}>Cancel</Button>
            </div>
            <Input aria-label="Internal note" placeholder="Internal note (saved with the next action)" value={note} onChange={(e) => setNote(e.target.value)} />
            {r.internal_notes && <pre className="whitespace-pre-wrap rounded bg-slate-50 p-2 text-xs">{r.internal_notes}</pre>}
          </CardBody>
        </Card>
        <Card>
          <CardHeader><CardTitle>Business details</CardTitle></CardHeader>
          <CardBody className="space-y-1 text-sm">
            <p>Address: {r.address ?? "—"}</p><p>GSTIN: {r.gstin ?? "—"}</p><p>Contact: {r.contact_number ?? "—"}</p><p>Registered: {fmtDate(r.created_at)}</p>
          </CardBody>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Payment history</CardTitle><Link className="text-xs text-brand-700" href="/admin/payments">Record payment</Link></CardHeader>
          {r.payments.length ? (
            <Table>
              <thead><tr><Th>Date</Th><Th>Method</Th><Th>Reference</Th><Th>Verified</Th><Th className="text-right">Amount</Th></tr></thead>
              <tbody>
                {r.payments.map((p: any) => (
                  <tr key={p.id}>
                    <Td>{fmtDate(p.payment_date)}</Td>
                    <Td className="capitalize">{p.method.replace("_", " ")}</Td>
                    <Td>{p.reference_number ?? "—"}</Td>
                    <Td>{p.is_verified ? <Badge color="green">by {p.verified_by_name}</Badge> : <Button size="sm" variant="secondary" onClick={() => verify.mutate(p.id)}>Verify</Button>}</Td>
                    <Td className="text-right">{money(p.amount)}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          ) : <Empty title="No payments yet" />}
        </Card>
      </div>
      <Confirm open={confirmSuspend} danger title="Suspend this restaurant?" message="Owners can still sign in and view history, but cannot create orders or bills until restored." confirmLabel="Suspend" loading={status.isPending} onClose={() => setCS(false)} onConfirm={() => status.mutate(false)} />
    </>
  );
}
