import { useState, useEffect } from 'react';
import { Routes, Route, useNavigate, Navigate } from 'react-router-dom';
import { DashboardShell, Overview, Customers, Segments, Cohorts, ModelHealth, Settings } from './pages';
import { Onboarding } from './pages/Onboarding';
import { api } from './api';

// Landing Page Removed as per user request (Dashboard is the landing page)

function AuthPage() {
    const navigate = useNavigate();
    const [isLogin, setIsLogin] = useState(false); // Default to register for new users
    const [tenantName, setTenantName] = useState('');
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    
    // We don't auto-redirect to dashboard here because they might want to login to an existing account.
    
    const handleAuth = async () => {
        const url = isLogin ? '/api/v1/auth/login' : '/api/v1/auth/register';
        try {
            let body, headers;
            if (isLogin) {
                body = new URLSearchParams();
                body.append('username', email);
                body.append('password', password);
                headers = { 'Content-Type': 'application/x-www-form-urlencoded' };
            } else {
                body = JSON.stringify({ email, password, tenant_name: tenantName });
                headers = { 'Content-Type': 'application/json' };
            }
            const res = await fetch(url, { method: 'POST', headers, body });
            if (!res.ok) throw new Error("Auth failed");
            const data = await res.json();
            localStorage.setItem('token', data.access_token);
            navigate('/dashboard');
        } catch (e) {
            alert(e.message);
        }
    };
    
    return (
        <div className="min-h-screen bg-paper flex flex-col pt-20 items-center">
            <header className="mb-8 w-full max-w-md flex justify-between items-center">
                <h1 className="text-2xl font-bold text-ink cursor-pointer" onClick={() => navigate('/')}>Churn Analytics</h1>
            </header>
            <div className="bg-surface p-10 rounded-xl shadow-[0_1px_2px_rgba(20,33,43,.06)] w-full max-w-md border border-line">
                <h2 className="text-2xl font-bold text-center mb-6">{isLogin ? 'Welcome Back' : 'Create an Account'}</h2>
                {!isLogin && <input type="text" placeholder="Tenant Name (e.g. My Company)" value={tenantName} onChange={e => setTenantName(e.target.value)} className="w-full mb-4 p-3 rounded border border-line bg-surface text-ink" />}
                <input type="email" placeholder="Email Address" value={email} onChange={e => setEmail(e.target.value)} className="w-full mb-4 p-3 rounded border border-line bg-surface text-ink" />
                <input type="password" placeholder="Password" value={password} onChange={e => setPassword(e.target.value)} className="w-full mb-6 p-3 rounded border border-line bg-surface text-ink" />
                <button onClick={handleAuth} className="w-full bg-accent hover:bg-accent-ink text-white font-medium py-3 rounded mb-4">{isLogin ? 'Log In' : 'Sign Up'}</button>
                <div className="text-center">
                    <button onClick={() => setIsLogin(!isLogin)} className="text-accent hover:underline">
                        {isLogin ? "Don't have an account? Sign Up" : 'Already have an account? Log In'}
                    </button>
                </div>
            </div>
        </div>
    );
}

function ProtectedRoute({ children }) {
    const navigate = useNavigate();
    const token = localStorage.getItem('token');
    
    // If no token, redirect to the auto-guest route instead of forcing login
    if (!token) {
        return <Navigate to="/guest-setup" replace />;
    }
    return children;
}

function AutoGuestLogin() {
    const navigate = useNavigate();
    
    useEffect(() => {
        const setupGuest = async () => {
            if (localStorage.getItem('token')) {
                navigate('/dashboard');
                return;
            }
            try {
                // 1. Create a guest account invisibly
                const guestEmail = `guest_${Date.now()}@example.com`;
                const guestPassword = 'guest_password_123';
                const body = JSON.stringify({ email: guestEmail, password: guestPassword, tenant_name: 'Demo Guest' });
                const res = await fetch('/api/v1/auth/register', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body
                });
                const data = await res.json();
                if (!res.ok) throw new Error(data.detail || "Registration failed");
                localStorage.setItem('token', data.access_token);
                
                // 2. Create demo store automatically
                const demoRes = await fetch('/api/v1/demo/create', {
                    method: 'POST',
                    headers: { 'Authorization': `Bearer ${data.access_token}` }
                });
                const demoData = await demoRes.json();
                if (!demoRes.ok) throw new Error("Demo creation failed");
                
                // 3. Drop them into the dashboard
                navigate(`/stores/${demoData.store_id}/overview`);
            } catch (e) {
                console.error("Guest setup failed", e);
                navigate('/login');
            }
        };
        setupGuest();
    }, [navigate]);

    return (
        <div className="min-h-screen bg-paper flex items-center justify-center">
            <div className="text-ink-2 text-lg font-medium flex items-center gap-3">
                <div className="w-5 h-5 border-2 border-accent border-t-transparent rounded-full animate-spin"></div>
                Preparing your demo dashboard...
            </div>
        </div>
    );
}

function App() {
    return (
        <Routes>
            <Route path="/login" element={<AuthPage />} />
            <Route path="/guest-setup" element={<AutoGuestLogin />} />
            <Route path="/dashboard" element={<ProtectedRoute><Onboarding /></ProtectedRoute>} />
            
            <Route path="/stores/:id" element={<ProtectedRoute><DashboardShell /></ProtectedRoute>}>
                <Route path="overview" element={<Overview />} />
                <Route path="customers" element={<Customers />} />
                <Route path="segments" element={<Segments />} />
                <Route path="cohorts" element={<Cohorts />} />
                <Route path="model" element={<ModelHealth />} />
                <Route path="settings" element={<Settings />} />
                <Route path="" element={<Navigate to="overview" replace />} />
            </Route>
            
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
    );
}

export default App;
