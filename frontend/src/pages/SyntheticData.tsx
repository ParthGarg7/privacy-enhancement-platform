// Mode 3 — Privacy-preserving AI / analytics (Banking).
// Two tools: generate synthetic data (preserves distributions), and run differential-privacy
// aggregate queries against a privacy budget.
import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import {
  getDatasets,
  createSynthetic,
  downloadFile,
  syntheticDownloadUrl,
  dpQuery,
} from "../api/client";
import type { Dataset, SyntheticJob, DPResult } from "../api/client";

export default function SyntheticData() {
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [job, setJob] = useState<SyntheticJob | null>(null);
  const [busy, setBusy] = useState(false);

  // DP query state
  const [field, setField] = useState("amount");
  const [epsilon, setEpsilon] = useState(1.0);
  const [dpResult, setDpResult] = useState<DPResult | null>(null);
  const [dpError, setDpError] = useState<string | null>(null);

  useEffect(() => {
    getDatasets().then((ds) => ds[0] && setDataset(ds[0]));
  }, []);

  async function generate() {
    if (!dataset) return;
    setBusy(true);
    try {
      setJob(await createSynthetic(dataset.id, 25));
    } finally {
      setBusy(false);
    }
  }

  async function runQuery() {
    if (!dataset) return;
    setDpError(null);
    try {
      setDpResult(await dpQuery(dataset.id, field, "average", epsilon));
    } catch (e: unknown) {
      const msg =
        (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Query failed";
      setDpError(msg);
    }
  }

  const cols = job?.sample_real[0] ? Object.keys(job.sample_real[0]).slice(0, 6) : [];

  return (
    <Layout modeLabel="Mode 3 · Privacy-Preserving AI / Analytics">
      <div className="content wide">
        <h2>Synthetic data for model training</h2>
        <p className="subtle">
          {dataset ? dataset.name : "Loading…"} — generate fake records that keep the real data's
          statistical shape but contain no real customer.
        </p>

        <div className="actions-row">
          <button onClick={generate} disabled={busy || !dataset}>
            {busy ? "Generating…" : "Generate synthetic dataset"}
          </button>
        </div>

        {job && (
          <div className="release-result">
            <div className="synthetic-banner">{job.label} · {job.row_count} rows</div>

            <h3>Real vs synthetic (first record)</h3>
            <table className="fields">
              <thead><tr><th>Field</th><th>Real</th><th>Synthetic</th></tr></thead>
              <tbody>
                {cols.map((k) => (
                  <tr key={k}>
                    <td className="field-name">{k}</td>
                    <td className="subtle">{String(job.sample_real[0][k])}</td>
                    <td className="value-mask">{String(job.sample_synthetic[0][k])}</td>
                  </tr>
                ))}
              </tbody>
            </table>

            <div className="actions-row">
              <button onClick={() => downloadFile(syntheticDownloadUrl(job.id), `synthetic_${job.id}.csv`)}>
                Download synthetic CSV
              </button>
            </div>
          </div>
        )}

        <hr className="divider" />

        <h2>Differential-privacy query</h2>
        <p className="subtle">
          Ask an aggregate question over the real data. The answer carries calibrated noise, and
          each query spends from a fixed privacy budget (ε), so individuals can't be reverse-engineered.
        </p>
        <div className="dp-controls">
          <label>Average of field:</label>
          <select value={field} onChange={(e) => setField(e.target.value)}>
            <option value="amount">amount</option>
            <option value="balance_after">balance_after</option>
          </select>
          <label>ε</label>
          <input
            type="number" min={0.1} max={5} step={0.1} value={epsilon}
            onChange={(e) => setEpsilon(parseFloat(e.target.value))}
          />
          <button onClick={runQuery} disabled={!dataset}>Run query</button>
        </div>

        {dpResult && (
          <div className="dp-result">
            <strong>≈ {dpResult.noisy_answer.toLocaleString()}</strong> (avg {dpResult.field}) ·
            spent ε {dpResult.epsilon_spent} · remaining ε {dpResult.epsilon_remaining}
            <div className="subtle">{dpResult.note}</div>
          </div>
        )}
        {dpError && <div className="error">{dpError}</div>}
      </div>
    </Layout>
  );
}
