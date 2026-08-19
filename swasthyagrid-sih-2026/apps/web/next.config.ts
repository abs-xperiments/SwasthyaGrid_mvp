import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Pin the workspace root: a stray lockfile in a parent directory otherwise
  // makes Turbopack guess wrongly and warn on every build.
  turbopack: { root: __dirname },
};

export default nextConfig;
