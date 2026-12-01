// Thin API client over the FastAPI backend.
// In dev, Vite proxies "/api" to http://localhost:8000 (see vite.config.ts), so we use
// relative URLs and don't hard-code the host.
import axios from "axios";

const api = axios.create({ baseURL: "" });

// Attach the access token (if any) to every request.
// In axios v1 `config.headers` is always an AxiosHeaders instance inside interceptors.
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ---- Types mirroring the backend response shapes ----
export interface DemoAccount {
  domain: string;
  organization: string;
  username: string;
  role: string;
  password: string;
}

export interface User {
  id: string;
  org_id: string;
  username: string;
  email: string;
  full_name: string;
  is_active: boolean;
  roles: string[];
}

export interface Dataset {
  id: string;
  name: string;
  dataset_type: string;
  record_count: number;
}

export interface RecordSummary {
  id: string;
  label: string;
}

export interface RenderedField {
  field_name: string;
  display_value: string;
  decision: "allow" | "mask" | "restrict" | "deny";
  risk_level: "low" | "medium" | "high" | "restricted";
  reason: string;
}

export interface RecordView {
  record_id: string;
  dataset_type: string;
  domain_type: string;
  purpose: string;
  viewer_roles: string[];
  fields: RenderedField[];
  summary: Record<string, number>;
}

// ---- API calls ----
export async function login(usernameOrEmail: string, password: string) {
  const res = await api.post("/api/auth/login", {
    username_or_email: usernameOrEmail,
    password,
  });
  localStorage.setItem("access_token", res.data.access_token);
  localStorage.setItem("refresh_token", res.data.refresh_token);
}

export function logout() {
  // Best-effort server revoke; clear local tokens regardless.
  api.post("/api/auth/logout").catch(() => undefined);
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
}

export async function getMe(): Promise<User> {
  return (await api.get("/api/auth/me")).data;
}

export async function getDemoAccounts(): Promise<DemoAccount[]> {
  return (await api.get("/api/meta/demo-accounts")).data;
}

export async function getDatasets(): Promise<Dataset[]> {
  return (await api.get("/api/datasets")).data;
}

export async function getRecords(datasetId: string): Promise<RecordSummary[]> {
  return (await api.get(`/api/datasets/${datasetId}/records`)).data;
}

export async function viewRecord(recordId: string): Promise<RecordView> {
  return (await api.get(`/api/records/${recordId}`)).data;
}

export default api;
