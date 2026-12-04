import { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { ArrowUpRight, BarChart3, LayoutDashboard, ShoppingBag, Store } from "lucide-react";
import { Check } from "./Check";
import { Integration } from "./Integration";
import { Overview } from "./Overview";
import { count, errorMessage, importHeaders, jsonPost } from "./api";
import type { Feedback, Provider, Run } from "./api";

function Sidebar() {
  return <aside className="sidebar">
    <Link className="brand" to="/">
      <span className="mark"><ArrowUpRight size={20} aria-hidden="true" /></span>
      <span>Churn Copilot<small>Retention workspace</small></span>
    </Link>
    <nav className="nav" aria-label="Workspace">
      <div className="nav-group">
        <span className="nav-heading">Workspace</span>
        <NavLink end to="/"><LayoutDashboard size={17} aria-hidden="true" />Overview</NavLink>
        <NavLink to="/check"><BarChart3 size={17} aria-hidden="true" />Check</NavLink>
      </div>
      <div className="nav-group">
        <span className="nav-heading">Integrations</span>
        <NavLink to="/integrations/shopify"><ShoppingBag size={17} aria-hidden="true" />Shopify</NavLink>
        <NavLink to="/integrations/wordpress"><Store size={17} aria-hidden="true" />WordPress</NavLink>
      </div>
    </nav>
    <div className="sidebar-footer"><span className="online-dot" aria-hidden="true" />Local workspace</div>
  </aside>;
}

export function App() {
  const location = useLocation();
  const navigate = useNavigate();
  const [run, setRun] = useState<Run>();
  const [source, setSource] = useState<string>();
  const [stage, setStage] = useState<number | null>(null);
  const [pending, setPending] = useState<string>();
  const [feedback, setFeedback] = useState<Record<string, Feedback | undefined>>({});
  const isCheck = location.pathname === "/check";
  const provider: Provider | undefined = location.pathname === "/integrations/shopify" ? "shopify"
    : location.pathname === "/integrations/wordpress" ? "woocommerce" : undefined;

  useEffect(() => { window.scrollTo(0, 0); }, [location.pathname]);

  async function train(path: string, label: string, body?: FormData) {
    const isStore = path.startsWith("/connect/");
    const destination = isStore ? path : "check";
    setPending(path);
    setFeedback(previous => ({ ...previous, [destination]: { kind: "loading", text: "Loading orders and training logistic regression…" } }));
    try {
      const data = await jsonPost<Run>(path, { body, headers: isStore ? importHeaders : undefined });
      setRun(data);
      setSource(label);
      const result: Feedback = {
        kind: "success",
        text: data.skipped ? `Scoring complete. ${count(data.skipped)} rows skipped.` : "Scoring complete.",
      };
      setFeedback(previous => ({ ...previous, [destination]: result, check: result }));
      if (isStore) navigate("/check");
    } catch (error) {
      setFeedback(previous => ({ ...previous, [destination]: { kind: "error", text: errorMessage(error) } }));
    } finally {
      setPending(undefined);
    }
  }

  return <div className="shell">
    <Sidebar />
    <main className="main">
      <div hidden={!isCheck}>
        <Check run={run} source={source} stage={stage} setStage={setStage} busy={!!pending} feedback={feedback.check}
          onSample={() => void train("/sample", "Synthetic sample")}
          onUpload={form => void train("/score", "CSV upload", form)} />
      </div>
      {provider && <Integration key={provider} provider={provider} importing={!!pending}
        feedback={feedback[`/connect/${provider}`]}
        onImport={() => void train(`/connect/${provider}`, provider === "shopify" ? "Shopify" : "WooCommerce")} />}
      {!provider && !isCheck && <Overview onWalkthrough={() => { setStage(0); navigate("/check"); }} />}
    </main>
  </div>;
}
