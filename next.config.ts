import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  serverExternalPackages: ['docusign-esign', 'better-sqlite3'],
};

export default nextConfig;