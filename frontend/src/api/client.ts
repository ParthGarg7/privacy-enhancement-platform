// Thin API client over the FastAPI backend.
// In dev, Vite proxies "/api" to http://localhost:8000 (see vite.config.ts). In the Docker
// Compose setup, nginx proxies "/api" to the backend container (see frontend/nginx.conf.template).
// In both cases the frontend and backend share one origin, so relative URLs (baseURL: "") work
// and nothing needs to be configured. The one exception is deploying the frontend and backend to
// different hosts (e.g. frontend on Vercel, backend on Render): there is no shared origin to
// proxy through, so set VITE_API_BASE_URL to the backend's full origin (e.g.
// https://your-backend.onrender.com, no trailing slash, no /api) as a build-time env var. See the
// README's "Deploying for free" section.
import axios from "axios";

const api = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL ?? "" });

// Safely extract a human-readable message from any API error.
//
// FastAPI returns `detail` as a plain string for most errors (401, 403, 404, our own raised
// HTTPExceptions), but as an ARRAY of {loc, msg, type} objects for Pydantic validation errors
// (422s — e.g. a required field was left empty or malformed). Rendering that array directly in
// JSX (`{error}`) crashes React with "Objects are not valid as a React child", which blanks the
// whole page. This normalizes every shape down to one safe string.
export function extractErrorMessage(e: unknown, fallback: string): string {
  const detail = (e as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const msgs = detail
      .map((item) => (item && typeof item === "object" && "msg" in item ? String((item as { msg: unknown }).msg) : null))
      .filter((m): m is string => !!m);
    if (msgs.length > 0) return msgs.join("; ");
  }
  return fallback;
}

// Attach the access token (if any) to every request.
// In axios v1 `config.headers` is always an AxiosHeaders instance inside interceptors.
api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// The access token is short-lived (30 min — see backend ACCESS_TOKEN_EXPIRE_MINUTES). Without
// this, any request made after it expires 401s and the app falls back to the login screen even
// though the session is still "current" (same tab, refresh token still valid for 7 days) — which
// is exactly what made a page refresh mid-workflow feel like it "lost" your place. On a 401 we
// silently exchange the refresh token for a new access token and retry the original request
// once; concurrent 401s share a single in-flight refresh instead of each racing their own.
let refreshInFlight: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  const refreshToken = sessionStorage.getItem("refresh_token");
  if (!refreshToken) throw new Error("No refresh token");
  const res = await axios.post("/api/auth/refresh", { refresh_token: refreshToken });
  sessionStorage.setItem("access_token", res.data.access_token);
  sessionStorage.setItem("refresh_token", res.data.refresh_token);
  return res.data.access_token;
}

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config;
    const status = error.response?.status;
    // /api/auth/me SHOULD retry-after-refresh (that's the main case: access token expired
    // after sitting on the page a while, refresh token is still good). Login/signup/refresh/
    // logout itself never should — a failed login attempt isn't a session to refresh.
    const url: string = typeof original?.url === "string" ? original.url : "";
    const isNonRetryableAuthCall = ["/api/auth/login", "/api/auth/signup", "/api/auth/refresh", "/api/auth/logout"]
      .some((p) => url.includes(p));
    if (status !== 401 || isNonRetryableAuthCall || original?._retried) {
      return Promise.reject(error);
    }
    original._retried = true;
    try {
      refreshInFlight = refreshInFlight ?? refreshAccessToken();
      const newToken = await refreshInFlight;
      original.headers = original.headers ?? {};
      original.headers.Authorization = `Bearer ${newToken}`;
      return api(original);
    } catch {
      sessionStorage.removeItem("access_token");
      sessionStorage.removeItem("refresh_token");
      return Promise.reject(error);
    } finally {
      refreshInFlight = null;
    }
  }
);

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
export interface NumericStatSummary {
  mean: number;
  median: number;
  mode: number;
}
export interface SyntheticJob {
  id: string;
  dataset_id: string;
  status: string;
  row_count: number;
  label: string;
  sample_real: Record<string, unknown>[];
  sample_synthetic: Record<string, unknown>[];
  numeric_stats: Record<string, { real: NumericStatSummary; synthetic: NumericStatSummary }>;
}
export interface DPResult {
  operation: string;
  field: string;
  noisy_answer: number;
  epsilon_spent: number;
  epsilon_remaining: number;
  mechanism?: string;
  delta?: number;
  note: string;
}
export interface DPGroupResult {
  operation: string;
  field: string;
  group_by: string;
  groups: Record<string, number>;
  epsilon_spent: number;
  epsilon_remaining: number;
  mechanism?: string;
  delta?: number;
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
  sessionStorage.setItem("access_token", res.data.access_token);
  sessionStorage.setItem("refresh_token", res.data.refresh_token);
}

