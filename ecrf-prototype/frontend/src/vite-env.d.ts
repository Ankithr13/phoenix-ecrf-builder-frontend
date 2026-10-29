/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** API address when the frontend is hosted apart from it. Empty in dev. */
  readonly VITE_API_BASE_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
