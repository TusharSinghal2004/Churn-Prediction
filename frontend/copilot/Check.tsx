import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Download, LineChart, UsersRound, TriangleAlert, Plus, Trash2, CalendarDays } from "lucide-react";
import { Link } from "react-router-dom";
import { count, errorMessage, jsonPost, percent, post, riskTier } from "./api";
import type { Customer, Feedback, Individual, Risk, Run } from "./api";
import { Status } from "./Status";

const levels: { key: Risk; label: string }[] = [
  { key: "low", label: "Low · below 40%" },
  { key: "medium", label: "Medium · 40% to below 70%" },
  { key: "high", label: "High · 70% and above" },
];
const steps = [
  ["Data sources", "Try synthetic orders, upload a CSV, or connect a store."],
  ["Model statistics", "Review risk distribution and the training, calibration, and test dates."],
  ["Customer export", "Browse flagged customers by risk band or download the full flagged CSV."],
  ["Individual check", "Score a customer using purchase dates and amounts, then review the explanation."],
];

function Walkthrough({ stage, setStage, ready }: {
  stage: number; setStage: (stage: number | null) => void; ready: boolean;
}) {
  return <section className="panel walkthrough result-enter" aria-label="Guided walkthrough">
    <h2>Guided walkthrough</h2>
    <div className="walkthrough-nav" aria-label="Walkthrough stages">
      {steps.map(([label], index) => <button type="button" className="btn" key={label} aria-current={stage === index ? "step" : undefined} onClick={() => setStage(index)}>{label}</button>)}
    </div>
    <p className="muted" aria-live="polite">{steps[stage][1]}{stage > 0 && !ready && " Load an order source to see results."}</p>
    <div className="walkthrough-actions">
      <button type="button" className="btn" disabled={!stage} onClick={() => setStage(stage - 1)}>Previous</button>
      <button type="button" className="btn primary" disabled={stage === steps.length - 1} onClick={() => setStage(stage + 1)}>Next component</button>
      <button type="button" className="btn" onClick={() => setStage(null)}>Show full dashboard</button>
    </div>
  </section>;
}

function Metrics({ run }: { run?: Run }) {
  const cards = [
    { label: "Customers scored", value: run && count(run.scored), hint: run ? `Scores as of ${run.as_of}` : "Latest order date", icon: UsersRound },
    { label: "High-risk customers", value: run && count(run.high_risk), hint: "70% churn risk or higher", icon: TriangleAlert, Plus, Trash2, CalendarDays },
    { label: "Model PR-AUC", value: run?.pr_auc.toFixed(3), hint: "Measured on a later test period", icon: LineChart },
  ];
  return <div className="metrics result-enter" aria-label="Summary metrics">
    {cards.map(({ label, value, hint, icon: Icon }) => <article className="card" key={label}>
      <span className="metric-label">{label}<span className="metric-icon"><Icon size={15} aria-hidden="true" /></span></span>
      <strong className="number">{value ?? "—"}</strong><small>{hint}</small>
    </article>)}
  </div>;
}

function Distribution({ run }: { run?: Run }) {
  return <section className="panel" aria-labelledby="distribution-title">
    <h2 id="distribution-title">Risk distribution</h2><p className="muted">Share of all scored customers by risk level.</p>
    <div className="distribution">
      <div className="bar" aria-hidden="true">{levels.map(({ key }) => <span key={key} className={`risk-${key} risk-bar`} style={{ width: run?.scored ? percent(run.risk_distribution[key] / run.scored) : "0%" }} />)}</div>
      <ul className="legend">{levels.map(({ key, label }) => <li key={key}><span className={`dot risk-${key}`} />{label}<strong>{run ? count(run.risk_distribution[key]) : "—"}</strong></li>)}</ul>
    </div>
  </section>;
}

