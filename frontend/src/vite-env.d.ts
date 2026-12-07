/// <reference types="vite/client" />

interface ImportMetaEnv {
  // Optional: set this at build time to point the frontend at a backend hosted on a different
  // origin (e.g. deploying the frontend to Vercel and the backend to Render). Leave unset for
  // local dev and the Docker Compose setup, where the frontend and backend share one origin.
  readonly VITE_API_BASE_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
