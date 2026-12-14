"use client";
import { useQuery } from "@tanstack/react-query";
import { Printer } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { Button, ErrorState, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { qrUrl } from "@/lib/utils";
import type { TableRow } from "@/types";

function Sheet() {
  const only = useSearchParams().get("table");
  const tables = useQuery({ queryKey: ["tables"], queryFn: () => api<TableRow[]>("/tables") });
  const me = useQuery({ queryKey: ["me-qr"], queryFn: () => api<any>("/restaurant") });
  if (tables.isLoading) return <div className="p-6"><Skeleton className="h-96" /></div>;
  if (tables.isError) return <div className="p-6"><ErrorState error={tables.error} /><p className="text-center text-sm"><a className="text-brand-700 underline" href="/login">Sign in</a></p></div>;
  const list = (tables.data ?? []).filter((t) => !only || t.id === only);
  const name: string = me.data?.name ?? "";
  return (
    <div className="min-h-screen bg-slate-100 p-4 print:bg-white print:p-0">
      <style>{"@media print { @page { size: A4; margin: 10mm; } }"}</style>
      <div className="no-print mx-auto mb-4 flex max-w-3xl items-center justify-between gap-2"><p className="text-sm text-slate-600">{list.length} QR code{list.length === 1 ? "" : "s"} · print and place one on each table</p><Button onClick={() => window.print()}><Printer className="h-4 w-4" />Print</Button></div>
      <div className="mx-auto grid max-w-3xl grid-cols-2 gap-4 print:max-w-none print:gap-3">
        {list.map((t) => (
          <div key={t.id} className="break-inside-avoid rounded-2xl border-2 border-slate-800 bg-white p-5 text-center">
            <div className="text-sm font-semibold text-slate-800">{name}</div>
            <div className="my-1 text-4xl font-extrabold text-slate-900">Table {t.table_number}</div>
            <div className="mx-auto my-3 w-fit"><QRCodeSVG value={qrUrl(t.qr_token)} size={190} level="M" marginSize={1} /></div>
            <div className="text-sm font-medium text-slate-700">Scan to view menu &amp; order</div>
            <div className="text-xs text-slate-500">No app needed</div>
          </div>))}
      </div>
    </div>
  );
}
export default function QrPrintPage() { return <Suspense><Sheet /></Suspense>; }
