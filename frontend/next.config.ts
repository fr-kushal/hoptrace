import type { NextConfig } from "next";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${API_URL}/api/:path*`,
      },
    ];
  },
  webpack: (config, { dev }) => {
    config.externals.push({ canvas: "canvas" });
    if (dev) {
      config.cache = false;
    }
    return config;
  },
};

export default nextConfig;
