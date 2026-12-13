"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { Button, Card, Empty, ErrorState, Modal, PageHeader, Pager, Select, Skeleton, StatusBadge, Table, Td, Textarea, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDateTime } from "@/lib/utils";

const STATUSES = ["open", "in_progress", "resolved", "closed"];

export default function Support() {
  const qc = useQueryClient();
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const [sel, setSel] = useState<any>(null);
  const q = useQuery({ queryKey: ["admin", "support", status, page], queryFn: () => api<any>("/admin/support", { aud: "admin", params: { status, page, page_size: 25 } }), placeholderData: (p) => p });
  const save = useMutation({
    mutationFn: () => api(`/admin/support/${sel.id}`, { aud: "admin", method: "PATCH", body: { status: sel.status, admin_notes: sel.admin_notes ?? "" } }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["admin"] }); setSel(null); toast.success("Updated"); },
    onError: (e: any) => toast.error(e.message),
  });
  return (
    <>
      <PageHeader
        title="Support requests"
        actions={
          <Select aria-label="Status" className="w-40" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">All</option>
            {STATUSES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
          </Select>
        }
      />
      <Card>
        {q.isLoading ? <Skeleton className="m-5 h-40" /> : q.isError ? <ErrorState error={q.error} /> : !q.data?.items.length ? <Empty title="No support requests" /> : (
          <>
            <Table>
              <thead><tr><Th>Restaurant</Th><Th>Subject</Th><Th>Status</Th><Th>Received</Th></tr></thead>
              <tbody>
                {q.data.items.map((s: any) => (
                  <tr key={s.id} className="cursor-pointer hover:bg-slate-50" onClick={() => setSel(s)}>
                    <Td className="font-medium">{s.restaurant_name}</Td><Td>{s.subject}</Td><Td><StatusBadge status={s.status} /></Td><Td>{fmtDateTime(s.created_at)}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <Pager page={page} pageSize={25} total={q.data.total} onChange={setPage} />
          </>
        )}
      </Card>
      <Modal open={!!sel} onClose={() => setSel(null)} title={sel?.subject ?? ""}>
        {sel && (
          <div className="space-y-3">
            <p className="whitespace-pre-wrap rounded bg-slate-50 p-3 text-sm">{sel.message}</p>
            <Select aria-label="Status" value={sel.status} onChange={(e) => setSel({ ...sel, status: e.target.value })}>
              {STATUSES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
            </Select>
            <Textarea aria-label="Admin notes" placeholder="Internal notes (not visible to the restaurant)" value={sel.admin_notes ?? ""} onChange={(e) => setSel({ ...sel, admin_notes: e.target.value })} />
            <div className="flex justify-end"><Button loading={save.isPending} onClick={() => save.mutate()}>Save</Button></div>
          </div>
        )}
      </Modal>
    </>
  );
}
