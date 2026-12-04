import { useQuery } from '@tanstack/react-query';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { request } from '../api/client';
import { useSession } from '../session-context';

interface Detail { customer_id: string; orders: { order_id: string; date: string; value: number; discount: number }[]; prediction: { churn_probability: number; top_features: string[]; recommendation: string; is_holdout: boolean } | null }
export default function CustomerDetail() {
  const { id } = useParams(); const { storeId } = useSession(); const [params] = useSearchParams();
  const targetStore = params.get('store') ?? storeId;
  const result = useQuery({ queryKey: ['customer', targetStore, id], queryFn: () => request<Detail>(`/stores/${targetStore}/customers/${encodeURIComponent(id!)}`), enabled: !!targetStore && !!id });
  if (!targetStore) return <Link to="/ingest">Upload customer history first</Link>;
  if (result.isPending) return <p role="status">Loading customer…</p>;
  if (result.error) return <p role="alert">{result.error.message}</p>;
  const customer = result.data!;
  return <div className="space-y-5"><Link className="text-blue-700" to="/customers">← Customers</Link><h1 className="text-2xl font-semibold">Customer {customer.customer_id}</h1>
    {customer.prediction ? <div className="bg-white rounded border p-5 space-y-3"><p className="text-xl">{(customer.prediction.churn_probability * 100).toFixed(1)}% churn risk</p><p>Top model drivers: {customer.prediction.top_features.join(', ') || 'Unavailable'}</p><p>Suggested action: {customer.prediction.recommendation?.replaceAll('_', ' ') ?? 'None'}</p>{customer.prediction.is_holdout && <p className="text-amber-800">Control group: exclude this customer from retention campaigns to measure intervention impact.</p>}<p className="text-sm text-slate-500">Drivers describe model associations. They do not prove why a customer stopped buying.</p></div> : <p>No prediction available yet.</p>}
    <h2 className="font-semibold">Order history</h2><div className="bg-white border rounded overflow-auto"><table className="w-full text-left text-sm"><thead><tr>{['Order', 'Date', 'Value', 'Discount'].map(h => <th className="p-3" key={h}>{h}</th>)}</tr></thead><tbody>{customer.orders.map(o => <tr className="border-t" key={o.order_id}><td className="p-3">{o.order_id}</td><td className="p-3">{new Date(o.date).toLocaleDateString()}</td><td className="p-3">{o.value.toFixed(2)}</td><td className="p-3">{o.discount.toFixed(2)}</td></tr>)}</tbody></table></div>
  </div>;
}
