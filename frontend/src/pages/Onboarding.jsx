import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import { Button, Card, CardHeader, CardTitle, CardContent, Toast, Skeleton } from '../components/ui';

export function Onboarding() {
  const navigate = useNavigate();
  const [view, setView] = useState('select'); // select, shopify, csv, sync
  const [shopDomain, setShopDomain] = useState('');
  const [csvFile, setCsvFile] = useState(null);
  const [csvColumns, setCsvColumns] = useState([]);
  const [mapping, setMapping] = useState({ order_id: '', customer_id: '', order_date: '', order_value: '', discount_amount: '' });
  const [syncJobId, setSyncJobId] = useState(null);
  const [storeId, setStoreId] = useState(null);
  const [syncStatus, setSyncStatus] = useState(null);

  useEffect(() => {
    // If we land here, check if user already has stores
    api.getStores().then(data => {
      if (data.length > 0 && view === 'select') {
        navigate(`/stores/${data[0].id}/overview`, { replace: true });
      }
    });
  }, [navigate, view]);

  useEffect(() => {
    if (!syncJobId) return;
    const interval = setInterval(async () => {
      try {
        const data = await api.getSyncJob(syncJobId);
        setSyncStatus(data);
        if (data.status === 'completed') {
          clearInterval(interval);
          setTimeout(() => navigate(`/stores/${storeId}/overview`), 1000);
        } else if (data.status === 'failed') {
          clearInterval(interval);
        }
      } catch (e) {
        console.error(e);
      }
    }, 2000);
    return () => clearInterval(interval);
  }, [syncJobId, storeId, navigate]);

  const connectShopify = async () => {
    try {
      const res = await fetch(`http://localhost:8000/integrations/shopify/install?shop=${shopDomain}`, {
        headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` }
      });
      if (!res.ok) throw new Error("Failed to get auth url");
      const data = await res.json();
      window.location.href = data.auth_url;
    } catch (e) {
      alert(e.message);
    }
  };

  const createDemo = async () => {
    try {
      const data = await api.createDemo();
      navigate(`/stores/${data.store_id}/overview`);
    } catch (e) {
      alert(e.message);
    }
  };

  const handleCsvUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    setCsvFile(file);
    const formData = new FormData();
    formData.append('file', file);
    try {
      const res = await fetch('http://localhost:8000/api/v1/get-columns', {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` },
        body: formData
      });
      if (!res.ok) throw new Error("Failed to parse CSV");
      const data = await res.json();
      setCsvColumns(data.columns);
      setView('csv_map');
    } catch (err) {
      alert(err.message);
    }
  };

  const submitCsvMapping = async () => {
    if (!mapping.order_id || !mapping.customer_id || !mapping.order_date || !mapping.order_value) {
      alert("Please map all required fields");
      return;
    }
    const formData = new FormData();
    formData.append('file', csvFile);
    formData.append('column_mapping', JSON.stringify(mapping));
    try {
      const res = await fetch('http://localhost:8000/api/v1/map-and-train', {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` },
        body: formData
      });
      if (!res.ok) {
         const err = await res.json();
         throw new Error(err.detail || "Failed to process CSV");
      }
      const data = await res.json();
      setStoreId(data.store_id);
      setSyncJobId(data.sync_job_id);
      setView('sync');
    } catch (err) {
      alert(err.message);
    }
  };

  if (view === 'sync') {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
        <Card className="w-full max-w-md p-8 text-center">
          <h2 className="text-2xl font-bold mb-4">Processing Data</h2>
          <p className="text-slate-600 mb-6">
            {syncStatus?.status === 'failed' ? 'Processing failed.' : 
             syncStatus?.status === 'completed' ? 'Processing complete! Redirecting...' : 
             'Building features and training your model...'}
          </p>
          {syncStatus?.status === 'failed' && (
            <div className="text-red-600 mb-4 bg-red-50 p-3 rounded">
              Error: {syncStatus.error || "Unknown error"}
            </div>
          )}
          {syncStatus?.status !== 'failed' && syncStatus?.status !== 'completed' && (
             <Skeleton className="h-4 w-full rounded-full" />
          )}
          {syncStatus?.status === 'failed' && (
            <Button onClick={() => setView('select')} variant="outline">Try Again</Button>
          )}
        </Card>
      </div>
    );
  }

  if (view === 'csv_map') {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
        <Card className="w-full max-w-xl p-8">
          <h2 className="text-2xl font-bold mb-2">Map Your Columns</h2>
          <p className="text-slate-600 mb-6">Select the columns from your CSV that correspond to our required fields.</p>
          
          <div className="space-y-4 mb-8">
            {['order_id', 'customer_id', 'order_date', 'order_value', 'discount_amount'].map(field => (
              <div key={field} className="flex justify-between items-center bg-slate-50 p-3 rounded border">
                <span className="font-medium capitalize">{field.replace('_', ' ')} {field !== 'discount_amount' && <span className="text-red-500">*</span>}</span>
                <select 
                  className="p-2 border rounded bg-white w-64"
                  value={mapping[field]}
                  onChange={e => setMapping(m => ({...m, [field]: e.target.value}))}
                >
                  <option value="">Select column...</option>
                  {csvColumns.map(c => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
            ))}
          </div>

          <div className="flex justify-between">
            <Button variant="ghost" onClick={() => setView('select')}>Cancel</Button>
            <Button onClick={submitCsvMapping}>Process Data</Button>
          </div>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <Card className="max-w-md w-full p-8 text-center">
        <h2 className="text-2xl font-bold mb-2">Connect Your Store</h2>
        <p className="text-slate-600 mb-8">Choose a data source to begin.</p>
        
        <div className="space-y-4">
          <Button onClick={createDemo} className="w-full bg-slate-800 hover:bg-slate-900" size="lg">
            Create Demo Store
          </Button>
          
          <div className="relative flex py-4 items-center">
             <div className="flex-grow border-t border-slate-200"></div>
             <span className="flex-shrink-0 mx-4 text-slate-400 text-sm font-semibold uppercase tracking-wider">OR</span>
             <div className="flex-grow border-t border-slate-200"></div>
          </div>

          {view === 'shopify' ? (
            <div className="bg-slate-50 p-4 rounded border text-left">
              <label className="block text-sm font-medium mb-1">Shopify Domain</label>
              <input type="text" placeholder="mystore.myshopify.com" value={shopDomain} onChange={e => setShopDomain(e.target.value)} className="w-full p-2 border rounded mb-3" />
              <div className="flex gap-2">
                <Button className="flex-1" onClick={connectShopify}>Connect</Button>
                <Button variant="ghost" onClick={() => setView('select')}>Cancel</Button>
              </div>
            </div>
          ) : (
            <Button variant="outline" className="w-full" size="lg" onClick={() => setView('shopify')}>
              Connect Shopify
            </Button>
          )}

          <div className="bg-slate-50 border border-dashed border-slate-300 rounded p-4 relative hover:bg-slate-100 transition-colors">
            <input type="file" accept=".csv" onChange={handleCsvUpload} className="absolute inset-0 w-full h-full opacity-0 cursor-pointer" />
            <p className="font-medium text-slate-700">Upload CSV file</p>
            <p className="text-sm text-slate-500">Must include order IDs, customer IDs, and dates</p>
          </div>
        </div>
      </Card>
    </div>
  );
}
