import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  turbopack: {
    rules: {
      "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" },
    },
  },
  images: { remotePatterns: [{ protocol: "https", hostname: "ik.imagekit.io" }] },
  // Free-hosting friendly: the browser only ever talks to THIS origin; Next forwards /api/v1/* to the
  // backend. Cookies stay first-party (works in Safari/iOS) and no custom domain or CORS is needed.
  async rewrites() {
    const backend = process.env.BACKEND_URL;
    return backend ? [{ source: "/api/v1/:path*", destination: `${backend.replace(/\/$/, "")}/api/v1/:path*` }] : [];
  },
  async headers() {
    return [{ source: "/(.*)", headers: [
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "X-Frame-Options", value: "DENY" },
      { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
    ] }];
  },
};

export default nextConfig;
