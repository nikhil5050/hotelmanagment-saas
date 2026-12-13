"use client";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import BarChart from "@/components/bar-chart";
import { Button, Card, CardBody, CardHeader, CardTitle, Empty, ErrorState, Input, PageHeader, Select, Stat, Table, Td, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { money } from "@/lib/utils";

const today = () => new Date().toISOString().slice(0, 10);

export default function Reports() {
  const [kind, setKind] = useState("daily"); const [date, setDate] = useState(today()); const [month, setMonth] = useState(today().slice(0, 7));
  const [from, setFrom] = useState(today()); const [to, setTo] = useState(today());
  const params = kind === "daily" || kind === "weekly" ? { date } : kind === "monthly" ? { month } : { from, to };
  const q = useQuery({ queryKey: ["report", kind, params], queryFn: () => api<any>(`/reports/${kind}`, { params }), enabled: kind !== "custom" || (!!from && !!to) });
  const r = q.data;
  async function exportCsv() {
    try {
      const blob = await api<Blob>("/reports/export.csv", { params: { from: r.from, to: r.to }, blob: true });
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `bills_${r.from}_${r.to}.csv`; a.click(); URL.revokeObjectURL(a.href);
    } catch (e: any) { toast.error(e.message); }
  }
  return (
    <>
      <PageHeader title="Reports" description="Based on finalized bills in your restaurant's timezone. Voided bills are excluded." actions={<Button variant="secondary" disabled={!r} onClick={exportCsv}><Download className="h-4 w-4" />Export CSV</Button>} />
      <div className="mb-4 flex flex-wrap gap-2">
        <Select aria-label="Report type" className="w-40" value={kind} onChange={(e) => setKind(e.target.value)}><option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option><option value="custom">Custom range</option></Select>
        {(kind === "daily" || kind === "weekly") && <Input aria-label="Date" type="date" className="w-44" value={date} onChange={(e) => setDate(e.target.value)} />}
        {kind === "monthly" && <Input aria-label="Month" type="month" className="w-44" value={month} onChange={(e) => setMonth(e.target.value)} />}
        {kind === "custom" && <><Input aria-label="From" type="date" className="w-44" value={from} onChange={(e) => setFrom(e.target.value)} /><Input aria-label="To" type="date" className="w-44" value={to} onChange={(e) => setTo(e.target.value)} /></>}
      </div>
      {q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : <>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat loading={q.isLoading} label="Total sales" value={money(r?.total_sales)} sub={r && `${r.from} → ${r.to}`} /><Stat loading={q.isLoading} label="Bills" value={r?.bill_count} />
          <Stat loading={q.isLoading} label="Avg bill" value={money(r?.average_bill_value)} /><Stat loading={q.isLoading} label="GST collected" value={money(r?.gst_collected)} />
          <Stat loading={q.isLoading} label="Discounts" value={money(r?.total_discounts)} /><Stat loading={q.isLoading} label="Cash" value={money(r?.cash_sales)} />
          <Stat loading={q.isLoading} label="UPI" value={money(r?.upi_sales)} /><Stat loading={q.isLoading} label="Card" value={money(r?.card_sales)} />
        </div>
        {r?.voided_count > 0 && <p className="mt-3 text-sm text-slate-500">{r.voided_count} voided bill(s) worth {money(r.voided_total)} excluded.</p>}
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <Card><CardHeader><CardTitle>Sales by day</CardTitle></CardHeader><CardBody>{r && r.sales_by_day.some((d: any) => Number(d.total) > 0) ? <BarChart data={r.sales_by_day.map((d: any) => ({ label: d.date, value: Number(d.total) }))} /> : <Empty title="No sales in this period" />}</CardBody></Card>
          <Card><CardHeader><CardTitle>Top-selling products</CardTitle></CardHeader>
            {r?.top_products.length ? <Table><thead><tr><Th>Product</Th><Th className="text-right">Qty</Th><Th className="text-right">Revenue</Th></tr></thead><tbody>{r.top_products.map((p: any) => <tr key={p.name}><Td>{p.name}</Td><Td className="text-right">{p.quantity}</Td><Td className="text-right">{money(p.revenue)}</Td></tr>)}</tbody></Table> : <Empty title="No sales yet" />}</Card>
          <Card className="lg:col-span-2"><CardHeader><CardTitle>Daily breakdown</CardTitle></CardHeader>
            {r && <Table><thead><tr><Th>Date</Th><Th className="text-right">Bills</Th><Th className="text-right">Sales</Th></tr></thead><tbody>{r.sales_by_day.map((d: any) => <tr key={d.date}><Td>{d.date}</Td><Td className="text-right">{d.bills}</Td><Td className="text-right">{money(d.total)}</Td></tr>)}</tbody></Table>}</Card>
        </div></>}
    </>
  );
}
