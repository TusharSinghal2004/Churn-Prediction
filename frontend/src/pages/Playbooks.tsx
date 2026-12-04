import { useQuery } from '@tanstack/react-query';
import { request } from '../api/client';
export default function Playbooks() {
  const result = useQuery({ queryKey: ['playbooks'], queryFn: () => request<{ playbooks: { name: string; content: string }[] }>('/playbooks') });
  return <div className="space-y-5 max-w-4xl"><h1 className="text-2xl font-semibold">Retention playbooks</h1><p className="text-slate-600">Review the proposed action before contacting a customer. Outcome estimates in these guides are hypotheses to test against your control group.</p>{result.isPending && <p role="status">Loading playbooks…</p>}{result.error && <p role="alert">{result.error.message}</p>}{result.data?.playbooks.map(p => <details key={p.name} className="bg-white border rounded-lg p-5"><summary className="font-semibold capitalize cursor-pointer">{p.name}</summary><pre className="mt-4 text-sm whitespace-pre-wrap font-sans text-slate-600">{p.content}</pre></details>)}</div>;
}
