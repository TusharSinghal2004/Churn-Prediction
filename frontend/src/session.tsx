import { useState } from 'react';
import type { ReactNode, FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { request } from './api/client';
import { setAccessToken } from './api/token';
import { SessionContext } from './session-context';
import type { Store } from './session-context';

export default function SessionProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [token, setToken] = useState('');
  const [selected, setSelected] = useState<number | null>(null);
  const [register, setRegister] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const stores = useQuery({ queryKey: ['stores'], queryFn: () => request<Store[]>('/stores'), enabled: !!token });
  const storeId = stores.data?.some(s => s.id === selected) ? selected : stores.data?.[0]?.id ?? null;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError('');
    const data = new FormData(event.currentTarget);
    try {
      const email = String(data.get('email'));
      const password = String(data.get('password'));
      const result = register
        ? await request<{ access_token: string }>('/auth/register', { method: 'POST', body: JSON.stringify({ email, password, tenant_name: data.get('tenant') }), headers: { 'Content-Type': 'application/json' } })
        : await request<{ access_token: string }>('/auth/login', { method: 'POST', body: new URLSearchParams({ username: email, password }) });
      // Keep the bearer token in memory; signing out or reloading removes it.
      setAccessToken(result.access_token); setToken(result.access_token);
      queryClient.clear();
    } catch (e) { setError(e instanceof Error ? e.message : 'Sign in failed'); }
    finally { setBusy(false); }
  }

  if (!token) return <div className="min-h-screen grid place-items-center p-6"><form onSubmit={submit} className="bg-white rounded-xl border border-slate-200 p-8 space-y-5 w-full max-w-md">
    <div><h1 className="text-2xl font-semibold">Churn Copilot</h1><p className="text-slate-500 mt-2">{register ? 'Create your workspace' : 'Sign in to your workspace'}</p></div>
    <label className="block">Email<input className="block border rounded p-2 w-full mt-1" name="email" type="email" autoComplete="username" required /></label>
    <label className="block">Password<input className="block border rounded p-2 w-full mt-1" name="password" type="password" autoComplete={register ? 'new-password' : 'current-password'} minLength={register ? 12 : 1} required /></label>
    {register && <label className="block">Workspace name<input className="block border rounded p-2 w-full mt-1" name="tenant" required maxLength={100} /></label>}
    {error && <p role="alert" className="text-red-700">{error}</p>}
    <button disabled={busy} className="bg-blue-600 text-white rounded px-4 py-2 disabled:opacity-50">{busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'}</button>
    <button type="button" onClick={() => { setRegister(!register); setError(''); }} className="block text-blue-700">{register ? 'Already have an account? Sign in' : 'Create an account'}</button>
  </form></div>;

  return <SessionContext.Provider value={{ storeId, selectStore: setSelected, stores: stores.data ?? [] }}>
    <div className="border-b bg-white px-6 py-3 flex justify-between items-center gap-4">
      <label>Store <select aria-label="Store" value={storeId ?? ''} onChange={e => setSelected(Number(e.target.value))} className="border rounded px-2 py-1 ml-2">
        {!stores.data?.length && <option value="">Upload a CSV to get started</option>}
        {stores.data?.map(s => <option key={s.id} value={s.id}>{s.shop_domain}{s.is_demo ? ' (demo)' : ''}</option>)}
      </select></label>
      <button onClick={() => { setAccessToken(''); setToken(''); setSelected(null); setRegister(false); setError(''); queryClient.clear(); }} className="text-sm text-slate-600">Sign out</button>
    </div>
    {stores.error && <p role="alert" className="p-4 text-red-700">{stores.error.message} <button onClick={() => stores.refetch()}>Retry</button></p>}
    {children}
  </SessionContext.Provider>;
}
