"use client";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import AuthCard from "@/components/auth-card";
import { Button, Field, Input } from "@/components/ui";
import { api } from "@/lib/api";

export default function ForgotPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  return (
    <AuthCard title="Reset your password" subtitle="We'll email you a reset link" footer={<Link href="/login" className="font-medium text-brand-700">Back to sign in</Link>}>
      {sent ? <p role="status" className="text-sm text-slate-700">If that email is registered, a reset link has been sent. Check your inbox.</p> : (
        <form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); setBusy(true); try { await api("/auth/forgot-password", { body: { email }, auth: false }); setSent(true); } catch (er: any) { toast.error(er.message); } setBusy(false); }}>
          <Field label="Email"><Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Button type="submit" className="w-full" loading={busy}>Send reset link</Button>
        </form>
      )}
    </AuthCard>
  );
}
