"use client";
import { useState } from "react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { Button } from "@/components/ui";

// Uploads straight to ImageKit using a short-lived signature from our API.
// The ImageKit PRIVATE key never reaches the browser.
export default function ImageUpload({ value, onChange }: { value?: string | null; onChange: (url: string) => void }) {
  const [busy, setBusy] = useState(false);
  async function pick(file: File) {
    setBusy(true);
    try {
      const a = await api<any>("/uploads/imagekit-auth");
      if (!a.allowedTypes.includes(file.type)) throw new Error("Use a JPG, PNG or WebP image");
      if (file.size > a.maxBytes) throw new Error(`Image must be under ${Math.round(a.maxBytes / 1048576)} MB`);
      const fd = new FormData();
      fd.append("file", file); fd.append("fileName", file.name); fd.append("publicKey", a.publicKey);
      fd.append("signature", a.signature); fd.append("expire", String(a.expire)); fd.append("token", a.token); fd.append("folder", "/rms");
      const r = await fetch("https://upload.imagekit.io/api/v1/files/upload", { method: "POST", body: fd });
      if (!r.ok) throw new Error("Upload failed");
      onChange((await r.json()).url);
    } catch (e: any) { toast.error(e.message); }
    setBusy(false);
  }
  return (
    <div className="flex items-center gap-3">
      {value ? <img src={value} alt="" className="h-14 w-14 rounded-lg object-cover" /> : <div className="h-14 w-14 rounded-lg bg-slate-100" />}
      <label><input type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" onChange={(e) => e.target.files?.[0] && pick(e.target.files[0])} />
        <span className="inline-flex h-9 cursor-pointer items-center rounded-lg border border-slate-300 px-3 text-sm hover:bg-slate-50">{busy ? "Uploading…" : value ? "Change image" : "Upload image"}</span></label>
      {value && <Button type="button" variant="ghost" size="sm" onClick={() => onChange("")}>Remove</Button>}
    </div>
  );
}