export function logout() {
  // Best-effort server revoke; clear local tokens regardless.
  api.post("/api/auth/logout").catch(() => undefined);
  sessionStorage.removeItem("access_token");
  sessionStorage.removeItem("refresh_token");
}

export async function getMe(): Promise<User> {
  return (await api.get("/api/auth/me")).data;
}

// ---- Onboarding: institutions + signup ----
export interface Institution {
  id: string;
  name: string;
  domain_type: string;
  registration_key: string;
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
  sessionStorage.setItem("access_token", res.data.access_token);
  sessionStorage.setItem("refresh_token", res.data.refresh_token);
}

export async function getDemoAccounts(): Promise<DemoAccount[]> {
  return (await api.get("/api/meta/demo-accounts")).data;
}

// ---- Mode 1 admin: role x field access matrix ----
export interface MatrixCell { action: string; explicit: boolean; }
export interface FieldInfo { name: string; risk_level: string; }
export interface FieldMatrix {
  dataset_type: string;
  organization: string;
  fields: FieldInfo[];
  roles: string[];
  actions: string[];
  matrix: Record<string, Record<string, MatrixCell>>;
}
export async function getFieldMatrix(): Promise<FieldMatrix> {
  return (await api.get("/api/admin/field-matrix")).data;
}
export async function updateFieldMatrix(
  updates: { role_name: string; field_name: string; action: string }[]
): Promise<FieldMatrix> {
  return (await api.put("/api/admin/field-matrix", { updates })).data;
}

export async function getDatasets(): Promise<Dataset[]> {
  return (await api.get("/api/datasets")).data;
}

export async function getRecords(datasetId: string): Promise<RecordSummary[]> {
  return (await api.get(`/api/datasets/${datasetId}/records`)).data;
}

