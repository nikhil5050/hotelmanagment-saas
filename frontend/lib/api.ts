export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export type Aud = "owner" | "admin";

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string, public fieldErrors?: { field: string; message: string }[]) {
    super(message);
  }
}

// Access tokens live in memory only (never localStorage). The refresh token is an httpOnly cookie
// that JavaScript cannot read. A page reload silently gets a new access token via /refresh.
const tokens: Record<Aud, string | null> = { owner: null, admin: null };
const inflight: Partial<Record<Aud, Promise<string | null>>> = {};
const refreshPath = (a: Aud) => (a === "admin" ? "/admin/auth/refresh" : "/auth/refresh");

export const setToken = (a: Aud, t: string | null) => { tokens[a] = t; };
export const hasToken = (a: Aud) => !!tokens[a];

export function refreshSession(aud: Aud): Promise<string | null> {
  if (!inflight[aud]) {
    inflight[aud] = fetch(API_URL + refreshPath(aud), { method: "POST", credentials: "include" })
      .then(async (r) => (r.ok ? ((await r.json()).access_token as string) : null))
      .catch(() => null)
      .then((t) => { tokens[aud] = t; return t; })
      .finally(() => { delete inflight[aud]; });
  }
  return inflight[aud]!;
}

type Opts = { method?: string; body?: unknown; aud?: Aud; params?: Record<string, string | number | boolean | undefined | null>; blob?: boolean; auth?: boolean };

export async function api<T = unknown>(path: string, o: Opts = {}): Promise<T> {
  const aud = o.aud ?? "owner";
  const qs = o.params ? "?" + new URLSearchParams(Object.entries(o.params).filter(([, v]) => v !== undefined && v !== null && v !== "").map(([k, v]) => [k, String(v)])).toString() : "";
  const send = (tok: string | null) =>
    fetch(API_URL + path + qs, {
      method: o.method ?? (o.body ? "POST" : "GET"),
      credentials: "include",
      headers: { ...(o.body ? { "Content-Type": "application/json" } : {}), ...(tok ? { Authorization: `Bearer ${tok}` } : {}) },
      body: o.body ? JSON.stringify(o.body) : undefined,
    });

  let tok = tokens[aud];
  if (!tok && o.auth !== false) tok = await refreshSession(aud);
  let res = await send(tok);
  if (res.status === 401 && o.auth !== false) {
    tok = await refreshSession(aud);
    if (tok) res = await send(tok);
  }
  if (!res.ok) {
    let data: any = null;
    try { data = await res.json(); } catch {}
    if (res.status === 401 && o.auth !== false) throw new ApiError(401, "Please sign in again", "unauthorized");
    throw new ApiError(res.status, typeof data?.detail === "string" ? data.detail : "Something went wrong", data?.code, data?.errors);
  }
  if (o.blob) return (await res.blob()) as T;
  return (res.status === 204 ? null : await res.json()) as T;
}

export async function login(aud: Aud, email: string, password: string) {
  const r = await api<{ access_token: string }>(aud === "admin" ? "/admin/auth/login" : "/auth/login", { body: { email, password }, aud, auth: false });
  tokens[aud] = r.access_token;
}

export async function logout(aud: Aud) {
  await api(aud === "admin" ? "/admin/auth/logout" : "/auth/logout", { method: "POST", aud, auth: false }).catch(() => {});
  tokens[aud] = null;
}
