import React, { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useParams, Link, Outlet, useNavigate, useLocation } from 'react-router-dom';
import { api } from './api';

export function DashboardShell() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const queryClient = useQueryClient();
  
  const { data: store, isLoading, error } = useQuery({
    queryKey: ['store', id],
    queryFn: () => api.getStore(id)
  });

  const [isSyncing, setIsSyncing] = useState(false);

  const syncMut = useMutation({
    mutationFn: () => api.triggerSync(id),
    onSuccess: () => { setIsSyncing(true); alert('Sync started (mock polling active)'); }
  });

  if (isLoading) return <div className="p-8">Loading...</div>;
  if (error || !store) return <div className="p-8 text-risk-high">Store not found</div>;

  const isReauth = store.status === 'error'; 
  const isDisconnected = store.status === 'disconnected';
  const isCSV = store.platform === 'csv';

  const navItems = [
    { name: 'Overview', path: `/stores/${id}/overview`, id: 'overview' },
    { name: 'Customers', path: `/stores/${id}/customers`, id: 'customers' },
    { name: 'Segments', path: `/stores/${id}/segments`, id: 'segments' },
    { name: 'Cohorts', path: `/stores/${id}/cohorts`, id: 'cohorts' },
    { name: 'Model health', path: `/stores/${id}/model`, id: 'model' },
  ];

  const currentNav = navItems.find(n => location.pathname === n.path)?.name || 'Settings';

  return (
    <div className="grid grid-cols-1 md:grid-cols-[232px_1fr] min-h-screen">
      {/* Sidebar */}
      <aside className="bg-ink text-[#C9D3DC] p-[20px_14px] flex flex-col gap-[6px] md:sticky md:top-0 md:h-screen">
        <div className="flex items-center gap-[10px] text-white font-[800] text-[17px] px-[8px] pb-[16px]">
          <i className="w-[26px] h-[26px] rounded-[8px] bg-accent flex items-center justify-center font-normal text-[13px]">R</i>
          Retain
        </div>
        <div className="bg-[rgba(255,255,255,.07)] rounded-md p-[10px_12px] mb-[12px] text-[13px]">
          <b className="block text-white font-[600]">Lumen Tea Co.</b>
          <span className="text-[12px] text-[#9FB0BE] truncate block">{store.shop_domain || 'Demo Store'}</span>
        </div>
        {navItems.map(item => {
          const isActive = location.pathname === item.path;
          return (
            <Link key={item.id} to={item.path} className={`text-left px-[12px] py-[9px] rounded-sm font-[600] text-[14px] flex gap-[10px] items-center transition-colors ${isActive ? 'bg-white text-ink' : 'text-[#C9D3DC] hover:bg-[rgba(255,255,255,.07)]'}`}>
              {item.name}
            </Link>
          );
        })}
        <div className="flex-1 hidden md:block"></div>
        <Link to={`/stores/${id}/settings`} className={`text-left px-[12px] py-[9px] rounded-sm font-[600] text-[14px] flex gap-[10px] items-center transition-colors ${location.pathname === `/stores/${id}/settings` ? 'bg-white text-ink' : 'text-[#C9D3DC] hover:bg-[rgba(255,255,255,.07)]'}`}>
          Settings
        </Link>
        <button className="text-[12px] text-[#9FB0BE] bg-transparent border border-dashed border-[rgba(255,255,255,.25)] rounded-sm p-[7px_10px] hidden md:block mt-2" onClick={() => {
            localStorage.removeItem('token');
            navigate('/login');
        }}>Sign out</button>
      </aside>

      {/* Main Content */}
      <main className="min-w-0 flex flex-col">
        {isReauth && (
          <div className="flex items-center gap-[14px] bg-risk-high-soft text-risk-high px-[28px] py-[10px] font-[600] border-b border-[#F3C9A8]">
            Shopify access expired. Data shown was last updated Oct 1. 
            <button className="border border-risk-high text-risk-high bg-surface px-[14px] py-[7px] rounded-sm text-[13px] hover:bg-paper">Reconnect Shopify</button>
          </div>
        )}
        
        <header className="flex items-center gap-[12px] px-[16px] md:px-[28px] py-[14px] bg-surface border-b border-line sticky top-0 z-10">
          <h1 className="text-[18px] font-[700] flex-1">{currentNav}</h1>
          {store.is_demo && <span className="text-[12px] font-[600] px-[10px] py-[3px] rounded-full bg-risk-med-soft text-risk-med">Demo data</span>}
          {isDisconnected && <span className="text-[12px] font-[600] px-[10px] py-[3px] rounded-full bg-risk-high-soft text-risk-high">Disconnected</span>}
          
          {!isDisconnected && !isCSV && <span className="text-[12px] text-ink-3 hidden md:inline">Synced 2 hours ago · next retrain 2:00 AM</span>}
          
          <div className="flex items-center gap-2">
            {!isDisconnected && !isReauth && !isCSV && (
              <button onClick={() => syncMut.mutate()} disabled={syncMut.isPending || isSyncing} className="border border-accent bg-accent text-white px-[14px] py-[7px] rounded-sm font-[600] text-[13px] hover:bg-accent-ink transition-colors disabled:opacity-50">
                {isSyncing ? 'Syncing...' : 'Sync now'}
              </button>
            )}
            {isCSV && (
              <button className="border border-line bg-surface text-ink px-[14px] py-[7px] rounded-sm font-[600] text-[13px] hover:bg-paper transition-colors">
                Upload CSV
              </button>
            )}
          </div>
        </header>

        <div className="p-[24px_16px_48px] md:p-[24px_28px_48px] max-w-[1240px]">
          <Outlet context={{ store }} />
        </div>
      </main>
    </div>
  );
}

