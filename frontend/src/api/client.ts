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
  domain_type: "hospital" | "university" | "banking" | string;
  organization: string;
}

// ---- Mode 2 (sharing) ----
export interface SharingScenario {
  id: string;
  name: string;
  purpose: string;
  description: string;
}
export interface SharePreviewField {
  field_name: string;
  risk_level: string;
  entity_types: string[];
  suggested_action: string;
  sample_value: string;
}
export interface SharePreview {
  dataset_id: string;
  dataset_type: string;
  record_count: number;
  fields: SharePreviewField[];
}
export interface ShareJob {
  id: string;
  dataset_id: string;
  status: string;
  purpose: string;
  validation_status: string;
  validation_notes: string;
  record_count: number;
  metadata: Record<string, unknown>;
  sample_before: Record<string, unknown>;
  sample_after: Record<string, unknown>;
}

// ---- Mode 3 (synthetic + DP) ----
export interface SyntheticJob {
  id: string;
  dataset_id: string;
  status: string;
  row_count: number;
  label: string;
  sample_real: Record<string, unknown>[];
  sample_synthetic: Record<string, unknown>[];
}
export interface DPResult {
  operation: string;
  field: string;
  noisy_answer: number;
  epsilon_spent: number;
  epsilon_remaining: number;
  note: string;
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

// ---- Onboarding: institutions + signup ----
export interface Institution {
  id: string;
  name: string;
  domain_type: string;
}

export async function getInstitutions(mode: string): Promise<Institution[]> {
  return (await api.get("/api/institutions", { params: { mode } })).data;
}

export async function getInstitutionRoles(orgId: string): Promise<string[]> {
  return (await api.get(`/api/institutions/${orgId}/roles`)).data;
}

export async function signup(payload: {
  org_id: string;
  username: string;
  password: string;
  full_name: string;
  role_name: string;
  registration_key: string;
}) {
  const res = await api.post("/api/auth/signup", payload);
  localStorage.setItem("access_token", res.data.access_token);
  localStorage.setItem("refresh_token", res.data.refresh_token);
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

// A field plan sent to the backend: per field, an action plus optional params.
export type FieldPlan = Record<string, { action: string; readable?: boolean; bucket_size?: number }>;

export interface RawRecords {
  dataset_id: string;
  fields: string[];
  rows: Record<string, unknown>[];
}
export interface TransformResult {
  rows: Record<string, unknown>[];
  removed_fields: string[];
  kept_fields: string[];
  validation: { status: string; notes: string };
}

// ---- Mode 2 calls ----
export async function getSharingScenarios(): Promise<SharingScenario[]> {
  return (await api.get("/api/sharing/scenarios")).data;
}
export async function sharingPreview(datasetId: string, scenarioId?: string): Promise<SharePreview> {
  return (await api.post("/api/sharing/preview", { dataset_id: datasetId, scenario_id: scenarioId })).data;
}
export async function getRawRecords(datasetId: string): Promise<RawRecords> {
  return (await api.get("/api/sharing/records", { params: { dataset_id: datasetId } })).data;
}
export async function transformRecords(datasetId: string, fieldPlan: FieldPlan): Promise<TransformResult> {
  return (await api.post("/api/sharing/transform", { dataset_id: datasetId, field_plan: fieldPlan })).data;
}

// Build the full field plan (with params) from a simple field -> action map.
export function buildFieldPlan(plan: Record<string, string>): FieldPlan {
  const out: FieldPlan = {};
  for (const [field, action] of Object.entries(plan)) {
    out[field] = { action };
    if (action === "pseudonymise") out[field].readable = true;
    if (action === "generalize") out[field].bucket_size = 10;
  }
  return out;
}
export async function createRelease(
  datasetId: string,
  purpose: string,
  fieldPlan: Record<string, { action: string; readable?: boolean; bucket_size?: number }>
): Promise<ShareJob> {
  return (
    await api.post("/api/sharing/jobs", {
      dataset_id: datasetId,
      purpose,
      field_plan: fieldPlan,
    })
  ).data;
}
export function releaseDownloadUrl(jobId: string): string {
  return `/api/sharing/jobs/${jobId}/download`;
}

// ---- Mode 3 calls ----
export async function createSynthetic(datasetId: string, count: number): Promise<SyntheticJob> {
  return (await api.post("/api/synthetic/jobs", { dataset_id: datasetId, count })).data;
}
export function syntheticDownloadUrl(jobId: string): string {
  return `/api/synthetic/jobs/${jobId}/download`;
}
export async function dpQuery(
  datasetId: string,
  field: string,
  operation: "average" | "count_over",
  epsilon: number,
  threshold?: number
): Promise<DPResult> {
  return (
    await api.post("/api/analytics/query", {
      dataset_id: datasetId,
      field,
      operation,
      epsilon,
      threshold,
    })
  ).data;
}

// Trigger a browser download for an authenticated file endpoint (adds the bearer token).
export async function downloadFile(url: string, filename: string) {
  const res = await api.get(url, { responseType: "blob" });
  const blobUrl = window.URL.createObjectURL(res.data);
  const a = document.createElement("a");
  a.href = blobUrl;
  a.download = filename;
  a.click();
  window.URL.revokeObjectURL(blobUrl);
}

export default api;
