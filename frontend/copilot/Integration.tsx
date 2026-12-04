import { useState } from "react";
import { Link } from "react-router-dom";
import { count, errorMessage, importHeaders, jsonPost } from "./api";
import type { Coverage, Feedback, Provider } from "./api";
import { Status } from "./Status";

const settings = {
  shopify: {
    title: "Shopify integration", name: "Shopify",
    description: "Import orders from a Shopify store you own. Results use masked customer IDs.",
    heading: "Set up your Shopify app",
    steps: [
      <>In the Shopify Dev Dashboard, create an app in the same organization as your store.</>,
      <>Release it with <code>read_orders</code> and <code>read_customers</code>. Request <code>read_all_orders</code> for historical orders.</>,
      <>Install the app on your store, then copy its Client ID and Client Secret from Settings.</>,
    ],
    docs: "https://shopify.dev/docs/apps/build/dev-dashboard/create-apps-using-dev-dashboard",
    env: "CHURN_SHOPIFY_SHOP=your-store.myshopify.com\nCHURN_SHOPIFY_CLIENT_ID=your_client_id\nCHURN_SHOPIFY_CLIENT_SECRET=your_client_secret",
    hint: "Shopify returns 60 days of orders by default. Training needs more than 270 days. Use a CSV export if older access is unavailable.",
  },
  woocommerce: {
    title: "WordPress integration", name: "WooCommerce",
    description: "Import WooCommerce orders from your WordPress site. Results use masked customer IDs.",
    heading: "Create a WooCommerce key",
    steps: [
      <>Open WooCommerce → Settings → Advanced → REST API.</>,
      <>Add a key for a user who can view orders and set permissions to <strong>Read</strong>.</>,
      <>Copy the Consumer Key and Consumer Secret and use your store's HTTPS URL.</>,
    ],
    docs: "https://woocommerce.com/document/woocommerce-rest-api/",
    env: "CHURN_WOO_URL=https://your-store.example\nCHURN_WOO_KEY=your_consumer_key\nCHURN_WOO_SECRET=your_consumer_secret",
    hint: "Imports include completed and processing orders linked to customers.",
  },
};

export function Integration({ provider, importing, onImport, feedback }: {
  provider: Provider; importing: boolean; onImport: () => void; feedback?: Feedback;
}) {
  const config = settings[provider];
  const [coverage, setCoverage] = useState<Coverage>();
  const [verification, setVerification] = useState<Feedback>();
  const verifying = verification?.kind === "loading";
  const busy = importing || verifying;

  async function verify() {
    setCoverage(undefined);
    setVerification({ kind: "loading", text: "Checking store order access…" });
    try {
      const data = await jsonPost<Coverage>(`/connect/${provider}/verify`, { headers: importHeaders });
      setCoverage(data);
      setVerification({ kind: "success", text: "Data access verified." });
    } catch (error) {
      setVerification({ kind: "error", text: errorMessage(error) });
    }
  }

  return <div className="integration page-enter">
    <header className="top">
      <div><p className="eyebrow">Integrations</p><h1>{config.title}</h1><p className="subtitle">{config.description}</p></div>
      <Link className="btn" to="/check">Back to Check</Link>
    </header>
    <div className="grid">
      <section className="panel">
        <h2>{config.heading}</h2>
        <ol className="my-4 list-decimal">{config.steps.map((step, index) => <li key={index}>{step}</li>)}</ol>
        <a href={config.docs} target="_blank" rel="noopener noreferrer">{config.name} setup guide ↗</a>
      </section>
      <section className="panel">
        <h2>Connect locally</h2><p>Add these settings to the root <code>.env</code> file and restart the server.</p>
        <pre className="my-3">{config.env}</pre><p className="hint">{config.hint}</p>
        <div className="actions">
          <button className="btn" type="button" disabled={busy} onClick={verify}>Verify data access</button>
          <button className="btn primary" type="button" disabled={busy} onClick={() => { setVerification(undefined); onImport(); }}>Import and score {config.name} orders</button>
        </div>
        <Status feedback={verification ?? feedback} />
        {coverage && <div className="result-enter mt-3 rounded-lg border border-emerald-100 bg-emerald-50/60 p-3 text-sm">
          <p><strong>{count(coverage.orders)} eligible orders</strong> for <strong>{count(coverage.customers)} customer IDs</strong>{coverage.first_order_date && ` from ${coverage.first_order_date} to ${coverage.last_order_date}`}.</p>
          <p className="hint">{(coverage.history_days ?? 0) <= 270 ? "Training needs more than 270 days of history." : "History length is sufficient. Training also checks customer counts and outcomes."}</p>
        </div>}
      </section>
    </div>
  </div>;
}