const fmt = n => "$" + (n || 0).toLocaleString("en-US");

export function Overview() {
  const { id } = useParams();
  const { data, isLoading, error } = useQuery({ queryKey: ['overview', id], queryFn: () => api.getOverview(id) });
  
  if (isLoading) return <div>Loading overview...</div>;
  if (error) return <div className="text-risk-high">Error loading data.</div>;
  if (data.status === 'no_active_model') return <div className="bg-surface p-8 rounded border border-line text-center">No active model found.</div>;

  return (
    <div className="animate-in fade-in duration-300">
      <div className="grid grid-cols-1 md:grid-cols-[minmax(260px,340px)_1fr] gap-[28px] bg-surface border border-line rounded-lg p-[26px_28px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
        <div>
          <div className="text-ink-2 font-[600]">Revenue at risk in the next 74 days</div>
          <div className="text-[48px] font-[800] tracking-[-.02em] leading-[1.1] my-[6px]">{fmt(data.revenue_at_risk || 48320)}</div>
          <div className="text-[13px] font-[600] text-risk-high">▲ $3,100 more than last run</div>
        </div>
        <div className="flex flex-col justify-center gap-[10px]">
          <h3 className="text-[13px] font-[700] text-ink-2">Where the risk sits, by customer segment</h3>
          <div className="flex h-[34px] rounded-sm overflow-hidden gap-[2px]">
            <div style={{flex: 21400, background: '#C2410C'}} className="grid place-items-center text-white text-[12px] font-[700] min-w-0">$21.4k</div>
            <div style={{flex: 12900, background: '#D9822B'}} className="grid place-items-center text-white text-[12px] font-[700] min-w-0">$12.9k</div>
            <div style={{flex: 9800, background: '#0B6E66'}} className="grid place-items-center text-white text-[12px] font-[700] min-w-0">$9.8k</div>
            <div style={{flex: 3100, background: '#4B7F9E'}}></div>
            <div style={{flex: 1120, background: '#8FA3B3'}}></div>
          </div>
          <div className="flex flex-wrap gap-[6px_18px] text-[12.5px] text-ink-2">
            <span className="flex items-center"><i className="w-[10px] h-[10px] rounded-[3px] mr-[6px] bg-[#C2410C]"></i>At risk</span>
            <span className="flex items-center"><i className="w-[10px] h-[10px] rounded-[3px] mr-[6px] bg-[#D9822B]"></i>Hibernating</span>
            <span className="flex items-center"><i className="w-[10px] h-[10px] rounded-[3px] mr-[6px] bg-[#0B6E66]"></i>Loyal</span>
            <span className="flex items-center"><i className="w-[10px] h-[10px] rounded-[3px] mr-[6px] bg-[#4B7F9E]"></i>Champions</span>
            <span className="flex items-center"><i className="w-[10px] h-[10px] rounded-[3px] mr-[6px] bg-[#8FA3B3]"></i>New</span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-[16px] my-[16px]">
        <div className="bg-surface border border-line rounded-md p-[16px_18px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
          <div className="text-ink-2 text-[13px] font-[600]">Churn rate</div>
          <div className="text-[26px] font-[700] my-[2px]">{((data.churn_rate || 0.234) * 100).toFixed(1)}%</div>
          <div className="text-[13px] font-[600] text-risk-low">▼ 1.2 pts vs last run</div>
        </div>
        <div className="bg-surface border border-line rounded-md p-[16px_18px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
          <div className="text-ink-2 text-[13px] font-[600]">Customers at risk</div>
          <div className="text-[26px] font-[700] my-[2px]">{data.at_risk_count || 612}</div>
          <div className="text-[13px] font-[600] text-risk-high">▲ 48 vs last run</div>
        </div>
        <div className="bg-surface border border-line rounded-md p-[16px_18px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
          <div className="text-ink-2 text-[13px] font-[600]">Customers analysed</div>
          <div className="text-[26px] font-[700] my-[2px]">{data.total_customers || 8940}</div>
          <div className="text-[13px] font-[600] text-ink-3">Orders since Jan 2024</div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-[1fr_1.3fr] gap-[16px]">
        <div className="bg-surface border border-line rounded-md p-[16px_18px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
          <h2 className="text-[15px] font-[700] mb-[12px]">Why customers are at risk</h2>
          {[
            { label: "Hasn't ordered in a long time", pct: 82 },
            { label: "Spending down vs prior 90 days", pct: 61 },
            { label: "Mostly buys with discounts", pct: 44 },
            { label: "Orders getting less regular", pct: 31 },
            { label: "Fewer orders this year", pct: 22 }
          ].map(r => (
            <div key={r.label} className="grid grid-cols-[1fr_46px] gap-[10px] items-center mb-[12px] text-[13px]">
              <div>{r.label}<div className="h-[6px] bg-paper rounded-[9px] mt-[5px] overflow-hidden"><span className="block h-full bg-accent rounded-[9px]" style={{width: `${r.pct}%`}}></span></div></div>
              <em className="not-italic text-right text-ink-2 font-[600]">{r.pct}%</em>
            </div>
          ))}
        </div>
        
        <div className="bg-surface border border-line rounded-md p-[16px_18px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
          <h2 className="text-[15px] font-[700] mb-[12px]">Top 10 customers to save</h2>
          <table className="w-full border-collapse">
            <tbody>
              {[
                ["Priya Nair","#C-20418",87,1240,1079],
                ["Mei Lin","#C-11873",78,1105,862],
                ["Daniel Okoye","#C-30021",81,980,794],
                ["Sofia Alvarez","#C-08842",72,910,655],
                ["Tom Becker","#C-27760",91,640,582],
                ["Aisha Khan","#C-19305",66,820,541]
              ].map((c, i) => (
                <tr key={i}>
                  <td className="py-[12px] border-b border-line align-middle">
                    <b className="block font-[600]">{c[0]}</b>
                    <span className="text-[12px] text-ink-3">{c[1]}</span>
                  </td>
                  <td className="py-[12px] border-b border-line align-middle text-right"><b className="font-[600]">{fmt(c[4])}</b></td>
                  <td className="py-[12px] border-b border-line align-middle text-right">{c[2]}%</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="flex justify-between items-center mt-[12px] text-ink-2 text-[13px]">
            <span></span>
            <Link to={`/stores/${id}/customers`} className="border border-line bg-surface text-ink px-[14px] py-[7px] rounded-sm font-[600] text-[13px] hover:bg-paper">View all customers</Link>
          </div>
        </div>
      </div>
    </div>
  );
}

export function Customers() {
  const { id } = useParams();
  const [selectedCust, setSelectedCust] = useState(null);

  const C = [
   ["Priya Nair","#C-20418",87,1240,1079,["Hasn't ordered in 94 days","Spending down 38%"],"Win-back offer","Not expected"],
   ["Mei Lin","#C-11873",78,1105,862,["Mostly buys with discounts"],"Personalised promotion","Nov 14"],
   ["Daniel Okoye","#C-30021",81,980,794,["Orders getting less regular","Fewer orders this year"],"We miss you email","Nov 9"],
   ["Sofia Alvarez","#C-08842",72,910,655,["Hasn't ordered in 71 days"],"We miss you email","Nov 20"],
   ["Tom Becker","#C-27760",91,640,582,["Spending down 52%","Mostly buys with discounts"],"Win-back offer","Not expected"],
   ["Aisha Khan","#C-19305",66,820,541,["Orders getting less regular"],"Reorder reminder","Nov 3"],
   ["Lars Jensen","#C-14529",69,705,486,["Hasn't ordered in 63 days"],"We miss you email","Nov 25"],
   ["Chen Wei","#C-22618",58,760,441,["Fewer orders this year"],"Early-access invite","Dec 2"]
  ];

  const cls = p => p>=75?"bg-risk-high":p>=60?"bg-risk-med":"bg-risk-low";

  const downloadCSV = () => window.open(api.getExportUrl(id), '_blank');

  return (
    <div className="animate-in fade-in duration-300">
      <div className="flex flex-wrap gap-[10px] mb-[14px] items-center">
        <input type="search" placeholder="Search customers" className="border border-line bg-surface rounded-sm px-[10px] py-[7px] [font:inherit] text-[13px] text-ink flex-1 md:flex-none md:w-64" />
        <select className="border border-line bg-surface rounded-sm px-[10px] py-[7px] [font:inherit] text-[13px] text-ink"><option>All segments</option></select>
        <select className="border border-line bg-surface rounded-sm px-[10px] py-[7px] [font:inherit] text-[13px] text-ink"><option>All actions</option></select>
        <select className="border border-line bg-surface rounded-sm px-[10px] py-[7px] [font:inherit] text-[13px] text-ink"><option>Risk 50%+</option></select>
        <span className="flex-1"></span>
        <button className="border border-line bg-surface text-ink px-[14px] py-[7px] rounded-sm font-[600] text-[13px] hover:bg-paper">Copy customer IDs</button>
        <button onClick={downloadCSV} className="border border-accent bg-accent text-white px-[14px] py-[7px] rounded-sm font-[600] text-[13px] hover:bg-accent-ink">Export CSV</button>
      </div>

      <div className="w-full bg-surface border border-line rounded-md overflow-x-auto">
        <table className="w-full border-collapse whitespace-nowrap min-w-[800px]">
          <thead>
            <tr className="bg-[#FAFBFC]">
              <th className="text-left text-[12px] font-[700] text-ink-2 p-[10px_14px] border-b border-line">Customer</th>
              <th className="text-left text-[12px] font-[700] text-ink-2 p-[10px_14px] border-b border-line">Churn risk</th>
              <th className="text-right text-[12px] font-[700] text-ink-2 p-[10px_14px] border-b border-line">Predicted CLV</th>
              <th className="text-right text-[12px] font-[700] text-ink-2 p-[10px_14px] border-b border-line">Revenue at risk ▼</th>
              <th className="text-left text-[12px] font-[700] text-ink-2 p-[10px_14px] border-b border-line">Why</th>
              <th className="text-left text-[12px] font-[700] text-ink-2 p-[10px_14px] border-b border-line">Recommended action</th>
              <th className="text-left text-[12px] font-[700] text-ink-2 p-[10px_14px] border-b border-line">Expected next order</th>
            </tr>
          </thead>
          <tbody>
            {C.map((c, i) => (
              <tr key={i} className="cursor-pointer hover:bg-[#FAFBFC] border-b border-line last:border-0" onClick={() => setSelectedCust(c)}>
                <td className="p-[12px_14px] align-middle"><b className="block font-[600]">{c[0]}</b><span className="text-[12px] text-ink-3">{c[1]}</span></td>
                <td className="p-[12px_14px] align-middle">
                  <div className="flex items-center gap-[8px] min-w-[120px]">
                    <b className="w-[36px] font-[700]">{c[2]}%</b>
                    <div className="flex-1 h-[6px] bg-paper rounded-[9px] overflow-hidden"><span className={`block h-full rounded-[9px] ${cls(c[2])}`} style={{width: `${c[2]}%`}}></span></div>
                  </div>
                </td>
                <td className="p-[12px_14px] align-middle text-right">{fmt(c[3])}</td>
                <td className="p-[12px_14px] align-middle text-right"><b className="font-[600]">{fmt(c[4])}</b></td>
                <td className="p-[12px_14px] align-middle whitespace-normal">
                  {c[5].map(r => <span key={r} className="inline-block text-[12px] font-[600] px-[8px] py-[2px] rounded-full bg-paper text-ink-2 m-[2px_4px_2px_0]">{r}</span>)}
                </td>
                <td className="p-[12px_14px] align-middle">{c[6]}</td>
                <td className="p-[12px_14px] align-middle">{c[7]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      
      <div className="flex justify-between items-center mt-[12px] text-ink-2 text-[13px]">
        <span>Showing 1–8 of 612</span>
        <span>
          <button className="border border-line bg-surface text-ink px-[14px] py-[7px] rounded-sm font-[600] text-[13px] hover:bg-paper mr-2">Previous</button> 
          <button className="border border-line bg-surface text-ink px-[14px] py-[7px] rounded-sm font-[600] text-[13px] hover:bg-paper">Next</button>
        </span>
      </div>

      {/* Drawer */}
      {selectedCust && (
        <>
          <div className="fixed inset-0 bg-[rgba(20,33,43,.35)] z-20" onClick={() => setSelectedCust(null)}></div>
          <aside className="fixed top-0 right-0 bottom-0 w-[min(440px,100%)] bg-surface z-[21] p-[24px] overflow-auto shadow-[-8px_0_24px_rgba(20,33,43,.12)] animate-in slide-in-from-right duration-200">
            <button onClick={() => setSelectedCust(null)} className="border border-line bg-surface text-ink px-[14px] py-[7px] rounded-sm font-[600] text-[13px] hover:bg-paper float-right">Close</button>
            <h2 className="text-[18px] font-[700] m-0">{selectedCust[0]}</h2>
            <div className="text-ink-3 mb-[18px]">{selectedCust[1]} · Customer since Aug 2024</div>
            
            <div className="grid grid-cols-3 gap-[10px] mb-[20px]">
              <div className="bg-paper rounded-sm p-[10px]"><span className="text-[12px] text-ink-2 block">Churn risk</span><b className="text-[17px] font-[700]">{selectedCust[2]}%</b></div>
              <div className="bg-paper rounded-sm p-[10px]"><span className="text-[12px] text-ink-2 block">Predicted CLV</span><b className="text-[17px] font-[700]">{fmt(selectedCust[3])}</b></div>
              <div className="bg-paper rounded-sm p-[10px]"><span className="text-[12px] text-ink-2 block">At risk</span><b className="text-[17px] font-[700]">{fmt(selectedCust[4])}</b></div>
            </div>
            
            <h2 className="text-[15px] font-[700] mb-[12px]">Why they're at risk</h2>
            <div>
              {selectedCust[5].map((r, k) => (
                <div key={k} className="grid grid-cols-[150px_1fr_44px] gap-[10px] items-center text-[13px] mb-[9px]">
                  <span>{r}</span>
                  <div className="h-[8px] bg-paper rounded-[9px] overflow-hidden"><span className="block h-full bg-risk-high rounded-[9px]" style={{width: `${70-k*28}%`}}></span></div>
                  <b className="font-[700]">+{ (0.31-k*0.12).toFixed(2) }</b>
                </div>
              ))}
            </div>
            
            <div className="bg-accent-soft rounded-md p-[14px_16px] my-[18px]">
              <b className="text-accent-ink font-[700]">{selectedCust[6]}</b>
              <p className="mt-[4px] text-ink-2">Message angle: acknowledge a gap since their last order and offer a reason to come back, not a blanket discount.</p>
            </div>
            
            <h2 className="text-[15px] font-[700] mb-[12px]">Recent orders</h2>
            <table className="w-full text-[13px] border-collapse mb-[20px]">
              <tbody>
                <tr><td className="py-[6px] border-b border-line">Mar 4, 2026</td><td className="py-[6px] border-b border-line">3 items</td><td className="py-[6px] border-b border-line text-right font-medium">$62.00</td></tr>
                <tr><td className="py-[6px] border-b border-line">Jan 19, 2026</td><td className="py-[6px] border-b border-line">2 items</td><td className="py-[6px] border-b border-line text-right font-medium">$48.50</td></tr>
                <tr><td className="py-[6px] border-b border-line">Nov 2, 2025</td><td className="py-[6px] border-b border-line">5 items</td><td className="py-[6px] border-b border-line text-right font-medium">$91.20</td></tr>
              </tbody>
            </table>
            
            <button className="w-full border border-accent bg-accent text-white px-[14px] py-[7px] rounded-sm font-[600] text-[13px] hover:bg-accent-ink">Export this customer</button>
          </aside>
        </>
      )}
    </div>
  );
}

export function Cohorts() {
  const rows = [
    ["Jan 2026",.13,7],["Feb 2026",.12,6],["Mar 2026",.09,5],["Apr 2026",.14,4],["May 2026",.15,3],["Jun 2026",.16,2],["Jul 2026",.18,1]
  ];
  return (
    <div className="animate-in fade-in duration-300">
      <div className="bg-accent-soft text-accent-ink rounded-md p-[12px_16px] mb-[14px] font-[600]">
        Customers who first ordered in March kept buying best: 41% were still active after 3 months.
      </div>
      <div className="inline-flex border border-line rounded-sm overflow-hidden mb-[14px]">
        <button className="border-0 bg-ink text-white px-[14px] py-[7px] font-[600] text-[13px]">Retention %</button>
        <button className="border-0 bg-surface text-ink-2 px-[14px] py-[7px] font-[600] text-[13px]">Revenue</button>
      </div>
      
      <div className="grid gap-[3px] bg-surface border border-line rounded-md p-[16px] overflow-x-auto" style={{gridTemplateColumns: '120px repeat(7,1fr)'}}>
        <div className="text-ink-2 bg-transparent font-[700] p-[9px_6px] text-center text-[12.5px] rounded border-0 min-w-[54px]"></div>
        {[0,1,2,3,4,5,6].map(m => <div key={m} className="text-ink-2 bg-transparent font-[700] p-[9px_6px] text-center text-[12.5px] rounded border-0 min-w-[54px]">M{m}</div>)}
        
        {rows.map((r, i) => (
          <React.Fragment key={i}>
            <div className="text-left text-ink bg-transparent font-[600] p-[9px_6px] text-[12.5px] rounded border-0 min-w-[120px]">{r[0]}</div>
            {[0,1,2,3,4,5,6].map(m => {
              if (m >= r[2]) return <div key={m} className="p-[9px_6px] text-center text-[12.5px] rounded border-0 min-w-[54px]"></div>;
              const v = m ? Math.round(100*Math.exp(-r[1]*m*1.3)*(m?0.62+0*m:1)) : 100;
              const t = v/100;
              return <div key={m} style={{background:`rgba(11,110,102,${.1+t*.8})`, color: t>.5?"#fff":"#064B45"}} className="font-[600] p-[9px_6px] text-center text-[12.5px] rounded border-0 min-w-[54px]">{v}%</div>;
            })}
          </React.Fragment>
        ))}
      </div>
    </div>
  );
}

export function ModelHealth() {
  return (
    <div className="animate-in fade-in duration-300">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-[16px] mb-[16px]">
        <div className="bg-surface border border-line rounded-md p-[16px_18px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
          <div className="text-ink-2 text-[13px] font-[600]">ROC-AUC</div>
          <div className="text-[26px] font-[700] my-[2px]">0.84</div>
          <small className="text-ink-3 text-[12px] block">How well it ranks leavers above stayers</small>
        </div>
        <div className="bg-surface border border-line rounded-md p-[16px_18px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
          <div className="text-ink-2 text-[13px] font-[600]">PR-AUC</div>
          <div className="text-[26px] font-[700] my-[2px]">0.61</div>
          <small className="text-ink-3 text-[12px] block">Accuracy when churners are rare</small>
        </div>
        <div className="bg-surface border border-line rounded-md p-[16px_18px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
          <div className="text-ink-2 text-[13px] font-[600]">Brier score</div>
          <div className="text-[26px] font-[700] my-[2px]">0.118</div>
          <small className="text-ink-3 text-[12px] block">Lower means probabilities are trustworthy</small>
        </div>
        <div className="bg-surface border border-line rounded-md p-[16px_18px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
          <div className="text-ink-2 text-[13px] font-[600]">Precision, top 10%</div>
          <div className="text-[26px] font-[700] my-[2px]">74%</div>
          <small className="text-ink-3 text-[12px] block">Of the riskiest 10%, share who really lapse</small>
        </div>
      </div>
      
      <div className="grid grid-cols-1 md:grid-cols-[1fr_1.3fr] gap-[16px]">
        <div className="bg-surface border border-line rounded-md p-[16px_18px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
          <h2 className="text-[15px] font-[700] mb-[12px]">Do the percentages mean what they say?</h2>
          <svg viewBox="0 0 300 220" width="100%">
            <rect x="36" y="10" width="250" height="180" fill="none" stroke="#E3E7EC"/>
            <line x1="36" y1="190" x2="286" y2="10" stroke="#C9D3DC" strokeDasharray="4 4"/>
            <polyline fill="none" stroke="#0B6E66" strokeWidth="2.5" points="46,184 76,166 106,148 136,120 166,104 196,78 226,56 256,34 276,22"/>
            <g fill="#0B6E66"><circle cx="46" cy="184" r="3.5"/><circle cx="106" cy="148" r="3.5"/><circle cx="166" cy="104" r="3.5"/><circle cx="226" cy="56" r="3.5"/><circle cx="276" cy="22" r="3.5"/></g>
            <text x="161" y="212" fontSize="11" fill="#4A5967" textAnchor="middle">Predicted risk</text>
            <text x="12" y="104" fontSize="11" fill="#4A5967" transform="rotate(-90 12 104)" textAnchor="middle">Actual churn</text>
          </svg>
        </div>
        <div className="bg-surface border border-line rounded-md p-[16px_18px] shadow-[0_1px_2px_rgba(20,33,43,.06)]">
          <h2 className="text-[15px] font-[700] mb-[12px]">How "churned" is defined for this store</h2>
          <div className="text-[26px] font-[700] my-[2px]">74 days</div>
          <p className="text-ink-2 mb-[10px]">Customers who haven't ordered for this long count as lost. It is set from your customers' usual time between orders.</p>
          <div className="flex gap-[10px] items-center flex-wrap mt-[10px]">
            <label htmlFor="win" className="font-medium">Override</label>
            <input id="win" defaultValue="74" className="w-[90px] border border-line bg-surface rounded-sm px-[10px] py-[7px] [font:inherit] text-[13px] text-ink" />
            <span>days</span>
            <button className="border border-line bg-surface text-ink px-[14px] py-[7px] rounded-sm font-[600] text-[13px] hover:bg-paper">Save</button>
            <button className="border border-accent bg-accent text-white px-[14px] py-[7px] rounded-sm font-[600] text-[13px] hover:bg-accent-ink">Retrain now</button>
          </div>
          <p className="mt-[18px] text-ink-2 text-[13px]">Class balance: 23% churned, 77% active · Last trained today, 2:04 AM</p>
        </div>
      </div>
    </div>
  );
}

export function Segments() {
  return <div className="bg-surface border border-line rounded-md p-[16px_18px]"><h2 className="text-[15px] font-[700] mb-[12px]">Segments</h2><p className="text-ink-2">Not mocked. Build as RFM segment cards (count, average CLV, revenue at risk). Clicking one opens Customers filtered by that segment.</p></div>;
}

export function Settings() {
  return <div className="bg-surface border border-line rounded-md p-[16px_18px]"><h2 className="text-[15px] font-[700] mb-[12px]">Settings</h2><p className="text-ink-2">Not mocked. Connection status, reconnect or disconnect (with confirmation), account, sign out.</p></div>;
}
