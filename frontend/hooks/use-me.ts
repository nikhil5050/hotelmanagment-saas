"use client";
import { useQuery } from "@tanstack/react-query";
import { api, type Aud } from "@/lib/api";
import type { Me } from "@/types";

export function useMe(aud: Aud = "owner") {
  return useQuery({
    queryKey: ["me", aud],
    queryFn: () => api<Me>(aud === "admin" ? "/admin/me" : "/auth/me", { aud }),
    staleTime: 60_000,
    retry: false,
  });
}
