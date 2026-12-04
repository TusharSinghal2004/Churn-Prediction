import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { request } from '../api/client';
import { getAccessToken } from '../api/token';
import { useSession } from '../session-context';

interface Prediction { customer_id: string; churn_probability: number; predicted_clv: number | null; recommendation: string }
export default function Customers() {
  const { storeId } = useSession();
  const [page, setPage] = useState(1);
  const [highOnly, setHighOnly] = useState(false);
  const [exportError, setExportError] = useState('');
  const result = useQuery({ queryKey: ['customers', storeId, page, highOnly], queryFn: () => request<{ customers: Prediction[]; total?: number }>(`/stores/${storeId}/customers?page=${page}&page_size=25${highOnly ? '&min_probability=0.7' : ''}`), enabled: !!storeId });
  async function download() {
    try {
      setExportError('');
      const res = await fetch(`/api/v1/stores/${storeId}/customers/export.csv${highOnly ? '?min_probability=0.7' : ''}`, { headers: { Authorization: `Bearer ${getAccessToken()}` } });
      if (!res.ok) throw new Error('Export failed. Check that predictions are available.');
      const url = URL.createObjectURL(await res.blob());
      const link = document.createElement('a'); link.href = url; link.download = 'retention-customers.csv'; link.click(); URL.revokeObjectURL(url);
    } catch (e) { setExportError(e instanceof Error ? e.message : 'Export failed'); }
  }
  if (!storeId) return <p><Link className="text-blue-700" to="/ingest">Upload a CSV</Link> to see customers.</p>;
  return <div className="space-y-5"><h1 className="text-2xl font-semibold">Customers</h1>
    <div className="flex justify-between"><label><input type="checkbox" checked={highOnly} onChange={e => { setHighOnly(e.target.checked); setPage(1); }} /> High risk only</label><button onClick={download} className="text-blue-700">Export CSV (excludes holdout)</button></div>
    {(result.error || exportError) && <p role="alert" className="text-red-700">{result.error?.message ?? exportError}</p>}
    {result.isPending ? <p role="status">Loading customers…</p> : <div className="overflow-x-auto bg-white border rounded-lg"><table className="w-full text-sm text-left"><thead className="bg-slate-100"><tr>{['Customer', 'Churn risk', 'Estimated CLV', 'Suggested action'].map(h => <th key={h} className="p-4">{h}</th>)}</tr></thead><tbody>{result.data?.customers.map(c => <tr key={c.customer_id} className="border-t"><td className="p-4"><Link className="text-blue-700 underline" to={`/customers/${encodeURIComponent(c.customer_id)}?store=${storeId}`}>{c.customer_id}</Link></td><td className="p-4">{(c.churn_probability * 100).toFixed(1)}%</td><td className="p-4">{c.predicted_clv?.toFixed(2) ?? '—'}</td><td className="p-4">{c.recommendation?.replaceAll('_', ' ') ?? '—'}</td></tr>)}</tbody></table>{!result.data?.customers.length && <p className="p-6 text-slate-500">No predictions match. Check training status on the dashboard.</p>}</div>}
    <div className="flex gap-4 items-center"><button disabled={page === 1} onClick={() => setPage(page - 1)} className="disabled:opacity-40">Previous</button><span>Page {page}</span><button disabled={page * 25 >= (result.data?.total ?? 0)} onClick={() => setPage(page + 1)} className="disabled:opacity-40">Next</button></div>
  </div>;
}
