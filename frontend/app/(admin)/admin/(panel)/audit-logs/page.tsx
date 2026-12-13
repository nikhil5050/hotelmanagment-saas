"use client";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Card, Empty, ErrorState, Input, PageHeader, Pager, Skeleton, Table, Td, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDateTime } from "@/lib/utils";

export default function AuditLogs() {
  const [action, setAction] = useState("");
  const [page, setPage] = useState(1);
  const q = useQuery({ queryKey: ["admin", "audit", action, page], queryFn: () => api<any>("/admin/audit-logs", { aud: "admin", params: { action, page, page_size: 50 } }), placeholderData: (p) => p });
  return (
    <>
      <PageHeader
        title="Audit logs"
        description="Sensitive actions across all restaurants"
        actions={<Input aria-label="Filter by action prefix" className="w-64" placeholder="Action prefix, e.g. bill. or subscription" value={action} onChange={(e) => { setAction(e.target.value); setPage(1); }} />}
      />
      <Card>
        {q.isLoading ? <Skeleton className="m-5 h-40" /> : q.isError ? <ErrorState error={q.error} /> : !q.data?.items.length ? <Empty title="No log entries" /> : (
          <>
            <Table>
              <thead><tr><Th>When</Th><Th>Action</Th><Th>Entity</Th><Th>Details</Th><Th>IP</Th></tr></thead>
              <tbody>
                {q.data.items.map((a: any) => (
                  <tr key={a.id}>
                    <Td className="whitespace-nowrap">{fmtDateTime(a.created_at)}</Td>
                    <Td className="font-mono text-xs">{a.action}</Td>
                    <Td className="text-xs">{a.entity_type}</Td>
                    <Td className="max-w-md truncate font-mono text-xs text-slate-600">{a.details ? JSON.stringify(a.details) : ""}</Td>
                    <Td className="text-xs">{a.ip ?? ""}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <Pager page={page} pageSize={50} total={q.data.total} onChange={setPage} />
          </>
        )}
      </Card>
    </>
  );
}
