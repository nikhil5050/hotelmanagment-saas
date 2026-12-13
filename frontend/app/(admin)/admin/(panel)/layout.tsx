"use client";
import { Building2, CreditCard, FileClock, LayoutDashboard, LifeBuoy, Package, Wallet } from "lucide-react";
import AppShell from "@/components/app-shell";

const nav = [
  { href: "/admin/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/admin/restaurants", label: "Restaurants", icon: Building2 },
  { href: "/admin/plans", label: "Plans", icon: Package },
  { href: "/admin/subscriptions", label: "Subscriptions", icon: CreditCard },
  { href: "/admin/payments", label: "Payments", icon: Wallet },
  { href: "/admin/support", label: "Support", icon: LifeBuoy },
  { href: "/admin/audit-logs", label: "Audit Logs", icon: FileClock },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return <AppShell aud="admin" nav={nav} loginPath="/admin/login" brand="TableTurn Admin">{children}</AppShell>;
}
