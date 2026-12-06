// Mode 3 — Privacy-Preserving AI / Analytics (Banking · National Finance Bank).
//
// A single Bank Data Officer prepares raw transaction data for AI/analytics using one of two
// Privacy-Enhancing Technologies:
//   1. Synthetic data  — fake rows that keep the data's statistical shape but no real customer.
//   2. Differential privacy — aggregate answers with calibrated noise against a fixed ε budget,
//      either as a single query or a grouped breakdown (parallel composition).
import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import {
  getDatasets,
  createSynthetic,
  downloadFile,
  syntheticDownloadUrl,
  dpQuery,
  dpGroupQuery,
} from "../api/client";
import type { Dataset, SyntheticJob, DPResult, DPGroupResult } from "../api/client";

type Technique = "synthetic" | "dp";
type Operation = "average" | "count_over";

const EPSILON_BUDGET = 5.0; // mirrors dp_engine.TOTAL_EPSILON_BUDGET

// Numeric fields we can aggregate, with PUBLIC plausible bounds (not derived from the real data).
// DP clamps values into these bounds so one record's influence — and the noise — is bounded.
const NUMERIC_FIELDS: Record<string, { label: string; lower: number; upper: number }> = {
  amount: { label: "amount", lower: 0, upper: 25000 },
  balance_after: { label: "balance_after", lower: 0, upper: 600000 },
};
const GROUP_FIELDS = ["transaction_type", "merchant_category", "branch"];

