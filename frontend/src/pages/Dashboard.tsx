import { useQuery } from '@tanstack/react-query';
import { Link, useSearchParams } from 'react-router-dom';
import { request } from '../api/client';
import { useSession } from '../session-context';

interface Overview { status: string; total_customers: number; churn_rate: number; at_risk_count: number; revenue_at_risk: number | null; clv_coverage: number; is_demo: boolean }
interface Model { status: string; churn_window_days: number; metrics?: Record<string, unknown>; error_details?: unknown }
export default function Dashboard() {
  const { storeId } = useSession();
  const [params] = useSearchParams();
  const importMatchesStore = params.get('store') === String(storeId);
  const job = useQuery({ queryKey: ['job', params.get('job')], queryFn: () => request<{ status: string; error: string | null }>(`/sync-jobs/${params.get('job')}`), enabled: importMatchesStore && !!params.get('job'), refetchInterval: query => ['completed', 'failed'].includes(query.state.data?.status ?? '') ? false : 3000 });
  const overview = useQuery({ queryKey: ['overview', storeId], queryFn: () => request<Overview>(`/stores/${storeId}/overview`), enabled: !!storeId, refetchInterval: 5000 });
  const model = useQuery({ queryKey: ['model', storeId], queryFn: () => request<Model>(`/stores/${storeId}/model`), enabled: !!storeId, refetchInterval: 5000 });
  if (!storeId) return <div><h1 className="text-2xl font-semibold mb-4">Welcome to Churn Copilot</h1><p className="text-slate-600">Upload transaction history to identify customers who may stop buying.</p><Link className="inline-block mt-5 bg-blue-600 text-white rounded px-4 py-2" to="/ingest">Upload a CSV</Link></div>;
  if (overview.isPending) return <p role="status">Loading your store…</p>;
  if (overview.error || model.error) return <p role="alert">{overview.error?.message ?? model.error?.message}</p>;
  const data = overview.data!;
  const modelName = model.data?.metrics?.model_type === 'logistic_regression' ? 'Logistic regression' : 'Historical model run';
  return <div className="space-y-6">
    {importMatchesStore && params.has('imported') && <p role="status" className="bg-blue-50 border border-blue-200 rounded p-4">Imported {params.get('imported')} orders; skipped {params.get('skipped')} invalid or duplicate rows. Training: {job.data?.status ?? 'checking…'}. {job.data?.error}</p>}
    {job.error && importMatchesStore && <p role="alert" className="text-red-700">{job.error.message}</p>}
    <div><h1 className="text-2xl font-semibold">Dashboard</h1><p className="text-slate-500 mt-1">{model.data?.churn_window_days ?? '—'} day purchase inactivity horizon{data.is_demo ? ' · Demo data' : ''}</p></div>
    {data.status !== 'active' ? <div className="bg-white border rounded-lg p-6"><p>No active predictions yet. Training status refreshes automatically.</p>{model.data?.status === 'error' && <div role="alert" className="mt-3 text-amber-800"><p>Training needs more usable history or examples of both outcomes.</p><pre className="whitespace-pre-wrap text-sm mt-2">{JSON.stringify(model.data.error_details, null, 2)}</pre></div>}</div> : <>
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <Kpi label="Scored customers" value={data.total_customers.toLocaleString()} />
        <Kpi label="High risk (≥70%)" value={data.at_risk_count.toLocaleString()} />
        <Kpi label="Observed holdout churn" value={`${(data.churn_rate * 100).toFixed(1)}%`} />
        <Kpi label="Estimated value at risk*" value={data.revenue_at_risk?.toLocaleString(undefined, { maximumFractionDigits: 0 }) ?? 'Unavailable'} />
      </div>
      <p className="text-sm text-slate-500">*Estimated CLV × churn probability, in the source data’s currency. Value estimates cover {((data.clv_coverage ?? 0) * 100).toFixed(0)}% of scored customers. This is a prioritization estimate, not measured lost revenue.</p>
      <Link to="/customers" className="text-blue-700">Review scored customers →</Link>
    </>}
    {!!model.data?.metrics?.scoring_as_of && <p className="text-sm text-slate-600">Scores are based on data through {String(model.data.metrics.scoring_as_of).slice(0, 10)}. Upload recent orders before using historical scores for outreach.</p>}
    {model.data?.metrics && <div className="bg-white border rounded-lg p-5"><h2 className="font-semibold mb-3">Model evaluation · {modelName}</h2><div className="flex gap-8 flex-wrap">{['roc_auc', 'pr_auc', 'brier_score', 'precision_top10', 'recall_top10'].map(key => <div key={key}><p className="text-sm text-slate-500">{key.replaceAll('_', ' ')}</p><p className="font-semibold">{typeof model.data?.metrics?.[key] === 'number' ? (model.data.metrics[key] as number).toFixed(3) : '—'}</p></div>)}</div><p className="mt-3 text-sm text-slate-500">{String(model.data.metrics.evaluation ?? 'Evaluation protocol not recorded for this run')}</p></div>}
  </div>;
}
function Kpi({ label, value }: { label: string; value: string }) { return <div className="bg-white rounded-lg p-5 border border-slate-200"><p className="text-sm text-slate-500">{label}</p><p className="mt-1 text-2xl font-semibold">{value}</p></div>; }
