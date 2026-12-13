"use client";
import { useQuery } from "@tanstack/react-query";
import { ErrorState, PageHeader, Stat } from "@/components/ui";
import { api } from "@/lib/api";
import { money } from "@/lib/utils";

export default function AdminDashboard() {
  const q = useQuery({ queryKey: ["admin", "dashboard"], queryFn: () => api<any>("/admin/dashboard", { aud: "admin" }) });
  const d = q.data;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  return (
    <>
      <PageHeader title="Dashboard" />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
        <Stat loading={q.isLoading} label="Total restaurants" value={d?.total_restaurants} />
        <Stat loading={q.isLoading} label="Active restaurants" value={d?.active_restaurants} />
        <Stat loading={q.isLoading} label="Expired subscriptions" value={d?.expired_subscriptions} />
        <Stat loading={q.isLoading} label="Suspended restaurants" value={d?.suspended_restaurants} />
        <Stat loading={q.isLoading} label="Monthly recurring value" value={money(d?.monthly_recurring_value)} sub="From configured plan prices — not collected revenue" />
        <Stat loading={q.isLoading} label="Manually recorded payments" value={money(d?.total_recorded_payments)} sub={d && `${money(d.total_verified_payments)} verified`} />
      </div>
    </>
  );
}