function Sources({ busy, onSample, onUpload, feedback }: {
  busy: boolean; onSample: () => void; onUpload: (form: FormData) => void; feedback?: Feedback;
}) {
  return <section className="panel" id="train-model" tabIndex={-1}>
    <h2>Train a model</h2><p className="muted">Use synthetic orders, upload a CSV, or import from a store.</p>
    <div className="actions">
      <button className="btn primary" type="button" disabled={busy} onClick={onSample}>Try synthetic sample</button>
      <Link className="btn" to="/integrations/shopify">Connect Shopify</Link>
      <Link className="btn" to="/integrations/wordpress">Connect WordPress</Link>
    </div>
    <form onSubmit={(event) => { event.preventDefault(); onUpload(new FormData(event.currentTarget)); }}>
      <label htmlFor="file" className="font-semibold">Upload transaction CSV</label>
      <div className="file-row"><input id="file" name="file" type="file" accept=".csv,text/csv" required disabled={busy} /><button className="btn" disabled={busy}>Train and score</button></div>
      <p className="hint">Required columns: customer_id, order_date, order_value. Use pseudonymous customer IDs.</p>
    </form>
    <Status feedback={feedback} />
  </section>;
}

function TrainingRun({ run }: { run: Run }) {
  return <section className="panel model-run result-enter">
    <h2>Training run</h2><p className="muted">{count(run.order_count)} orders from {run.first_order_date} to {run.as_of}.</p>
    <dl>
      <div><dt>Model</dt><dd>Calibrated logistic regression</dd></div>
      <div><dt>Training snapshot</dt><dd>{run.model_snapshots.train}</dd></div>
      <div><dt>Calibration snapshot</dt><dd>{run.model_snapshots.calibration}</dd></div>
      <div><dt>Test snapshot</dt><dd>{run.model_snapshots.test}</dd></div>
    </dl>
  </section>;
}

function CustomerTable({ run, busy }: { run?: Run; busy: boolean }) {
  const [filter, setFilter] = useState<Risk | "all">("all");
  const [scope, setScope] = useState<"all" | "flagged">("all");
  const [feedback, setFeedback] = useState<Feedback>();
  const [downloading, setDownloading] = useState(false);
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<{ customers: Customer[]; total: number; page_size: number }>();
  const [listError, setListError] = useState<string>();
  const rows = result?.customers ?? [];
  const start = result?.total ? (page - 1) * result.page_size + 1 : 0;
  const end = start ? start + rows.length - 1 : 0;
  const token = run?.run_token;

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    jsonPost<{ customers: Customer[]; total: number; page_size: number }>(
      `/check/flagged?page=${page}&risk=${filter}&scope=${scope}`,
      { headers: { "X-Churn-Run": token }, signal: controller.signal },
    ).then(setResult).catch(error => {
      if (!controller.signal.aborted) setListError(errorMessage(error));
    });
    return () => controller.abort();
  }, [token, page, filter, scope]);

  function changePage(next: number) {
    setResult(undefined);
    setListError(undefined);
    setPage(next);
  }

  async function download() {
    if (!run) return;
    setDownloading(true);
    setFeedback(undefined);
    try {
      const response = await post("/check/export", { headers: { "X-Churn-Run": run.run_token } });
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "churn-customers.csv";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      setFeedback({ kind: "error", text: errorMessage(error) });
    } finally {
      setDownloading(false);
    }
  }
  return <section className="panel table-panel">
    <div className="table-head">
      <div><h2>Customers</h2><p className="hint">{result ? `Showing ${start}–${end} of ${count(result.total)} ${scope === "all" ? "scored" : "flagged"} customers` : "Browse customer scores by risk band"}</p></div>
      <label>View <select value={scope} disabled={!run} onChange={event => { setScope(event.target.value as "all" | "flagged"); changePage(1); }}>
        <option value="all">All scored customers</option><option value="flagged">Flagged only</option>
      </select></label>
      <label>Show <select value={filter} disabled={!run} onChange={event => { setFilter(event.target.value as Risk | "all"); changePage(1); }}>
        <option value="all">All risk levels</option>{levels.map(({ key }) => <option key={key} value={key}>{key[0].toUpperCase() + key.slice(1)} risk</option>)}
      </select></label>
      <button type="button" className="btn" disabled={!run || busy || downloading} onClick={download}><Download size={15} aria-hidden="true" />{run ? `Download flagged CSV (${count(run.flagged_count)})` : "Download flagged customers"}</button>
    </div>
    {rows.length ? <div className="scroll result-enter"><table>
      <thead><tr>{["Customer ID", "90-day risk", "Risk band", "Flag reason", "Top model drivers", "Suggested action"].map(header => <th scope="col" key={header}>{header}</th>)}</tr></thead>
      <tbody>{rows.map(row => <tr key={row.customer_id}><td>{row.customer_id}</td><td className={`risk-text ${riskTier(row.churn_probability)}`}>{percent(row.churn_probability)}</td><td className={`risk-text capitalize ${riskTier(row.churn_probability)}`}>{riskTier(row.churn_probability)}</td><td>{row.status === "Below high-risk threshold" ? "Not flagged" : row.status}</td><td>{row.top_features.map(name => name.replaceAll("_", " ")).join(", ")}</td><td>{row.suggested_action}</td></tr>)}</tbody>
    </table></div> : <p className="empty">{listError ?? (result ? `No ${scope === "flagged" ? "flagged " : ""}customers in this risk band.` : run ? "Loading customers…" : "Load an order source to see scored customers.")}</p>}
    {result && result.total > result.page_size && <div className="table-head">
      <span className="hint">Page {page} of {Math.ceil(result.total / result.page_size)}</span>
      <div className="flex gap-2">
        <button type="button" className="btn" disabled={page === 1} onClick={() => changePage(page - 1)}>Previous page</button>
        <button type="button" className="btn" disabled={end >= result.total} onClick={() => changePage(page + 1)}>Next page</button>
      </div>
    </div>}
    {feedback && <div className="empty"><Status feedback={feedback} /></div>}
  </section>;
}