// ---- Mode 1 front-desk patient registration (Receptionist / Hospital Admin) ----
export interface PatientIntake {
  full_name: string;
  date_of_birth: string;
  gender: string;
  phone: string;
  email: string;
  aadhaar_number: string;
  emergency_contact: string;
  room_ward: string;
  admission_date?: string;
}
export async function createPatientRecord(
  datasetId: string,
  payload: PatientIntake
): Promise<RecordSummary> {
  return (await api.post(`/api/datasets/${datasetId}/records`, payload)).data;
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

// --- Client-side transform (mirrors the backend sharing service exactly) ---
// Used for the LIVE preview so editing a field updates instantly with no network call.
// The authoritative CSV is still produced server-side by createRelease().
function _titleAlpha(field: string): string {
  const alpha = field.replace(/[^A-Za-z]/g, "");
  return alpha ? alpha[0].toUpperCase() + alpha.slice(1).toLowerCase() : "Entity";
}
function _generalize(value: string, bucket: number): string {
  const digits = value.replace(/[^\d.]/g, "");
  const num = parseFloat(digits);
  if (!digits || isNaN(num)) return value;
  const low = Math.floor(num / bucket) * bucket;
  const t = value.trim();
  const prefix = "₹$€£".includes(t[0]) ? t[0] : "";
  const suffix = t.endsWith("%") ? "%" : "";
  return `${prefix}${low}-${prefix}${low + bucket}${suffix}`;
}
const _DIRECT_ID: [string, RegExp][] = [
  ["EMAIL", /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/],
  ["AADHAAR", /\b\d{4}[-\s]?\d{4}[-\s]?\d{4}\b/],
  ["PAN", /\b[A-Z]{5}\d{4}[A-Z]\b/],
  ["PHONE", /(?:\+?91[-\s]?)?\d{5}[-\s]?\d{5}/],
];

export function transformLocally(
  rawRows: Record<string, unknown>[],
  fields: string[],
  plan: FieldPlan,
): TransformResult {
  const counters: Record<string, number> = {};
  const seen: Record<string, string> = {};
  const rows = rawRows.map((row) => {
    const out: Record<string, unknown> = {};
    for (const f of fields) {
      const action = plan[f]?.action ?? "keep";
      const val = row[f];
      if (val === null || val === undefined) {
        if (action !== "remove") out[f] = val;
        continue;
      }
      const s = String(val);
      if (action === "remove") continue;
      if (action === "keep") out[f] = val;
      else if (action === "generalize") out[f] = _generalize(s, plan[f]?.bucket_size ?? 10);
      else if (action === "pseudonymise") {
        const key = f + "||" + s;
        if (!seen[key]) {
          const n = (counters[f] = (counters[f] ?? 0) + 1);
          seen[key] = `${_titleAlpha(f)}_${String(n).padStart(3, "0")}`;
        }
        out[f] = seen[key];
      } else out[f] = val;
    }
    return out;
  });
  const removed_fields = fields.filter((f) => plan[f]?.action === "remove").sort();
  const kept_fields = fields.filter((f) => !removed_fields.includes(f));
  const leaked = new Set<string>();
  for (const row of rows.slice(0, 50)) {
    for (const f of kept_fields) {
      const v = String(row[f] ?? "");
      for (const [type, re] of _DIRECT_ID) if (re.test(v)) leaked.add(`${f}:${type}`);
    }
  }
  const validation = leaked.size
    ? { status: "warning", notes: "Possible direct identifiers remain: " + [...leaked].sort().join(", ") }
    : { status: "passed", notes: "Pseudonymisation does not guarantee anonymisation; re-identification may be possible with external data." };
  return { rows, removed_fields, kept_fields, validation };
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
export async function emailRelease(jobId: string, recipientEmail: string): Promise<{ sent: boolean; recipient_email: string }> {
  return (await api.post(`/api/sharing/jobs/${jobId}/email`, { recipient_email: recipientEmail })).data;
}

// ---- Mode 3 calls ----
export async function createSynthetic(datasetId: string): Promise<SyntheticJob> {
  // No row count to pick: the backend always generates as many synthetic rows as real ones.
  return (await api.post("/api/synthetic/jobs", { dataset_id: datasetId })).data;
}
export function syntheticDownloadUrl(jobId: string): string {
  return `/api/synthetic/jobs/${jobId}/download`;
}
export async function dpQuery(
  datasetId: string,
  field: string,
  operation: "average" | "count_over",
  epsilon: number,
  threshold?: number,
  lower?: number,
  upper?: number
): Promise<DPResult> {
  return (
    await api.post("/api/analytics/query", {
      dataset_id: datasetId,
      field,
      operation,
      epsilon,
      threshold,
      lower,
      upper,
    })
  ).data;
}

// Grouped DP breakdown: one numeric field aggregated per category. The whole breakdown costs
// epsilon ONCE (parallel composition over disjoint groups) — see the backend dp_engine.
export async function dpGroupQuery(
  datasetId: string,
  field: string,
  groupBy: string,
  operation: "average" | "count_over",
  epsilon: number,
  threshold?: number,
  lower?: number,
  upper?: number
): Promise<DPGroupResult> {
  return (
    await api.post("/api/analytics/group-query", {
      dataset_id: datasetId,
      field,
      group_by: groupBy,
      operation,
      epsilon,
      threshold,
      lower,
      upper,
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
