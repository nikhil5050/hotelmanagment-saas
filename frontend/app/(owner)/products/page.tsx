"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Search, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import ImageUpload from "@/components/image-upload";
import { Badge, Button, Card, Confirm, Empty, ErrorState, Field, Input, Modal, PageHeader, Pager, Select, Skeleton, Table, Td, Textarea, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { money } from "@/lib/utils";
import type { Category, Page, Product } from "@/types";

export default function Products() {
  const qc = useQueryClient();
  const [search, setSearch] = useState(""); const [cat, setCat] = useState(""); const [page, setPage] = useState(1);
  const cats = useQuery({ queryKey: ["categories"], queryFn: () => api<Category[]>("/categories") });
  const q = useQuery({ queryKey: ["products", search, cat, page], queryFn: () => api<Page<Product>>("/products", { params: { q: search, category_id: cat, page, page_size: 20 } }), placeholderData: (p) => p });
  const [edit, setEdit] = useState<any>(null); const [del, setDel] = useState<Product | null>(null);
  const inv = () => qc.invalidateQueries({ queryKey: ["products"] });
  const save = useMutation({
    mutationFn: (p: any) => { const body = { category_id: p.category_id, name: p.name, description: p.description || null, image_url: p.image_url || null, price: String(p.price), gst_rate: p.gst_rate === "" || p.gst_rate == null ? null : String(p.gst_rate), is_available: p.is_available ?? true };
      return p.id ? api(`/products/${p.id}`, { method: "PUT", body }) : api("/products", { body }); },
    onSuccess: () => { inv(); setEdit(null); toast.success("Product saved"); }, onError: (e: any) => toast.error(e.fieldErrors?.[0]?.message ?? e.message),
  });
  const toggle = useMutation({ mutationFn: (p: Product) => api(`/products/${p.id}/availability`, { method: "PATCH", body: { is_available: !p.is_available } }), onSuccess: inv, onError: (e: any) => toast.error(e.message) });
  const remove = useMutation({ mutationFn: (id: string) => api(`/products/${id}`, { method: "DELETE" }), onSuccess: () => { inv(); setDel(null); toast.success("Product removed"); } });
  const catName = (id: string) => cats.data?.find((c) => c.id === id)?.name ?? "—";
  return (
    <>
      <PageHeader title="Products" description="Your menu items. Price changes never alter past orders or bills." actions={
        <Button disabled={!cats.data?.length} onClick={() => setEdit({ name: "", price: "", category_id: cats.data?.[0]?.id, is_available: true })}><Plus className="h-4 w-4" />Add product</Button>} />
      {cats.data?.length === 0 && <p className="mb-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">Create a category first, then add products.</p>}
      <Card>
        <div className="flex flex-wrap gap-2 border-b border-slate-100 p-3">
          <div className="relative min-w-52 flex-1"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><Input aria-label="Search products" className="pl-9" placeholder="Search products" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} /></div>
          <Select aria-label="Filter by category" className="w-full sm:w-48" value={cat} onChange={(e) => { setCat(e.target.value); setPage(1); }}><option value="">All categories</option>{cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
        </div>
        {q.isLoading ? <div className="space-y-2 p-5"><Skeleton className="h-10" /><Skeleton className="h-10" /></div> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> :
          !q.data?.items.length ? <Empty title="No products found" hint={search || cat ? "Try a different search or filter." : "Add your first product."} /> : <>
          <div className="hidden md:block"><Table><thead><tr><Th>Product</Th><Th>Category</Th><Th>Price</Th><Th>GST</Th><Th>Available</Th><Th /></tr></thead><tbody>
            {q.data.items.map((p) => <tr key={p.id}>
              <Td><div className="flex items-center gap-3">{p.image_url ? <img src={p.image_url} alt="" loading="lazy" className="h-12 w-12 rounded-lg object-cover" /> : <div className="h-12 w-12 rounded-lg bg-slate-100" />}<span className="font-medium">{p.name}</span></div></Td>
              <Td>{catName(p.category_id)}</Td><Td>{money(p.price)}</Td><Td>{p.gst_rate ? `${Number(p.gst_rate)}%` : <span className="text-slate-400">default</span>}</Td>
              <Td><button onClick={() => toggle.mutate(p)} aria-label={`Toggle availability of ${p.name}`}><Badge color={p.is_available ? "green" : "red"}>{p.is_available ? "available" : "unavailable"}</Badge></button></Td>
              <Td className="text-right"><Button variant="ghost" size="icon" aria-label={`Edit ${p.name}`} onClick={() => setEdit(p)}><Pencil className="h-4 w-4" /></Button><Button variant="ghost" size="icon" aria-label={`Delete ${p.name}`} onClick={() => setDel(p)}><Trash2 className="h-4 w-4 text-red-600" /></Button></Td></tr>)}
          </tbody></Table></div>
          <ul className="divide-y divide-slate-100 md:hidden">
            {q.data.items.map((p) => <li key={p.id} className="flex gap-3 p-3">
              {p.image_url ? <img src={p.image_url} alt="" loading="lazy" className="h-20 w-20 shrink-0 rounded-xl object-cover" /> : <div className="h-20 w-20 shrink-0 rounded-xl bg-gradient-to-br from-brand-50 to-slate-100" />}
              <div className="min-w-0 flex-1">
                <div className="truncate font-semibold">{p.name}</div>
                <div className="text-xs text-slate-500">{catName(p.category_id)}{p.gst_rate ? ` · GST ${Number(p.gst_rate)}%` : ""}</div>
                <div className="mt-1 font-bold text-brand-700">{money(p.price)}</div>
                <div className="mt-2 flex items-center justify-between gap-2">
                  <button onClick={() => toggle.mutate(p)} aria-label={`Toggle availability of ${p.name}`}><Badge color={p.is_available ? "green" : "red"}>{p.is_available ? "available" : "unavailable"}</Badge></button>
                  <div className="flex"><Button variant="secondary" size="icon" aria-label={`Edit ${p.name}`} onClick={() => setEdit(p)}><Pencil className="h-4 w-4" /></Button><Button variant="secondary" size="icon" className="ml-2" aria-label={`Delete ${p.name}`} onClick={() => setDel(p)}><Trash2 className="h-4 w-4 text-red-600" /></Button></div>
                </div>
              </div>
            </li>)}
          </ul><Pager page={page} pageSize={20} total={q.data.total} onChange={setPage} /></>}
      </Card>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? "Edit product" : "Add product"}>
        {edit && <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(edit); }}>
          <ImageUpload value={edit.image_url} onChange={(u) => setEdit({ ...edit, image_url: u })} />
          <Field label="Name"><Input required value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Field>
          <Field label="Category"><Select required value={edit.category_id} onChange={(e) => setEdit({ ...edit, category_id: e.target.value })}>{cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Price (₹)"><Input required type="number" min={0} step="0.01" value={edit.price} onChange={(e) => setEdit({ ...edit, price: e.target.value })} /></Field>
            <Field label="GST %" hint="Blank = restaurant default"><Input type="number" min={0} max={28} step="0.01" value={edit.gst_rate ?? ""} onChange={(e) => setEdit({ ...edit, gst_rate: e.target.value })} /></Field>
          </div>
          <Field label="Description"><Textarea value={edit.description ?? ""} onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></Field>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={edit.is_available} onChange={(e) => setEdit({ ...edit, is_available: e.target.checked })} />Available for ordering</label>
          <div className="flex justify-end gap-2"><Button type="button" variant="secondary" onClick={() => setEdit(null)}>Cancel</Button><Button type="submit" loading={save.isPending}>Save</Button></div>
        </form>}
      </Modal>
      <Confirm open={!!del} danger title="Remove product?" message={`"${del?.name}" will be removed from your menu. Past orders and bills keep their details.`} confirmLabel="Remove" loading={remove.isPending} onClose={() => setDel(null)} onConfirm={() => del && remove.mutate(del.id)} />
    </>
  );
}
