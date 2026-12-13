"use client";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { Badge, Button, Card, CardBody, CardHeader, CardTitle, Empty, ErrorState, Field, Input, PageHeader, Skeleton, Stat, StatusBadge, Table, Td, Textarea, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate, money } from "@/lib/utils";

export default function Subscription() {
  const q = useQuery({ queryKey: ["subscription"], queryFn: () => api<any>("/subscription") });
  const [subj, setSubj] = useState(""); const [msg, setMsg] = useState("");
  const support = useMutation({ mutationFn: () => api("/support", { body: { subject: subj, message: msg } }), onSuccess: () => { setSubj(""); setMsg(""); toast.success("Sent. We'll get back to you."); }, onError: (e: any) => toast.error(e.fieldErrors?.[0]?.message ?? e.message) });
  if (q.isLoading) return <Skeleton className="h-64" />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const { subscription: s, payments, available_plans, renewal_instructions, payment_details } = q.data;
  return (
    <>
      <PageHeader title="Subscription" description="Plans are renewed manually after we verify your payment" />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Plan" value={s.plan_name ?? (s.status === "trial" ? "Free trial" : "—")} /><Stat label="Status" value={<StatusBadge status={s.status} />} />
        <Stat label="Start date" value={fmtDate(s.start_date)} /><Stat label="Expiry date" value={fmtDate(s.expiry_date)} sub={s.days_remaining != null ? `${s.days_remaining} day(s) remaining` : undefined} />
      </div>
      {!s.allows_write && <p role="alert" className="mt-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">New orders and billing are paused. Your bills, reports and exports remain available.</p>}
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card><CardHeader><CardTitle>How to renew</CardTitle></CardHeader><CardBody className="space-y-3 text-sm">
          <p>{renewal_instructions}</p>
          {payment_details.upi_id && <p><b>UPI ID:</b> {payment_details.upi_id}</p>}
          {payment_details.bank_details && <p className="whitespace-pre-line"><b>Bank:</b> {payment_details.bank_details}</p>}
          {payment_details.contact && <p><b>Contact:</b> {payment_details.contact}</p>}
          {available_plans.length > 0 && <div className="space-y-2 pt-2">{available_plans.map((p: any) => <div key={p.id} className="rounded-lg border border-slate-200 p-3"><b>{p.name}</b> — {Number(p.monthly_price) > 0 && `${money(p.monthly_price)}/month`} {Number(p.yearly_price) > 0 && `${money(p.yearly_price)}/year`}<ul className="mt-1 list-disc pl-5 text-slate-600">{p.features.map((f: string) => <li key={f}>{f}</li>)}</ul></div>)}</div>}
        </CardBody></Card>
        <Card><CardHeader><CardTitle>Contact support</CardTitle></CardHeader><CardBody>
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); support.mutate(); }}>
            <Field label="Subject"><Input required minLength={3} value={subj} onChange={(e) => setSubj(e.target.value)} /></Field>
            <Field label="Message"><Textarea required minLength={3} value={msg} onChange={(e) => setMsg(e.target.value)} placeholder="e.g. I paid ₹999 via UPI, ref 123456" /></Field>
            <Button type="submit" loading={support.isPending}>Send</Button></form></CardBody></Card>
        <Card className="lg:col-span-2"><CardHeader><CardTitle>Payment history</CardTitle></CardHeader>
          {payments.length ? <Table><thead><tr><Th>Date</Th><Th>Plan</Th><Th>Method</Th><Th>Reference</Th><Th>Verified</Th><Th className="text-right">Amount</Th></tr></thead><tbody>
            {payments.map((p: any) => <tr key={p.id}><Td>{fmtDate(p.payment_date)}</Td><Td>{p.plan_name ?? "—"}</Td><Td className="capitalize">{p.method.replace("_", " ")}</Td><Td>{p.reference_number ?? "—"}</Td><Td><Badge color={p.is_verified ? "green" : "amber"}>{p.is_verified ? "verified" : "pending"}</Badge></Td><Td className="text-right">{money(p.amount)}</Td></tr>)}
          </tbody></Table> : <Empty title="No payments recorded yet" />}</Card>
      </div>
    </>
  );
}
