"use client";
import { BarChart3, ChefHat, CreditCard, FolderTree, LayoutDashboard, Receipt, Settings, ShoppingBag, Soup, Table2 } from "lucide-react";
import AppShell from "@/components/app-shell";
import { useSettings } from "@/hooks/use-settings";

const nav = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/tables", label: "Tables", icon: Table2 },
  { href: "/orders", label: "Orders", icon: ShoppingBag },
  { href: "/kitchen", label: "Kitchen", icon: ChefHat },
  { href: "/categories", label: "Categories", icon: FolderTree },
  { href: "/products", label: "Products", icon: Soup },
  { href: "/bills", label: "Bills", icon: Receipt },
  { href: "/reports", label: "Reports", icon: BarChart3 },
  { href: "/subscription", label: "Subscription", icon: CreditCard },
  { href: "/settings", label: "Settings", icon: Settings },
];

export default function OwnerLayout({ children }: { children: React.ReactNode }) {
  const { kitchenOn } = useSettings();
  return <AppShell aud="owner" nav={kitchenOn ? nav : nav.filter((n) => n.href !== "/kitchen")} loginPath="/login" brand="TableTurn">{children}</AppShell>;
}
