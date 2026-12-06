// Mode 2 - Privacy-preserving data sharing workspace (Central University).
// Pick a scenario -> the per-field plan pre-fills -> edit any field and watch the data change
// live. Left panel = original data, right panel = transformed data, then the release version
// (what the recipient actually receives) with a download.
import { useEffect, useMemo, useState } from "react";
import Layout from "../components/Layout";
import {
  getDatasets,
  getSharingScenarios,
  getRawRecords,
  transformLocally,
  sharingPreview,
  createRelease,
  buildFieldPlan,
  downloadFile,
  releaseDownloadUrl,
  emailRelease,
} from "../api/client";
import type {
  Dataset,
  SharingScenario,
  SharePreview,
  RawRecords,
  ShareJob,
} from "../api/client";

const ACTIONS = ["keep", "pseudonymise", "remove", "generalize"];

export default function SharingWorkflow() {
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [scenarios, setScenarios] = useState<SharingScenario[]>([]);
  const [scenario, setScenario] = useState<SharingScenario | null>(null);
  const [raw, setRaw] = useState<RawRecords | null>(null);
  const [plan, setPlan] = useState<Record<string, string>>({});
  const [job, setJob] = useState<ShareJob | null>(null);
  const [busy, setBusy] = useState(false);
  const [recipientEmail, setRecipientEmail] = useState("");
  const [emailBusy, setEmailBusy] = useState(false);
  const [emailResult, setEmailResult] = useState<string | null>(null);
  const [emailError, setEmailError] = useState<string | null>(null);

  // Load the dataset, its raw records, and the scenarios once.
  useEffect(() => {
    getDatasets().then((ds) => {
      if (!ds[0]) return;
      setDataset(ds[0]);
      getRawRecords(ds[0].id).then(setRaw);
    });
    getSharingScenarios().then(setScenarios).catch(() => setScenarios([]));
  }, []);

  // The transformed view is derived instantly in the browser (no network call), so editing
  // a field updates the right panel with zero delay.
  const transformed = useMemo(() => {
    if (!raw || Object.keys(plan).length === 0) return null;
    return transformLocally(raw.rows, raw.fields, buildFieldPlan(plan));
  }, [raw, plan]);

  async function pickScenario(s: SharingScenario) {
    if (!dataset) return;
    setScenario(s);
    setJob(null);
    const pv: SharePreview = await sharingPreview(dataset.id, s.id);
    const p: Record<string, string> = {};
    pv.fields.forEach((f) => (p[f.field_name] = f.suggested_action));
    setPlan(p);
  }

  async function generate() {
    if (!dataset || !scenario) return;
    setBusy(true);
    setEmailResult(null);
    setEmailError(null);
    try {
      setJob(await createRelease(dataset.id, scenario.purpose, buildFieldPlan(plan)));
    } finally {
      setBusy(false);
    }
  }

  const fields = raw?.fields ?? [];
  const removed = new Set(transformed?.removed_fields ?? []);
  const keptFields = transformed?.kept_fields ?? fields;
  const sharedCount = Object.values(plan).filter((a) => a !== "remove").length;
  const removedCount = Object.values(plan).filter((a) => a === "remove").length;

  // Render one scrollable data table (optionally marking removed cells).
  const dataTable = (
    cols: string[],
    rows: Record<string, unknown>[],
    opts?: { markRemoved?: boolean },
  ) => (
    <div className="data-scroll">
      <table className="data-table">
        <thead>
          <tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr>
        </thead>
        <tbody>
          {rows.slice(0, 25).map((row, i) => (
            <tr key={i}>
              {cols.map((c) => {
                const gone = opts?.markRemoved && removed.has(c);
                return (
                  <td key={c} className={gone ? "removed-cell" : ""}>
                    {gone ? "—" : String(row[c] ?? "")}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );

  return (
    <Layout modeLabel="Mode 2 · Privacy-Preserving Sharing">
      <div className="content wide">
        <h2>Prepare a dataset for external sharing</h2>
        <p className="subtle">
          {dataset ? `${dataset.name} · ${raw?.rows.length ?? 0} student records` : "Loading…"}
        </p>

        {/* Step 1: pick the scenario */}
        <div className="scenario-grid">
          {scenarios.map((s) => (
            <button
              key={s.id}
              className={"scenario-card" + (scenario?.id === s.id ? " active" : "")}
              onClick={() => pickScenario(s)}
            >
              <div className="scenario-name">{s.name}</div>
              <div className="scenario-desc">{s.description}</div>
            </button>
          ))}
        </div>

        {!scenario && <div className="placeholder">Choose a sharing scenario above to begin.</div>}

        {scenario && raw && (
          <>
            {/* Step 2: editable per-field controls */}
            <div className="plan-summary">
              Sharing <strong>{sharedCount}</strong> fields, removing <strong>{removedCount}</strong>,
              for purpose <strong>{scenario.purpose}</strong>. Edit any field below and watch the
              data change on the right.
            </div>
            <div className="controls-grid">
              {fields.map((f) => (
                <label key={f} className="control-item">
                  <span className="control-field">{f}</span>
                  <select
                    value={plan[f] ?? "keep"}
                    onChange={(e) => setPlan({ ...plan, [f]: e.target.value })}
                  >
                    {ACTIONS.map((a) => <option key={a} value={a}>{a}</option>)}
                  </select>
                </label>
              ))}
            </div>

            {/* Step 3: split view - original vs transformed */}
            <div className="split">
              <div className="split-pane">
                <div className="pane-title pane-raw">Original data (internal only)</div>
                {dataTable(fields, raw.rows)}
              </div>
              <div className="split-pane">
                <div className="pane-title pane-changed">Transformed data (live)</div>
                {transformed
                  ? dataTable(fields, transformed.rows, { markRemoved: true })
                  : <div className="placeholder">Computing…</div>}
              </div>
            </div>

            {/* Step 4: release version (what the recipient receives) */}
            <h3>Release version — what the recipient receives</h3>
            {transformed && (
              <>
                <div className={`validation validation-${transformed.validation.status}`}>
                  Validation: <strong>{transformed.validation.status}</strong> - {transformed.validation.notes}
                </div>
                {dataTable(keptFields, transformed.rows)}
              </>
            )}

            <div className="actions-row">
              <button onClick={generate} disabled={busy}>
                {busy ? "Generating…" : "Generate release candidate"}
              </button>
              {job && (
                <button
                  className="secondary-btn"
                  onClick={() => downloadFile(releaseDownloadUrl(job.id), `release_${job.id}.csv`)}
                >
                  Download release CSV
                </button>
              )}
            </div>

            {job && (
              <div className="email-release-row">
                <label htmlFor="release-email">Send release to an email address</label>
                <div className="email-release-controls">
                  <input
                    id="release-email"
                    type="email"
                    placeholder="recipient@example.com"
                    value={recipientEmail}
                    onChange={(e) => {
                      setRecipientEmail(e.target.value);
                      setEmailResult(null);
                      setEmailError(null);
                    }}
                  />
                  <button
                    className="secondary-btn"
                    disabled={emailBusy || !recipientEmail.trim()}
                    onClick={async () => {
                      setEmailBusy(true);
                      setEmailError(null);
                      setEmailResult(null);
                      try {
                        const res = await emailRelease(job.id, recipientEmail.trim());
                        setEmailResult(`Sent to ${res.recipient_email}`);
                      } catch (e) {
                        setEmailError(
                          (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
                            ?? "Could not send email"
                        );
                      } finally {
                        setEmailBusy(false);
                      }
                    }}
                  >
                    {emailBusy ? "Sending…" : "Send to email"}
                  </button>
                </div>
                {emailResult && <span className="saved-note">{emailResult} ✓</span>}
                {emailError && <div className="error">{emailError}</div>}
              </div>
            )}
          </>
        )}
      </div>
    </Layout>
  );
}
