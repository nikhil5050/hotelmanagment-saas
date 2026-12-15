"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import ImageUpload from "@/components/image-upload";
import { Button, Card, CardBody, CardHeader, CardTitle, ErrorState, Field, Input, PageHeader, Skeleton, Select, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { Restaurant, Settings } from "@/types";

export default function SettingsPage() {
  const qc = useQueryClient();
  const r = useQuery({ queryKey: ["restaurant"], queryFn: () => api<Restaurant>("/restaurant") });
  const s = useQuery({ queryKey: ["settings"], queryFn: () => api<Settings>("/restaurant/settings") });
  const [rf, setRf] = useState<any>(null); const [sf, setSf] = useState<any>(null);
  useEffect(() => { if (r.data) setRf(r.data); }, [r.data]);
  useEffect(() => { if (s.data) setSf(s.data); }, [s.data]);
  const err = (e: any) => toast.error(e.fieldErrors?.[0]?.message ?? e.message);
  const saveR = useMutation({ mutationFn: () => api("/restaurant", { method: "PUT", body: { name: rf.name, logo_url: rf.logo_url || null, contact_number: rf.contact_number || null, email: rf.email || null, address: rf.address || null, gstin: rf.gstin || null } }), onSuccess: () => { qc.invalidateQueries(); toast.success("Profile saved"); }, onError: err });
  const saveS = useMutation({ mutationFn: () => api("/restaurant/settings", { method: "PUT", body: { ...sf, default_gst_rate: String(sf.default_gst_rate), max_discount_percent: String(sf.max_discount_percent), parcel_packing_charge: String(sf.parcel_packing_charge || 0) } }), onSuccess: () => { qc.invalidateQueries(); toast.success("Settings saved"); }, onError: err });
  const kitchen = useMutation({ mutationFn: (on: boolean) => api("/restaurant/settings", { method: "PUT", body: { kitchen_enabled: on } }), onSuccess: (_d, on) => { qc.invalidateQueries(); toast.success(on ? "Kitchen display turned ON" : "Kitchen display turned OFF"); }, onError: err });
  if (r.isError || s.isError) return <ErrorState error={r.error ?? s.error} />;
  if (!rf || !sf) return <Skeleton className="h-96" />;
  const R = (k: string) => ({ value: rf[k] ?? "", onChange: (e: any) => setRf({ ...rf, [k]: e.target.value }) });
  return (
    <>
      <PageHeader title="Settings" />
      <Card className="mb-4"><CardBody>
        <div className="flex items-center justify-between gap-4">
          <div><div className="font-semibold text-slate-900">Kitchen display screen</div>
            <p className="text-sm text-slate-500">{sf.kitchen_enabled !== false ? "ON — orders go to the Kitchen screen." : "OFF — orders skip the kitchen. The Kitchen page and kitchen status are hidden."}</p></div>
          <button type="button" role="switch" aria-checked={sf.kitchen_enabled !== false} aria-label="Kitchen display screen" disabled={kitchen.isPending}
            onClick={() => kitchen.mutate(sf.kitchen_enabled === false)}
            className={`relative h-7 w-12 shrink-0 rounded-full transition ${sf.kitchen_enabled !== false ? "bg-emerald-500" : "bg-slate-300"} disabled:opacity-60`}>
            <span className={`absolute top-0.5 h-6 w-6 rounded-full bg-white shadow transition-all ${sf.kitchen_enabled !== false ? "left-[22px]" : "left-0.5"}`} /></button>
        </div></CardBody></Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card><CardHeader><CardTitle>Restaurant profile</CardTitle></CardHeader><CardBody>
          <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); saveR.mutate(); }}>
            <ImageUpload value={rf.logo_url} onChange={(u) => setRf({ ...rf, logo_url: u })} />
            <Field label="Restaurant name"><Input required {...R("name")} /></Field>
            <div className="grid grid-cols-2 gap-3"><Field label="Contact number"><Input {...R("contact_number")} /></Field><Field label="Email"><Input type="email" {...R("email")} /></Field></div>
            <Field label="Address"><Textarea {...R("address")} /></Field>
            <Field label="GSTIN" hint="15-character GST number, printed on bills"><Input maxLength={15} {...R("gstin")} /></Field>
            <Button type="submit" loading={saveR.isPending}>Save profile</Button></form></CardBody></Card>
        <Card><CardHeader><CardTitle>Billing & receipts</CardTitle></CardHeader><CardBody>
          <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); saveS.mutate(); }}>
            <label className="flex items-center gap-2 text-sm font-medium"><input type="checkbox" checked={sf.gst_enabled} onChange={(e) => setSf({ ...sf, gst_enabled: e.target.checked })} />Charge GST on bills</label>
            {sf.gst_enabled && <div className="space-y-4 rounded-lg bg-slate-50 p-3">
              <Field label="Default GST rate (%)" hint="Used when a product has no GST rate of its own"><Input type="number" min={0} max={28} step="0.01" value={sf.default_gst_rate} onChange={(e) => setSf({ ...sf, default_gst_rate: e.target.value })} /></Field>
              <Field label="Menu prices are"><Select value={sf.tax_inclusive ? "in" : "ex"} onChange={(e) => setSf({ ...sf, tax_inclusive: e.target.value === "in" })}><option value="ex">Tax-exclusive (GST added on top)</option><option value="in">Tax-inclusive (GST inside price)</option></Select></Field>
              <Field label="Tax type" hint="Confirm the right treatment for your business with your accountant"><Select value={sf.igst_enabled ? "igst" : "split"} onChange={(e) => setSf({ ...sf, igst_enabled: e.target.value === "igst" })}><option value="split">CGST + SGST (same state)</option><option value="igst">IGST (inter-state)</option></Select></Field></div>}
            <Field label="Max discount allowed (%)"><Input type="number" min={0} max={100} value={sf.max_discount_percent} onChange={(e) => setSf({ ...sf, max_discount_percent: e.target.value })} /></Field>
            <Field label="Parcel packing charge" hint="Added automatically to every parcel order (0 = no charge). GST applies if enabled."><Input type="number" min={0} step="0.01" value={sf.parcel_packing_charge ?? 0} onChange={(e) => setSf({ ...sf, parcel_packing_charge: e.target.value })} /></Field>
            <Field label="Receipt footer message"><Input maxLength={300} value={sf.receipt_footer ?? ""} onChange={(e) => setSf({ ...sf, receipt_footer: e.target.value })} /></Field>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={sf.show_logo_on_receipt} onChange={(e) => setSf({ ...sf, show_logo_on_receipt: e.target.checked })} />Show logo on receipt</label>
            <div className="grid grid-cols-2 gap-3"><Field label="Currency"><Input maxLength={3} value={sf.currency} onChange={(e) => setSf({ ...sf, currency: e.target.value.toUpperCase() })} /></Field><Field label="Timezone"><Input value={sf.timezone} onChange={(e) => setSf({ ...sf, timezone: e.target.value })} /></Field></div>
            <p className="text-xs text-slate-500">Changes apply to new bills only. Past bills keep the tax details they were issued with.</p>
            <Button type="submit" loading={saveS.isPending}>Save settings</Button></form></CardBody></Card>
      </div>
    </>
  );
}
