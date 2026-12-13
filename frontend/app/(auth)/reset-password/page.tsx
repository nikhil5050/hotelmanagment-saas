"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { toast } from "sonner";
import AuthCard from "@/components/auth-card";
import { Button, Field, Input } from "@/components/ui";
import { api } from "@/lib/api";

function Form() {
  const token = useSearchParams().get("token") ?? "";
  const router = useRouter();
  const [pw, setPw] = useState(""); const [pw2, setPw2] = useState(""); const [busy, setBusy] = useState(false);
  const mismatch = pw2 !== "" && pw !== pw2;
  return (
    <form className="space-y-4" onSubmit={async (e) => {
      e.preventDefault();
      if (mismatch) return;
      setBusy(true);
      try { await api("/auth/reset-password", { body: { token, new_password: pw }, auth: false }); toast.success("Password updated"); router.replace("/login"); }
      catch (er: any) { toast.error(er.fieldErrors?.[0]?.message ?? er.message); setBusy(false); }
    }}>
      <Field label="New password" hint="8+ characters with letters and numbers"><Input type="password" required minLength={8} value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
      <Field label="Confirm password" error={mismatch ? "Passwords do not match" : undefined}><Input type="password" required value={pw2} onChange={(e) => setPw2(e.target.value)} /></Field>
      <Button type="submit" className="w-full" loading={busy} disabled={!token}>Update password</Button>
      {!token && <p className="text-sm text-red-600">This link is missing its token. Request a new one.</p>}
    </form>
  );
}
export default function ResetPage() {
  return <AuthCard title="Choose a new password" footer={<Link href="/login" className="font-medium text-brand-700">Back to sign in</Link>}><Suspense><Form /></Suspense></AuthCard>;
}
