export const BASE_URL = '/api/v1';

async function fetchWithAuth(url, options = {}) {
  const token = localStorage.getItem('token');
  const headers = {
    ...options.headers,
    'Authorization': `Bearer ${token}`
  };
  
  const res = await fetch(`${url.startsWith('http') ? '' : BASE_URL}${url}`, { ...options, headers });
  
  if (res.status === 401) {
    localStorage.removeItem('token');
    window.location.href = '/login';
    throw new Error('Unauthorized');
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw data;
  }
  
  return res.json();
}

export const api = {
  getStores: () => fetchWithAuth('/stores'),
  getStore: (id) => fetchWithAuth(`/stores/${id}`),
  getOverview: (id) => fetchWithAuth(`/stores/${id}/overview`),
  getCustomers: (id, params) => {
    const qs = new URLSearchParams();
    if (params.page) qs.append('page', params.page);
    if (params.sort) qs.append('sort', params.sort);
    if (params.min_probability) qs.append('min_probability', params.min_probability);
    if (params.segment) qs.append('segment', params.segment);
    if (params.action) qs.append('action', params.action);
    return fetchWithAuth(`/stores/${id}/customers?${qs.toString()}`);
  },
  getCustomerDetail: (id, customerId) => fetchWithAuth(`/stores/${id}/customers/${customerId}`),
  getCohorts: (id) => fetchWithAuth(`/stores/${id}/cohorts`),
  getSegments: (id) => fetchWithAuth(`/stores/${id}/segments`),
  getModelHealth: (id) => fetchWithAuth(`/stores/${id}/model`),
  patchSettings: (id, data) => fetchWithAuth(`/stores/${id}/settings`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  }),
  triggerSync: (id) => fetchWithAuth(`/stores/${id}/sync`, { method: 'POST' }),
  getSyncJob: (jobId) => fetchWithAuth(`/sync-jobs/${jobId}`),
  createDemo: () => fetchWithAuth('/demo/create', { method: 'POST' }),
  getExportUrl: (id, filters = {}) => {
    const qs = new URLSearchParams();
    if (filters.min_probability) qs.append('min_probability', filters.min_probability);
    if (filters.segment) qs.append('segment', filters.segment);
    if (filters.action) qs.append('action', filters.action);
    return `${BASE_URL}/stores/${id}/customers/export.csv?${qs.toString()}`;
  }
};
