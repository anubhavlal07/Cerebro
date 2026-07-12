/** @type {import('next').NextConfig} */
const nextConfig = {
  // The FastAPI backend base URL is read on the client from NEXT_PUBLIC_API_BASE_URL
  // (defaults to http://127.0.0.1:8000). Rewrites let same-origin fetches proxy to it in dev.
  async rewrites() {
    const api = process.env.CEREBRO_API_PROXY;
    return api ? [{ source: "/api/backend/:path*", destination: `${api}/:path*` }] : [];
  },
};

export default nextConfig;
