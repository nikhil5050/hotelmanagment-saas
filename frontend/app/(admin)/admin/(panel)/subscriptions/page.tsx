"use client";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { Card, Empty, ErrorState, PageHeader, Pager, Select, Skeleton, StatusBadge, Table, Td, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/utils";
import type { Sub } from "@/types";

export default function Subscriptions() {
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const q = useQuery({
    queryKey: ["admin", "subs", status, page],
    queryFn: () => api<any>("/admin/subscriptions", { aud: "admin", params: { status, page, page_size: 25 } }),
    placeholderData: (p) => p,
  });
  return (
    <>
      <PageHeader
        title="Subscriptions"
        description="Open a restaurant to assign, renew, extend or suspend"
        actions={
          <Select aria-label="Status" className="w-40" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">All</option>
            {["trial", "active", "expired", "suspended", "cancelled"].map((s) => <option key={s}>{s}</option>)}
          </Select>
        }
      />
      <Card>
        {q.isLoading ? <Skeleton className="m-5 h-40" /> : q.isError ? <ErrorState error={q.error} /> : !q.data?.items.length ? <Empty title="No subscriptions" /> : (
          <>
            <Table>
              <thead><tr><Th>Restaurant</Th><Th>Plan</Th><Th>Cycle</Th><Th>Status</Th><Th>Start</Th><Th>Expiry</Th><Th>Days left</Th></tr></thead>
              <tbody>
                {q.data.items.map((s: Sub) => (
                  <tr key={s.restaurant_id}>
                    <Td><Link className="font-medium text-brand-700" href={`/admin/restaurants/${s.restaurant_id}`}>{s.restaurant_name}</Link></Td>
                    <Td>{s.plan_name ?? "—"}</Td>
                    <Td className="capitalize">{s.billing_cycle}</Td>
                    <Td><StatusBadge status={s.status} /></Td>
                    <Td>{fmtDate(s.start_date)}</Td>
                    <Td>{fmtDate(s.expiry_date)}</Td>
                    <Td>{s.days_remaining ?? "—"}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <Pager page={page} pageSize={25} total={q.data.total} onChange={setPage} />
          </>
        )}
      </Card>
    </>
  );
}
