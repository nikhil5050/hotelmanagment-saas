"use client";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Settings } from "@/types";

/** Restaurant settings (shared react-query cache with the Settings page). `kitchenOn` stays true until loaded so the UI doesn't flicker. */
export function useSettings() {
  const q = useQuery({ queryKey: ["settings"], queryFn: () => api<Settings>("/restaurant/settings"), staleTime: 60_000 });
  return { ...q, kitchenOn: q.data?.kitchen_enabled !== false };
}
