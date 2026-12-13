"use client";
import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import AuthCard from "@/components/auth-card";
import { Button, Field, Input } from "@/components/ui";
import { api, setToken } from "@/lib/api";

const schema = z.object({
  owner_name: z.string().min(2, "Enter your name"),
  restaurant_name: z.string().min(2, "Enter the restaurant name"),
  email: z.string().email("Enter a valid email"),
  phone: z.string().regex(/^[+\d][\d\s-]{6,19}$/, "Enter a valid phone number"),
  password: z.string().min(8, "At least 8 characters").regex(/[A-Za-z]/, "Include a letter").regex(/\d/, "Include a number"),
  confirm_password: z.string(),
}).refine((v) => v.password === v.confirm_password, { path: ["confirm_password"], message: "Passwords do not match" });

export default function RegisterPage() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const { register, handleSubmit, formState: { errors } } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });
  const onSubmit = handleSubmit(async (v) => {
    setBusy(true);
    try {
      const r = await api<{ access_token: string }>("/auth/register", { body: v, auth: false });
      setToken("owner", r.access_token);
      router.replace("/dashboard");
    } catch (e: any) { toast.error(e.fieldErrors?.[0]?.message ?? e.message); setBusy(false); }
  });
  return (
    <AuthCard title="Create your account" subtitle="Start your free trial — no card needed" footer={<>Already registered? <Link href="/login" className="font-medium text-brand-700">Sign in</Link></>}>
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <Field label="Your name" error={errors.owner_name?.message}><Input autoComplete="name" {...register("owner_name")} /></Field>
        <Field label="Restaurant name" error={errors.restaurant_name?.message}><Input {...register("restaurant_name")} /></Field>
        <Field label="Email" error={errors.email?.message}><Input type="email" autoComplete="email" {...register("email")} /></Field>
        <Field label="Phone number" error={errors.phone?.message}><Input type="tel" autoComplete="tel" {...register("phone")} /></Field>
        <Field label="Password" error={errors.password?.message} hint="8+ characters with letters and numbers"><Input type="password" autoComplete="new-password" {...register("password")} /></Field>
        <Field label="Confirm password" error={errors.confirm_password?.message}><Input type="password" autoComplete="new-password" {...register("confirm_password")} /></Field>
        <Button type="submit" className="w-full" loading={busy}>Create account</Button>
      </form>
    </AuthCard>
  );
}
