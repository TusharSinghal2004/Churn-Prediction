import { Link } from "react-router-dom";

export function Overview({ onWalkthrough }: { onWalkthrough: () => void }) {
  return <div className="page-enter">

<header className="overview-heading"><p className="eyebrow">Overview</p><h1>Customer retention</h1><p className="subtitle">A workspace for turning purchase history into churn insights.</p></header>
<section className="hero" aria-labelledby="hero-title">
<div className="hero-copy">
<h2 id="hero-title">See who’s at risk<br className="wide-only" /> of drifting away.</h2>
<p>Use your order history to estimate who may go 90 days without another purchase and decide which customers to follow up with.</p>
<div className="actions"><Link className="btn primary" to="/check">Open Check <span aria-hidden="true">→</span></Link><button className="btn" onClick={onWalkthrough} type="button">Start guided walkthrough</button></div>
</div>
<div className="hero-preview">
<div className="preview-head"><span>Customer risk review</span><span className="preview-tag">Example</span></div>
<div className="preview-caption">90-day purchase inactivity</div>
<div className="preview-bars" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
<div className="preview-row"><span><i className="dot risk-high"></i>High predicted risk</span><strong>Review outreach</strong></div>
<div className="preview-row"><span><i className="dot risk-medium"></i>Overdue to reorder</span><strong>Check buying cadence</strong></div>
</div>
</section>
<section className="overview-section" aria-labelledby="outputs-title">
<h2 id="outputs-title">What you can see</h2>
<div className="output-grid">
<article className="panel output-card"><span className="card-icon" aria-hidden="true">↗</span><h3>Customer risk</h3><p>Rank customers by estimated churn risk and see which purchase patterns influenced each score.</p></article>
<article className="panel output-card"><span className="card-icon" aria-hidden="true">▤</span><h3>Model performance</h3><p>Review the risk distribution and see how the model ranked customers on a later test period.</p></article>
<article className="panel output-card"><span className="card-icon" aria-hidden="true">✓</span><h3>Retention actions</h3><p>Review suggested follow-ups, download flagged customers, or check a single customer’s risk.</p></article>
</div>
</section>
<section className="overview-section" aria-labelledby="inputs-title"><h2 id="inputs-title">Bring your order history</h2>
<div className="input-grid">
<Link className="source-link" to="/check"><span className="card-icon" aria-hidden="true">▥</span><span><strong>Transaction CSV</strong><small>Upload your order history</small></span><span className="link-arrow" aria-hidden="true">→</span></Link>
<Link className="source-link" to="/integrations/shopify"><span className="card-icon shopify-icon" aria-hidden="true">S</span><span><strong>Shopify</strong><small>Verify and import store orders</small></span><span className="link-arrow" aria-hidden="true">→</span></Link>
<Link className="source-link" to="/integrations/wordpress"><span className="card-icon woo-icon" aria-hidden="true">W</span><span><strong>WooCommerce</strong><small>Connect a WordPress store</small></span><span className="link-arrow" aria-hidden="true">→</span></Link>
</div></section>
  </div>;
}