type PurchaseEntry = { id: number; date: string; amount: string };

function IndividualCheck({ run, sample, busy, onTrain }: {
  run?: Run; sample: boolean; busy: boolean; onTrain: () => void;
}) {
  const [asOf, setAsOf] = useState(run?.as_of ?? "");
  const [purchases, setPurchases] = useState<PurchaseEntry[]>([{ id: 0, date: "", amount: "" }]);
  const nextPurchaseId = useRef(1);
  const [gemini, setGemini] = useState(false);
  const [result, setResult] = useState<Individual>();
  const [feedback, setFeedback] = useState<Feedback>();
  const scoring = feedback?.kind === "loading";

  async function score(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!run) return;
    setResult(undefined);
    setFeedback({ kind: "loading", text: "Checking customer risk…" });
    try {
      const data = await jsonPost<Individual>("/check/customer", {
        headers: { "Content-Type": "application/json", "X-Churn-Run": run.run_token },
        body: JSON.stringify({ as_of: asOf, purchases: purchases.map(({ date, amount }) => ({ date, amount: Number(amount) })), explain_with_gemini: gemini }),
      });
      setResult(data);
      setFeedback({ kind: "success", text: `${percent(data.churn_probability)} predicted 90-day risk · ${data.status} · Last purchase ${data.days_since_purchase} days ago.` });
    } catch (error) {
      setFeedback({ kind: "error", text: errorMessage(error) });
    }
  }

  function fillExample() {
    const date = new Date(asOf + "T00:00:00Z");
    if (Number.isNaN(date.getTime())) return;
    date.setUTCDate(date.getUTCDate() - 45);
    setPurchases([{ id: nextPurchaseId.current++, date: date.toISOString().slice(0, 10), amount: "49.00" }]);
    setResult(undefined);
    setFeedback(undefined);
  }

  function updatePurchase(id: number, field: "date" | "amount", value: string) {
    setPurchases(rows => rows.map(row => row.id === id ? { ...row, [field]: value } : row));
    setResult(undefined);
    setFeedback(undefined);
  }

  return <section className="panel customer-check">
    <h2>Check one customer</h2>
    <p className="muted">Use purchase history to estimate 90-day churn risk. Enter amounts in the same currency as your training data.</p>
    {!run ? <div className="customer-ready">
      <CalendarDays size={21} aria-hidden="true" />
      <div><h3>Train a model first</h3><p className="hint">Upload orders, connect a store, or train on the synthetic sample to unlock this check.</p></div>
      <button type="button" className="btn primary" onClick={onTrain}>Go to training</button>
    </div> : <form onSubmit={score}>
      <fieldset disabled={busy || scoring} className="purchase-fields">
        <div className="purchase-heading">
          <div><h3>Purchases</h3><p className="hint">Enter one row for each known purchase.</p></div>
          {sample && <button type="button" className="btn" onClick={fillExample}>Fill synthetic customer example</button>}
        </div>
        <div className="purchase-list">
          {purchases.map(({ id, date, amount }, index) => <div className="purchase-row" key={id}>
            <label htmlFor={`purchase-date-${id}`}>Purchase date <span className="sr-only">{index + 1}</span>
              <input id={`purchase-date-${id}`} type="date" value={date} max={asOf || undefined} onChange={e => updatePurchase(id, "date", e.target.value)} required />
            </label>
            <label htmlFor={`purchase-amount-${id}`}>Order amount <span className="sr-only">{index + 1}</span>
              <input id={`purchase-amount-${id}`} type="number" min="0" step="any" inputMode="decimal" placeholder="0.00" value={amount} onChange={e => updatePurchase(id, "amount", e.target.value)} required />
            </label>
            <button type="button" className="btn remove-purchase" aria-label={`Remove purchase ${index + 1}`} title="Remove purchase"
              disabled={purchases.length === 1} onClick={() => {
                setPurchases(rows => rows.filter(row => row.id !== id));
                setResult(undefined);
                setFeedback(undefined);
              }}><Trash2 size={16} aria-hidden="true" /></button>
          </div>)}
        </div>
        <button type="button" className="btn add-purchase" disabled={purchases.length === 1000} onClick={() => {
          const id = nextPurchaseId.current++;
          setPurchases(rows => [...rows, { id, date: "", amount: "" }]);
          setResult(undefined);
          setFeedback(undefined);
        }}><Plus size={16} aria-hidden="true" />Add purchase</button>
        <div className="scoring-settings">
          <label htmlFor="check-date">Score as of<input id="check-date" type="date" value={asOf} onChange={e => { setAsOf(e.target.value); setResult(undefined); setFeedback(undefined); }} required /></label>
          <p className="hint">Defaults to the latest date in the training data.</p>
          <label className="gemini-option"><input type="checkbox" checked={gemini} onChange={e => setGemini(e.target.checked)} /> Explain with Gemini using derived purchase signals</label>
        </div>
        <button className="btn primary">Check churn risk</button>
      </fieldset>
    </form>}
    <Status feedback={feedback} />
    {result?.explanation && <div id="explanation" className="result-enter">
      <h3>{result.explanation.engine === "gemini" ? "Gemini explanation" : "Local explanation"}</h3>
      <p>{result.explanation.text}</p><p>{result.explanation.action}</p>
      <p className="hint">{result.explanation.source ? `Playbook: ${result.explanation.source}` : "No matching playbook."}</p>
      {result.explanation.note && <p className="hint">{result.explanation.note}</p>}
    </div>}
  </section>;
}

