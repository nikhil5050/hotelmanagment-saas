"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Badge, Button, Card, Confirm, Empty, ErrorState, Field, Input, Modal, PageHeader, Skeleton, Table, Td, Textarea, Th } from "@/components/ui";
import { api } from "@/lib/api";
import type { Category } from "@/types";

export default function Categories() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["categories", "all"], queryFn: () => api<Category[]>("/categories", { params: { include_inactive: true } }) });
  const [edit, setEdit] = useState<Partial<Category> | null>(null);
  const [del, setDel] = useState<Category | null>(null);
  const save = useMutation({
    mutationFn: (c: Partial<Category>) => c.id ? api(`/categories/${c.id}`, { method: "PUT", body: c }) : api("/categories", { body: c }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["categories"] }); setEdit(null); toast.success("Category saved"); },
    onError: (e: any) => toast.error(e.fieldErrors?.[0]?.message ?? e.message),
  });
  const remove = useMutation({
    mutationFn: (id: string) => api(`/categories/${id}`, { method: "DELETE" }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["categories"] }); setDel(null); toast.success("Category removed"); },
    onError: (e: any) => { toast.error(e.message); setDel(null); },
  });
  return (
    <>
      <PageHeader title="Categories" description="Group your menu items" actions={<Button onClick={() => setEdit({ name: "", display_order: 0, is_active: true })}><Plus className="h-4 w-4" />Add category</Button>} />
      <Card>
        {q.isLoading ? <div className="space-y-2 p-5"><Skeleton className="h-10" /><Skeleton className="h-10" /></div> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> :
          !q.data?.length ? <Empty title="No categories yet" hint="Create categories like Starters, Mains, Drinks first, then add products." /> :
          <Table><thead><tr><Th>Name</Th><Th>Order</Th><Th>Status</Th><Th /></tr></thead><tbody>
            {q.data.map((c) => <tr key={c.id}><Td><div className="font-medium">{c.name}</div>{c.description && <div className="text-xs text-slate-500">{c.description}</div>}</Td><Td>{c.display_order}</Td><Td><Badge color={c.is_active ? "green" : "gray"}>{c.is_active ? "active" : "inactive"}</Badge></Td>
              <Td className="text-right"><Button variant="ghost" size="icon" aria-label={`Edit ${c.name}`} onClick={() => setEdit(c)}><Pencil className="h-4 w-4" /></Button><Button variant="ghost" size="icon" aria-label={`Delete ${c.name}`} onClick={() => setDel(c)}><Trash2 className="h-4 w-4 text-red-600" /></Button></Td></tr>)}
          </tbody></Table>}
      </Card>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? "Edit category" : "Add category"}>
        {edit && <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(edit); }}>
          <Field label="Name"><Input required value={edit.name ?? ""} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Field>
          <Field label="Description"><Textarea value={edit.description ?? ""} onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></Field>
          <Field label="Display order"><Input type="number" min={0} value={edit.display_order ?? 0} onChange={(e) => setEdit({ ...edit, display_order: Number(e.target.value) })} /></Field>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={edit.is_active ?? true} onChange={(e) => setEdit({ ...edit, is_active: e.target.checked })} />Active</label>
          <div className="flex justify-end gap-2"><Button type="button" variant="secondary" onClick={() => setEdit(null)}>Cancel</Button><Button type="submit" loading={save.isPending}>Save</Button></div>
        </form>}
      </Modal>
      <Confirm open={!!del} danger title="Remove category?" message={`"${del?.name}" will be hidden from the menu. Categories that still contain products can't be removed.`} confirmLabel="Remove" loading={remove.isPending} onClose={() => setDel(null)} onConfirm={() => del && remove.mutate(del.id)} />
    </>
  );
}
