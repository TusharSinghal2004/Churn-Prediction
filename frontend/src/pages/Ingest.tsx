import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { request } from '../api/client';
import { useSession } from '../session-context';

const fields = ['order_id', 'customer_id', 'order_date', 'order_value', 'discount_amount'];
export default function Ingest() {
  const [file, setFile] = useState<File | null>(null);
  const [columns, setColumns] = useState<string[]>([]);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const { selectStore } = useSession();
  const queryClient = useQueryClient(); const navigate = useNavigate();
  async function inspect(selected?: File) {
    setFile(null); setColumns([]); setError('');
    if (!selected) return;
    if (selected.size > 5 * 1024 * 1024) { setError('Choose a CSV smaller than 5 MB.'); return; }
    setBusy(true);
    try {
      const form = new FormData(); form.set('file', selected);
      const result = await request<{ columns: string[] }>('/get-columns', { method: 'POST', body: form });
      setColumns(result.columns); setFile(selected);
      setMapping(Object.fromEntries(fields.map(key => [key, result.columns.includes(key) ? key : ''])));
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not inspect CSV'); }
    finally { setBusy(false); }
  }
  async function upload() {
    if (!file) return;
    setBusy(true); setError('');
    try {
      const form = new FormData(); form.set('file', file);
      form.set('column_mapping', JSON.stringify(Object.fromEntries(Object.entries(mapping).filter(([, value]) => value))));
      const result = await request<{ store_id: number; sync_job_id: number; inserted_orders: number; skipped_rows: number }>('/map-and-train', { method: 'POST', body: form });
      await queryClient.invalidateQueries(); selectStore(result.store_id);
      navigate(`/?store=${result.store_id}&job=${result.sync_job_id}&imported=${result.inserted_orders}&skipped=${result.skipped_rows}`);
    } catch (e) { setError(e instanceof Error ? e.message : 'Upload failed'); }
    finally { setBusy(false); }
  }
  return <div className="max-w-2xl space-y-5"><h1 className="text-2xl font-semibold">Import transaction history</h1>
    <p className="text-slate-600">Choose a CSV, match the columns, and train your store’s churn model. Use pseudonymous customer IDs; names, emails, and addresses are unnecessary.</p>
    <div className="bg-white border rounded-lg p-6 space-y-5"><label className="block font-medium">Transaction CSV<input aria-label="Transaction CSV" type="file" accept=".csv,text/csv" disabled={busy} onChange={e => inspect(e.target.files?.[0])} className="block mt-3 text-sm" /></label>
      <p className="text-sm text-slate-500">Up to 5 MB and 50,000 rows. Include several purchase cycles, enough history for three complete churn windows, and customers who return as well as customers who stop purchasing. Duplicate order IDs are skipped.</p>
      {columns.length > 0 && <div className="space-y-3">{fields.map(key => <label key={key} className="grid grid-cols-2 items-center gap-4"><span>{key.replaceAll('_', ' ')}{key === 'discount_amount' ? ' (optional)' : ' *'}</span><select aria-label={key} value={mapping[key] ?? ''} onChange={e => setMapping({ ...mapping, [key]: e.target.value })} className="border rounded p-2"><option value="">Choose a column</option>{columns.map(c => <option key={c} value={c}>{c}</option>)}</select></label>)}</div>}
      {error && <p role="alert" className="text-red-700">{error}</p>}
      <button onClick={upload} disabled={busy || !file || fields.slice(0, 4).some(k => !mapping[k])} className="bg-blue-600 text-white rounded px-4 py-2 disabled:opacity-40">{busy ? 'Processing…' : 'Import and train'}</button>
    </div>
    <p className="text-sm text-slate-500">Only mapped transaction fields are stored. Training runs in the background; its status appears on the dashboard. Uploaded values must use one currency.</p>
  </div>;
}