export function Check({ run, source, stage, setStage, busy, onSample, onUpload, feedback }: {
  run?: Run; source?: string; stage: number | null; setStage: (stage: number | null) => void;
  busy: boolean; onSample: () => void; onUpload: (form: FormData) => void; feedback?: Feedback;
}) {
  const show = (index: number) => stage === null || stage === index;
  return <div className="page-enter">
    <header className="top">
      <div><p className="eyebrow">Check</p><h1>Retention dashboard</h1><p className="subtitle">Identify customers at risk of going 90 days without another purchase.</p></div>
      <span className="source-label">{source ?? "No data loaded"}</span>
    </header>
    {stage !== null && <Walkthrough stage={stage} setStage={setStage} ready={!!run} />}
    {show(1) && <Metrics run={run} />}
    {(show(0) || show(1)) && <div className={`grid result-enter ${stage !== null ? "guided-grid" : ""}`}>
      {show(1) && <Distribution run={run} />}
      {show(0) && <Sources busy={busy} feedback={feedback} onSample={onSample} onUpload={onUpload} />}
    </div>}
    {show(1) && run && <TrainingRun run={run} />}
    <div hidden={!show(2)}><CustomerTable key={run?.run_token} run={run} busy={busy} /></div>
    <div hidden={!show(3)}><IndividualCheck key={run?.run_token} run={run} busy={busy} sample={source === "Synthetic sample"} onTrain={() => {
      if (stage !== null) setStage(0);
      requestAnimationFrame(() => document.getElementById("train-model")?.focus());
    }} /></div>
  </div>;
}
