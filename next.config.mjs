/** @type {import('next').NextConfig} */
const nextConfig = {
  // Native Node modules that cannot be bundled by Turbopack/webpack —
  // must be loaded at runtime from node_modules.
  serverExternalPackages: ['better-sqlite3', 'docusign-esign', 'pdfjs-dist'],
};

export default nextConfig;
