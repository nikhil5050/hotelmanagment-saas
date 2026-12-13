"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import AuthCard from "@/components/auth-card";
import { Button, Field, Input, PasswordInput } from "@/components/ui";
import { login } from "@/lib/api";

export default function AdminLogin() {
  const router = useRouter();
  const [email, setEmail] = useState(""); const [pw, setPw] = useState(""); const [busy, setBusy] = useState(false);
  return (
    <AuthCard title="Super Admin" subtitle="Authorized personnel only">
      <form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); setBusy(true); try { await login("admin", email, pw); router.replace("/admin/dashboard"); } catch (er: any) { toast.error(er.message); setBusy(false); } }}>
        <Field label="Email"><Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Password"><PasswordInput required value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
        <Button type="submit" className="w-full" loading={busy}>Sign in</Button>
      </form>
    </AuthCard>
  );
}
