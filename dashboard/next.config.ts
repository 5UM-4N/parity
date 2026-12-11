import type { NextConfig } from "next";

const api = process.env.PARITY_API ?? "http://localhost:8077";

const config: NextConfig = process.env.STATIC_DATA
  ? { output: "export", basePath: process.env.BASE_PATH ?? "", trailingSlash: true }
  : {
      async rewrites() {
        return [{ source: "/api/:path*", destination: `${api}/api/:path*` }];
      },
    };

export default config;
