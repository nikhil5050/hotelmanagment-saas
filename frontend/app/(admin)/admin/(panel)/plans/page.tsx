"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Badge, Button, Card, Empty, ErrorState, Field, Input, Modal, PageHeader, Skeleton, Table, Td, Textarea, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { money } from "@/lib/utils";
import type { Plan } from "@/types";

const blank = { name: "", description: "", monthly_price: "", yearly_price: "", monthly_duration_days: 30, yearly_duration_days: 365, features_text: "", is_active: true };

export default function Plans() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin", "plans"], queryFn: () => api<Plan[]>("/admin/plans", { aud: "admin" }) });
  const [e, setE] = useState<any>(null);
  const save = useMutation({
    mutationFn: () => {
      const body = {
        name: e.name, description: e.description || null,
        monthly_price: String(e.monthly_price || 0), yearly_price: String(e.yearly_price || 0),
        monthly_duration_days: Number(e.monthly_duration_days), yearly_duration_days: Number(e.yearly_duration_days),
        features: String(e.features_text ?? "").split("\n").map((s: string) => s.trim()).filter(Boolean),
        is_active: e.is_active,
      };
      return e.id ? api(`/admin/plans/${e.id}`, { aud: "admin", method: "PUT", body }) : api("/admin/plans", { aud: "admin", body });
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["admin"] }); setE(null); toast.success("Plan saved"); },
    onError: (x: any) => toast.error(x.fieldErrors?.[0]?.message ?? x.message),
  });
  return (
    <>
      <PageHeader title="Plans" actions={<Button onClick={() => setE(blank)}><Plus className="h-4 w-4" />New plan</Button>} />
      <Card>
        {q.isLoading ? <Skeleton className="m-5 h-32" /> : q.isError ? <ErrorState error={q.error} /> : !q.data?.length ? <Empty title="No plans yet" hint="Create a Monthly and a Yearly plan." /> : (
          <Table>
            <thead><tr><Th>Name</Th><Th>Monthly</Th><Th>Yearly</Th><Th>Features</Th><Th>Status</Th><Th /></tr></thead>
            <tbody>
              {q.data.map((p) => (
                <tr key={p.id}>
                  <Td className="font-medium">{p.name}</Td>
                  <Td>{money(p.monthly_price)} <span className="text-xs text-slate-500">/{p.monthly_duration_days}d</span></Td>
                  <Td>{money(p.yearly_price)} <span className="text-xs text-slate-500">/{p.yearly_duration_days}d</span></Td>
                  <Td className="max-w-xs truncate text-slate-600">{p.features.join(", ")}</Td>
                  <Td><Badge color={p.is_active ? "green" : "gray"}>{p.is_active ? "active" : "inactive"}</Badge></Td>
                  <Td><Button variant="ghost" size="icon" aria-label={`Edit ${p.name}`} onClick={() => setE({ ...p, features_text: p.features.join("\n") })}><Pencil className="h-4 w-4" /></Button></Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
      <Modal open={!!e} onClose={() => setE(null)} title={e?.id ? "Edit plan" : "New plan"}>
        {e && (
          <form className="space-y-3" onSubmit={(ev) => { ev.preventDefault(); save.mutate(); }}>
            <Field label="Name"><Input required value={e.name} onChange={(x) => setE({ ...e, name: x.target.value })} /></Field>
            <Field label="Description"><Input value={e.description ?? ""} onChange={(x) => setE({ ...e, description: x.target.value })} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Monthly price (₹)"><Input type="number" min={0} step="0.01" value={e.monthly_price} onChange={(x) => setE({ ...e, monthly_price: x.target.value })} /></Field>
              <Field label="Yearly price (₹)"><Input type="number" min={0} step="0.01" value={e.yearly_price} onChange={(x) => setE({ ...e, yearly_price: x.target.value })} /></Field>
              <Field label="Monthly duration (days)"><Input type="number" min={1} value={e.monthly_duration_days} onChange={(x) => setE({ ...e, monthly_duration_days: x.target.value })} /></Field>
              <Field label="Yearly duration (days)"><Input type="number" min={1} value={e.yearly_duration_days} onChange={(x) => setE({ ...e, yearly_duration_days: x.target.value })} /></Field>
            </div>
            <Field label="Features (one per line)"><Textarea value={e.features_text} onChange={(x) => setE({ ...e, features_text: x.target.value })} /></Field>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={e.is_active} onChange={(x) => setE({ ...e, is_active: x.target.checked })} />Active</label>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setE(null)}>Cancel</Button>
              <Button type="submit" loading={save.isPending}>Save</Button>
            </div>
          </form>
        )}
      </Modal>
    </>
  );
}