function errMsg(e: unknown, fallback: string): string {
  return (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? fallback;
}

export default function SyntheticData() {
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [technique, setTechnique] = useState<Technique>("synthetic");

  // Synthetic state
  const [job, setJob] = useState<SyntheticJob | null>(null);
  const [synthBusy, setSynthBusy] = useState(false);

  // DP state
  const [operation, setOperation] = useState<Operation>("average");
  const [field, setField] = useState("amount");
  const [groupBy, setGroupBy] = useState(""); // "" = single query, else grouped breakdown
  const [epsilon, setEpsilon] = useState(1.0);
  const [threshold, setThreshold] = useState(1000);
  const [dpResult, setDpResult] = useState<DPResult | null>(null);
  const [dpGroup, setDpGroup] = useState<DPGroupResult | null>(null);
  const [remaining, setRemaining] = useState<number>(EPSILON_BUDGET);
  const [dpError, setDpError] = useState<string | null>(null);
  const [dpBusy, setDpBusy] = useState(false);

  useEffect(() => {
    getDatasets().then((ds) => ds[0] && setDataset(ds[0]));
  }, []);

  async function generate() {
    if (!dataset) return;
    setSynthBusy(true);
    try {
      setJob(await createSynthetic(dataset.id));
    } finally {
      setSynthBusy(false);
    }
  }

  async function runQuery() {
    if (!dataset) return;
    setDpError(null);
    setDpBusy(true);
    const bounds = NUMERIC_FIELDS[field];
    const lower = operation === "average" ? bounds?.lower : undefined;
    const upper = operation === "average" ? bounds?.upper : undefined;
    const thr = operation === "count_over" ? threshold : undefined;
    try {
      if (groupBy) {
        const r = await dpGroupQuery(dataset.id, field, groupBy, operation, epsilon, thr, lower, upper);
        setDpGroup(r);
        setDpResult(null);
        setRemaining(r.epsilon_remaining);
      } else {
        const r = await dpQuery(dataset.id, field, operation, epsilon, thr, lower, upper);
        setDpResult(r);
        setDpGroup(null);
        setRemaining(r.epsilon_remaining);
      }
    } catch (e: unknown) {
      setDpError(errMsg(e, "Query failed"));
    } finally {
      setDpBusy(false);
    }
  }

  function fmt(op: string, v: number): string {
    return op === "average"
      ? "₹" + v.toLocaleString(undefined, { maximumFractionDigits: 2 })
      : v.toLocaleString() + " records";
  }

  const cols = job?.sample_real[0] ? Object.keys(job.sample_real[0]) : [];
  const spent = Math.max(0, EPSILON_BUDGET - remaining);

  // Reusable data table (horizontal scroll) — same look as the Mode 2 panels.
  const dataTable = (rows: Record<string, unknown>[]) => (
    <div className="data-scroll">
      <table className="data-table">
        <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{cols.map((c) => <td key={c}>{String(row[c] ?? "")}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );

  return (
    <Layout modeLabel="Mode 3 · Privacy-Preserving AI / Analytics">
      <div className="content wide">
        <h2>Prepare data for AI &amp; analytics</h2>
        <p className="subtle">
          {dataset ? `${dataset.name} · ${dataset.record_count} transaction records` : "Loading…"}
          {" "}— apply a Privacy-Enhancing Technology so the data can leave the bank safely.
        </p>

        {/* Technique picker */}
        <div className="scenario-grid">
          <button
            className={"scenario-card" + (technique === "synthetic" ? " active" : "")}
            onClick={() => setTechnique("synthetic")}
          >
            <div className="scenario-name">Synthetic data</div>
            <div className="scenario-desc">
              Generate fake records that preserve distributions and categories but contain no real
              customer — safe to hand to a model-training pipeline.
            </div>
          </button>
          <button
            className={"scenario-card" + (technique === "dp" ? " active" : "")}
            onClick={() => setTechnique("dp")}
          >
            <div className="scenario-name">Differential privacy</div>
            <div className="scenario-desc">
              Answer aggregate questions over the real data with calibrated noise and a fixed
              privacy budget (ε), so no individual can be reverse-engineered.
            </div>
          </button>
        </div>

        {/* ---- Synthetic data technique ---- */}
        {technique === "synthetic" && (
          <>
            <div className="plan-summary">
              Generate a synthetic copy of the dataset: as many rows as the real dataset has.
              PII fields get fresh fake values; categorical fields are sampled by their observed
              frequency; <strong>numeric fields are bootstrap-resampled from the real column's own
              values</strong>, so the synthetic data's mean, median, and mode match the real
              data's — only cross-field correlations aren't guaranteed. No real row is reproduced.
            </div>
            <div className="dp-controls">
              <button onClick={generate} disabled={synthBusy || !dataset}>
                {synthBusy ? "Generating…" : "Generate synthetic dataset"}
              </button>
            </div>

            {job && (
              <>
                <div className="synthetic-banner">{job.label} · {job.row_count} rows generated</div>
                <div className="split">
                  <div className="split-pane">
                    <div className="pane-title pane-raw">Real sample (internal only)</div>
                    {dataTable(job.sample_real)}
                  </div>
                  <div className="split-pane">
                    <div className="pane-title pane-changed">Synthetic sample (shareable)</div>
                    {dataTable(job.sample_synthetic)}
                  </div>
                </div>
                <div className="validation validation-passed">
                  No real individual is reproduced; marginal distributions are preserved.
                  Limitation: cross-field correlations are not guaranteed.
                </div>

                {Object.keys(job.numeric_stats).length > 0 && (
                  <>
                    <h3>What's preserved: mean, median, mode</h3>
                    <div className="data-scroll">
                      <table className="fields">
                        <thead>
                          <tr>
                            <th>Field</th>
                            <th>Mean (real / synthetic)</th>
                            <th>Median (real / synthetic)</th>
                            <th>Mode (real / synthetic)</th>
                          </tr>
                        </thead>
                        <tbody>
                          {Object.entries(job.numeric_stats).map(([fname, s]) => (
                            <tr key={fname}>
                              <td className="field-name">{fname}</td>
                              <td>{s.real.mean} / {s.synthetic.mean}</td>
                              <td>{s.real.median} / {s.synthetic.median}</td>
                              <td>{s.real.mode} / {s.synthetic.mode}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </>
                )}

                <div className="actions-row">
                  <button onClick={() => downloadFile(syntheticDownloadUrl(job.id), `synthetic_${job.id}.csv`)}>
                    Download synthetic CSV
                  </button>
                </div>
              </>
            )}
          </>
        )}

        {/* ---- Differential privacy technique ---- */}
        {technique === "dp" && (
          <>
            <div className="plan-summary">
              The analyst never sees individual records. Each query runs server-side over the real
              rows and returns only a noisy aggregate. Every query spends from a fixed ε budget;
              once it&rsquo;s gone, further queries are refused — this stops an attacker from
              averaging the noise away with repeated questions.
            </div>

            {/* Privacy budget meter */}
            <div className="budget">
              <div className="budget-head">
                <span>Privacy budget (ε)</span>
                <span>{remaining.toFixed(2)} of {EPSILON_BUDGET.toFixed(2)} remaining</span>
              </div>
              <div className="budget-bar">
                <div className="budget-fill" style={{ width: `${(remaining / EPSILON_BUDGET) * 100}%` }} />
              </div>
              <div className="subtle small">Spent so far: ε {spent.toFixed(2)}</div>
            </div>

            {/* Query builder */}
            <div className="dp-controls">
              <label>Operation</label>
              <select value={operation} onChange={(e) => setOperation(e.target.value as Operation)}>
                <option value="average">average</option>
                <option value="count_over">count over threshold</option>
              </select>

              <label>Field</label>
              <select value={field} onChange={(e) => setField(e.target.value)}>
                {Object.keys(NUMERIC_FIELDS).map((f) => <option key={f} value={f}>{f}</option>)}
              </select>

              {operation === "count_over" && (
                <>
                  <label>Threshold ₹</label>
                  <input
                    type="number" min={0} step={100} value={threshold}
                    onChange={(e) => setThreshold(parseFloat(e.target.value) || 0)}
                  />
                </>
              )}

              <label>Break down by</label>
              <select value={groupBy} onChange={(e) => setGroupBy(e.target.value)}>
                <option value="">(no breakdown)</option>
                {GROUP_FIELDS.map((g) => <option key={g} value={g}>{g}</option>)}
              </select>

              <label>ε</label>
              <input
                type="number" min={0.1} max={5} step={0.1} value={epsilon}
                onChange={(e) => setEpsilon(parseFloat(e.target.value) || 0.1)}
              />

              <button onClick={runQuery} disabled={dpBusy || !dataset}>
                {dpBusy ? "Running…" : "Run DP query"}
              </button>
            </div>

            {/* Single-query result */}
            {dpResult && (
              <div className="dp-result">
                <div>
                  <strong>≈ {fmt(dpResult.operation, dpResult.noisy_answer)}</strong>{" "}
                  ({dpResult.operation === "average" ? "noisy average of" : "noisy count over threshold,"} {dpResult.field})
                </div>
                <div className="dp-meta">
                  {dpResult.mechanism ?? "Laplace"} mechanism · (ε, {dpResult.delta ?? 0})-DP ·
                  spent ε {dpResult.epsilon_spent} · remaining ε {dpResult.epsilon_remaining}
                </div>
                <div className="subtle">{dpResult.note}</div>
              </div>
            )}

            {/* Grouped breakdown result */}
            {dpGroup && (
              <div className="dp-result">
                <div className="dp-meta">
                  Noisy {dpGroup.operation} of <strong>{dpGroup.field}</strong> by{" "}
                  <strong>{dpGroup.group_by}</strong> · {dpGroup.mechanism ?? "Laplace"} ·
                  one ε for the whole breakdown (parallel composition) · spent ε {dpGroup.epsilon_spent} ·
                  remaining ε {dpGroup.epsilon_remaining}
                </div>
                <table className="fields group-table">
                  <thead><tr><th>{dpGroup.group_by}</th><th>noisy {dpGroup.operation}</th></tr></thead>
                  <tbody>
                    {Object.entries(dpGroup.groups).map(([k, v]) => (
                      <tr key={k}>
                        <td className="field-name">{k}</td>
                        <td className="value">{fmt(dpGroup.operation, v)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div className="subtle">{dpGroup.note}</div>
              </div>
            )}

            {dpError && <div className="error">{dpError}</div>}
          </>
        )}
      </div>
    </Layout>
  );
}
