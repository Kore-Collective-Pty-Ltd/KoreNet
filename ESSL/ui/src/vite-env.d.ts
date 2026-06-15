/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL: string;
  readonly VITE_GRAPH_URL: string;
  readonly VITE_SIM_URL: string;
  readonly VITE_SCORE_URL: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
