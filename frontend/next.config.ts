import type { NextConfig } from "next";

const config: NextConfig = {
  // The repo root is not a Node project; keep Next from searching above this folder.
  turbopack: { root: import.meta.dirname },
  // `npm run build:share` writes plain files to out/, which the Python server serves.
  ...(process.env.STATIC_EXPORT ? { output: "export" as const } : {}),
};

export default config;
