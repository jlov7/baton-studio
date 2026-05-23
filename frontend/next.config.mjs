import path from "node:path";

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: "export",
  outputFileTracingRoot: path.join(import.meta.dirname, ".."),
  allowedDevOrigins: ["127.0.0.1", "localhost"],
  experimental: {
    optimizePackageImports: ["@xyflow/react", "framer-motion", "@phosphor-icons/react"],
  },
};

export default nextConfig;
