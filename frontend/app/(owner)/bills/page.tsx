"use client";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Card, Empty, ErrorState, Input, PageHeader, Pager, Select, Skeleton, StatusBadge, Table, Td, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDateTime, money } from "@/lib/utils";
import type { BillSummary, Page } from "@/types";

export default function Bills() {
  const [f, setF] = useState({ q: "", from: "", to: "", payment_method: "", status: "", sort: "newest" });
  const [page, setPage] = useState(1);
  const set = (k: string, v: string) => { setF({ ...f, [k]: v }); setPage(1); };
  const q = useQuery({ queryKey: ["bills", f, page], queryFn: () => api<Page<BillSummary>>("/bills", { params: { ...f, page, page_size: 20 } }), placeholderData: (p) => p });
  return (
    <>
      <PageHeader title="Bills" description="Finalized bills — view details or reprint" />
      <Card>
        <div className="flex flex-wrap gap-2 border-b border-slate-100 p-3">
          <div className="relative min-w-48 flex-1"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><Input aria-label="Search bills" className="pl-9" placeholder="Bill no., order no. or table" value={f.q} onChange={(e) => set("q", e.target.value)} /></div>
          <Input aria-label="From" type="date" className="w-40" value={f.from} onChange={(e) => set("from", e.target.value)} />
          <Input aria-label="To" type="date" className="w-40" value={f.to} onChange={(e) => set("to", e.target.value)} />
          <Select aria-label="Payment" className="w-32" value={f.payment_method} onChange={(e) => set("payment_method", e.target.value)}><option value="">All pay</option><option value="cash">Cash</option><option value="upi">UPI</option><option value="card">Card</option><option value="split">Split</option></Select>
          <Select aria-label="Status" className="w-32" value={f.status} onChange={(e) => set("status", e.target.value)}><option value="">All</option><option value="final">Final</option><option value="voided">Voided</option></Select>
          <Select aria-label="Sort" className="w-36" value={f.sort} onChange={(e) => set("sort", e.target.value)}><option value="newest">Newest</option><option value="oldest">Oldest</option><option value="highest">Highest total</option><option value="lowest">Lowest total</option></Select>
        </div>
        {q.isLoading ? <Skeleton className="m-5 h-40" /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data?.items.length ? <Empty title="No bills found" hint="Try changing the filters." /> : <>
          <Table><thead><tr><Th>Bill</Th><Th>Order</Th><Th>Table</Th><Th>Payment</Th><Th>Status</Th><Th>Date</Th><Th className="text-right">Total</Th></tr></thead><tbody>
            {q.data.items.map((b) => <tr key={b.id} className="hover:bg-slate-50"><Td><Link className="font-medium text-brand-700" href={`/bills/${b.id}`}>#{b.bill_number}</Link></Td><Td>#{b.order_number}</Td><Td>{b.table_number}</Td><Td className="uppercase">{b.payment_method}</Td><Td><StatusBadge status={b.status} /></Td><Td>{fmtDateTime(b.created_at)}</Td><Td className={`text-right ${b.status === "voided" ? "line-through text-slate-400" : ""}`}>{money(b.grand_total)}</Td></tr>)}
          </tbody></Table><Pager page={page} pageSize={20} total={q.data.total} onChange={setPage} /></>}
      </Card>
    </>
  );
}
