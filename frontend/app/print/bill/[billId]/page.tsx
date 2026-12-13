"use client";
import { useQuery } from "@tanstack/react-query";
import { Printer } from "lucide-react";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useEffect } from "react";
import Receipt from "@/components/receipt";
import { Button, ErrorState, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import type { Bill } from "@/types";

function Print() {
  const { billId } = useParams<{ billId: string }>();
  const auto = useSearchParams().get("auto") === "1";
  const q = useQuery({ queryKey: ["print", billId], queryFn: () => api<Bill>(`/bills/${billId}/print`), retry: false });
  useEffect(() => { if (auto && q.data) { const t = setTimeout(() => window.print(), 300); return () => clearTimeout(t); } }, [auto, q.data]);
  if (q.isLoading) return <div className="p-6"><Skeleton className="mx-auto h-96 w-72" /></div>;
  if (q.isError) return <div className="p-6"><ErrorState error={q.error} /><p className="text-center text-sm"><a className="text-brand-700 underline" href="/login">Sign in</a></p></div>;
  return (
    <div className="min-h-screen bg-slate-100 py-4 print:bg-white print:py-0">
      <div className="no-print mx-auto mb-3 flex max-w-xs justify-center gap-2"><Button onClick={() => window.print()}><Printer className="h-4 w-4" />Print bill</Button><Button variant="secondary" onClick={() => window.close()}>Close</Button></div>
      <div className="mx-auto shadow print:shadow-none" style={{ width: "fit-content" }}><Receipt bill={q.data!} /></div>
      <p className="no-print mx-auto mt-3 max-w-xs text-center text-xs text-slate-500">Tip: in the print dialog choose your 80mm printer, margins “None”, and turn off headers/footers.</p>
    </div>
  );
}
export default function PrintPage() { return <Suspense><Print /></Suspense>; }
