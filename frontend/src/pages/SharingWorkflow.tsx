// Mode 2 - Privacy-preserving data sharing (University).
// Flow: pick a sharing scenario -> the panel pre-fills a per-field plan for that purpose ->
// admin tweaks any field -> generate release -> before/after + validation -> download CSV.
// The same dataset produces a different "safe version" depending on the scenario/purpose.
import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import {
  getDatasets,
  getSharingScenarios,
  sharingPreview,
  createRelease,
  downloadFile,
  releaseDownloadUrl,
} from "../api/client";
import type { Dataset, SharingScenario, SharePreview, ShareJob } from "../api/client";

const ACTIONS = ["keep", "pseudonymise", "remove", "generalize"];

export default function SharingWorkflow() {
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [scenarios, setScenarios] = useState<SharingScenario[]>([]);
  const [scenario, setScenario] = useState<SharingScenario | null>(null);
  const [preview, setPreview] = useState<SharePreview | null>(null);
  const [plan, setPlan] = useState<Record<string, string>>({});
  const [job, setJob] = useState<ShareJob | null>(null);
  const [busy, setBusy] = useState(false);

  // Load the dataset and the available scenarios once.
  useEffect(() => {
    getDatasets().then((ds) => ds[0] && setDataset(ds[0]));
    getSharingScenarios().then(setScenarios).catch(() => setScenarios([]));
  }, []);

  // When a scenario is picked, fetch its pre-filled plan.
  async function pickScenario(s: SharingScenario) {
    if (!dataset) return;
    setScenario(s);
    setJob(null);
    const pv = await sharingPreview(dataset.id, s.id);
    setPreview(pv);
    const p: Record<string, string> = {};
    pv.fields.forEach((f) => (p[f.field_name] = f.suggested_action));
    setPlan(p);
  }

  async function generate() {
    if (!dataset || !scenario) return;
    setBusy(true);
    try {
      const fieldPlan: Record<string, { action: string; readable?: boolean; bucket_size?: number }> = {};
      for (const [field, action] of Object.entries(plan)) {
        fieldPlan[field] = { action };
        if (action === "pseudonymise") fieldPlan[field].readable = true;
        if (action === "generalize") fieldPlan[field].bucket_size = 10;
      }
      setJob(await createRelease(dataset.id, scenario.purpose, fieldPlan));
    } finally {
      setBusy(false);
    }
  }

  const sharedCount = Object.values(plan).filter((a) => a !== "remove").length;
  const removedCount = Object.values(plan).filter((a) => a === "remove").length;

  return (
    <Layout modeLabel="Mode 2 · Privacy-Preserving Sharing">
      <div className="content wide">
        <h2>Prepare a dataset for external sharing</h2>
        <p className="subtle">
          {dataset ? `${dataset.name} · ${preview?.record_count ?? 0} records` : "Loading…"}
        </p>

        {/* Step 1: choose the sharing scenario (purpose) */}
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

        {/* Step 2: review and tune the per-field plan for this scenario */}
        {preview && scenario && (
          <>
            <div className="plan-summary">
              Sharing <strong>{sharedCount}</strong> fields, removing <strong>{removedCount}</strong>,
              for purpose <strong>{scenario.purpose}</strong>.
            </div>
            <table className="fields">
              <thead>
                <tr>
                  <th>Field</th>
                  <th>Sample</th>
                  <th>Risk</th>
                  <th>Action for sharing</th>
                </tr>
              </thead>
              <tbody>
                {preview.fields.map((f) => (
                  <tr key={f.field_name} className={plan[f.field_name] === "remove" ? "row-restrict" : ""}>
                    <td className="field-name">{f.field_name}</td>
                    <td className="subtle">{f.sample_value}</td>
                    <td><span className={`risk risk-${f.risk_level}`}>{f.risk_level}</span></td>
                    <td>
                      <select
                        value={plan[f.field_name] ?? "keep"}
                        onChange={(e) => setPlan({ ...plan, [f.field_name]: e.target.value })}
                      >
                        {ACTIONS.map((a) => <option key={a} value={a}>{a}</option>)}
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            <div className="actions-row">
              <button onClick={generate} disabled={busy}>
                {busy ? "Generating…" : "Generate release candidate"}
              </button>
            </div>
          </>
        )}

        {!scenario && (
          <div className="placeholder">Choose a sharing scenario above to begin.</div>
        )}

        {/* Step 3: result */}
        {job && (
          <div className="release-result">
            <div className={`validation validation-${job.validation_status}`}>
              Validation: <strong>{job.validation_status}</strong> - {job.validation_notes}
            </div>

            <h3>Before and after (first record)</h3>
            <table className="fields">
              <thead><tr><th>Field</th><th>Original</th><th>Shared</th></tr></thead>
              <tbody>
                {Object.keys(job.sample_before).map((k) => (
                  <tr key={k}>
                    <td className="field-name">{k}</td>
                    <td className="subtle">{String(job.sample_before[k])}</td>
                    <td className={k in job.sample_after ? "value-allow" : "value-restrict"}>
                      {k in job.sample_after ? String(job.sample_after[k]) : "- removed -"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            <div className="actions-row">
              <button onClick={() => downloadFile(releaseDownloadUrl(job.id), `release_${job.id}.csv`)}>
                Download release CSV
              </button>
            </div>
          </div>
        )}
      </div>
    </Layout>
  );
}
