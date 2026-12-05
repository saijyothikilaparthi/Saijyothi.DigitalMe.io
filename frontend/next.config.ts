import type { NextConfig } from "next";

const config: NextConfig = {
  // The repo root is not a Node project; keep Next from searching above this folder.
  turbopack: { root: import.meta.dirname },
};

export default config;
