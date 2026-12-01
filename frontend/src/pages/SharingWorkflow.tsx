// Mode 2 — Privacy-preserving data sharing (University).
// Flow: load dataset -> show detected PII + suggested per-field action (editable) ->
// generate release -> show before/after + validation -> download the safe CSV.
import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import {
  getDatasets,
  sharingPreview,
  createRelease,
  downloadFile,
  releaseDownloadUrl,
} from "../api/client";
import type { Dataset, SharePreview, ShareJob } from "../api/client";

const ACTIONS = ["keep", "pseudonymise", "remove", "generalize"];

export default function SharingWorkflow() {
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [preview, setPreview] = useState<SharePreview | null>(null);
  const [plan, setPlan] = useState<Record<string, string>>({});
  const [job, setJob] = useState<ShareJob | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getDatasets().then((ds) => {
      if (!ds[0]) return;
      setDataset(ds[0]);
      sharingPreview(ds[0].id).then((pv) => {
        setPreview(pv);
        // Pre-fill the plan with the suggested actions.
        const p: Record<string, string> = {};
        pv.fields.forEach((f) => (p[f.field_name] = f.suggested_action));
        setPlan(p);
      });
    });
  }, []);

  async function generate() {
    if (!dataset) return;
    setBusy(true);
    try {
      const fieldPlan: Record<string, { action: string; readable?: boolean; bucket_size?: number }> = {};
      for (const [field, action] of Object.entries(plan)) {
        fieldPlan[field] = { action };
        if (action === "pseudonymise") fieldPlan[field].readable = true;
        if (action === "generalize") fieldPlan[field].bucket_size = 10;
      }
      setJob(await createRelease(dataset.id, "campus_placement", fieldPlan));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Layout modeLabel="Mode 2 · Privacy-Preserving Sharing">
      <div className="content wide">
        <h2>Prepare a dataset for external sharing</h2>
        <p className="subtle">
          {dataset ? `${dataset.name} · ${preview?.record_count ?? 0} records` : "Loading…"}
        </p>

        {preview && (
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
                <tr key={f.field_name}>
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
        )}

        <div className="actions-row">
          <button onClick={generate} disabled={busy || !preview}>
            {busy ? "Generating…" : "Generate release candidate"}
          </button>
        </div>

        {job && (
          <div className="release-result">
            <div className={`validation validation-${job.validation_status}`}>
              Validation: <strong>{job.validation_status}</strong> — {job.validation_notes}
            </div>

            <h3>Before → After (first record)</h3>
            <table className="fields">
              <thead><tr><th>Field</th><th>Original</th><th>Shared</th></tr></thead>
              <tbody>
                {Object.keys(job.sample_before).map((k) => (
                  <tr key={k}>
                    <td className="field-name">{k}</td>
                    <td className="subtle">{String(job.sample_before[k])}</td>
                    <td className={k in job.sample_after ? "value-allow" : "value-restrict"}>
                      {k in job.sample_after ? String(job.sample_after[k]) : "— removed —"}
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
