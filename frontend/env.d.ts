/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Override the API base (defaults to same-origin `/api/v1`, proxied by Vite/Nginx). */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
