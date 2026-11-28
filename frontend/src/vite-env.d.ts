/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Backend API base URL. Leave empty in development to use the Vite proxy ("/api/v1"). */
  readonly VITE_API_BASE_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
