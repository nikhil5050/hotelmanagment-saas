"use client";
import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import { useState } from "react";
import AuthCard from "@/components/auth-card";
import { Button, Field, Input, PasswordInput } from "@/components/ui";
import { login } from "@/lib/api";

const schema = z.object({ email: z.string().email("Enter a valid email"), password: z.string().min(1, "Enter your password") });

export default function LoginPage() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const { register, handleSubmit, formState: { errors } } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });
  const onSubmit = handleSubmit(async (v) => {
    setBusy(true);
    try { await login("owner", v.email, v.password); router.replace("/dashboard"); }
    catch (e: any) { toast.error(e.message); setBusy(false); }
  });
  return (
    <AuthCard title="Welcome back" subtitle="Sign in to manage your restaurant" footer={<>New here? <Link href="/register" className="font-medium text-brand-700">Create an account</Link></>}>
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <Field label="Email" error={errors.email?.message}><Input type="email" autoComplete="email" {...register("email")} /></Field>
        <Field label="Password" error={errors.password?.message}><PasswordInput autoComplete="current-password" {...register("password")} /></Field>
        <div className="text-right text-sm"><Link href="/forgot-password" className="text-brand-700">Forgot password?</Link></div>
        <Button type="submit" className="w-full" loading={busy}>Sign in</Button>
      </form>
    </AuthCard>
  );
}
