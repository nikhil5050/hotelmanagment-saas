"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { Button, Card, Empty, ErrorState, Field, Input, Modal, PageHeader, Pager, Select, Skeleton, StatusBadge, Table, Td, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/utils";

export default function Restaurants() {
  const qc = useQueryClient();
  const [s, setS] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [add, setAdd] = useState<any>(null);
  const q = useQuery({
    queryKey: ["admin", "restaurants", s, status, page],
    queryFn: () => api<any>("/admin/restaurants", { aud: "admin", params: { q: s, status, page, page_size: 20 } }),
    placeholderData: (p) => p,
  });
  const create = useMutation({
    mutationFn: () => api("/admin/restaurants", { aud: "admin", body: add }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["admin"] }); setAdd(null); toast.success("Restaurant created"); },
    onError: (e: any) => toast.error(e.fieldErrors?.[0]?.message ?? e.message),
  });
  return (
    <>
      <PageHeader title="Restaurants" actions={<Button onClick={() => setAdd({ owner_name: "", restaurant_name: "", email: "", phone: "", password: "" })}><Plus className="h-4 w-4" />Add restaurant</Button>} />
      <Card>
        <div className="flex flex-wrap gap-2 border-b border-slate-100 p-3">
          <div className="relative min-w-52 flex-1">
            <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
            <Input aria-label="Search" className="pl-9" placeholder="Restaurant, owner, email or phone" value={s} onChange={(e) => { setS(e.target.value); setPage(1); }} />
          </div>
          <Select aria-label="Status" className="w-44" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">All</option>
            {["trial", "active", "expired", "suspended", "cancelled", "inactive"].map((x) => <option key={x} value={x}>{x}</option>)}
          </Select>
        </div>
        {q.isLoading ? <Skeleton className="m-5 h-40" /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data?.items.length ? <Empty title="No restaurants found" /> : (
          <>
            <Table>
              <thead><tr><Th>Restaurant</Th><Th>Owner</Th><Th>Subscription</Th><Th>Expiry</Th><Th>Account</Th><Th>Registered</Th></tr></thead>
              <tbody>
                {q.data.items.map((r: any) => (
                  <tr key={r.id} className="hover:bg-slate-50">
                    <Td><Link className="font-medium text-brand-700" href={`/admin/restaurants/${r.id}`}>{r.name}</Link></Td>
                    <Td><div>{r.owner_name}</div><div className="text-xs text-slate-500">{r.owner_email} · {r.owner_phone}</div></Td>
                    <Td><StatusBadge status={r.subscription_status} /> <span className="text-xs text-slate-500">{r.plan_name}</span></Td>
                    <Td>{fmtDate(r.expiry_date)}{r.days_remaining != null && <span className="text-xs text-slate-500"> ({r.days_remaining}d)</span>}</Td>
                    <Td><StatusBadge status={r.is_active ? "active" : "suspended"} /></Td>
                    <Td>{fmtDate(r.created_at)}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <Pager page={page} pageSize={20} total={q.data.total} onChange={setPage} />
          </>
        )}
      </Card>
      <Modal open={!!add} onClose={() => setAdd(null)} title="Add restaurant">
        {add && (
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
            {(["owner_name", "restaurant_name", "email", "phone", "password"] as const).map((k) => (
              <Field key={k} label={k.replace("_", " ")}>
                <Input required type={k === "password" ? "password" : k === "email" ? "email" : "text"} value={add[k]} onChange={(e) => setAdd({ ...add, [k]: e.target.value })} />
              </Field>
            ))}
            <div className="flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setAdd(null)}>Cancel</Button>
              <Button type="submit" loading={create.isPending}>Create</Button>
            </div>
          </form>
        )}
      </Modal>
    </>
  );
}
