/** @type {import('next').NextConfig} */
const nextConfig = {
  // better-sqlite3 and docusign-esign use native Node modules
  // that cannot be bundled by webpack — must be loaded at runtime
  serverExternalPackages: ['better-sqlite3', 'docusign-esign'],
};

export default nextConfig;
