import type { NextConfig } from "next";

const isGithubPagesBuild = process.env.GITHUB_PAGES === "true";
const requestedBasePath = process.env.PAGES_BASE_PATH?.trim();
const basePath =
  isGithubPagesBuild && requestedBasePath && requestedBasePath !== "/"
    ? requestedBasePath
    : "";

const nextConfig: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: {
    unoptimized: true,
  },
  ...(basePath
    ? {
        basePath,
        assetPrefix: basePath,
      }
    : {}),
};

export default nextConfig;
