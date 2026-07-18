/** @type {import('next').NextConfig} */
const target = process.env.NEXT_OUTPUT;
const isExport = target === "export";

const nextConfig = {
  output: isExport ? "export" : target === "standalone" ? "standalone" : undefined,

  images: { unoptimized: true },

  ...(isExport
    ? {}
    : {
        async rewrites() {
          const api = process.env.CEREBRO_API_PROXY;
          return api ? [{ source: "/api/backend/:path*", destination: `${api}/:path*` }] : [];
        },
      }),
};

export default nextConfig;
