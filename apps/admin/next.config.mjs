/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  transpilePackages: ["@ai-rxos/ui", "@ai-rxos/sdk", "@ai-rxos/types"],
};

export default nextConfig;