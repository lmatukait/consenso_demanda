/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
  devIndicators: {
    appIsrStatus: false
  },
  // Allow external network IP access for development HMR
  allowedDevOrigins: ["10.1.2.62", "localhost", "127.0.0.1"]
};

export default nextConfig;
