const isStandalone =
  !process.env.VERCEL &&
  (process.env.STANDALONE === "true" ||
    process.env.DOCKER_BUILD === "true" ||
    process.platform !== "win32");

const nextConfig = {
  ...(isStandalone ? { output: "standalone" } : {}),

  reactStrictMode: true,

  transpilePackages: [
    "@ai-rxos/ui",
    "@ai-rxos/sdk",
    "@ai-rxos/types",
  ],

  experimental: {
    optimizePackageImports: ["@ai-rxos/ui"],
  },
};

export default nextConfig;