import { Routes, Route, Link, useLocation } from "react-router-dom";
import { LayoutDashboard, Users, Upload, BookOpen } from "lucide-react";
import Dashboard from "./pages/Dashboard";
import Customers from "./pages/Customers";
import CustomerDetail from "./pages/CustomerDetail";
import Ingest from "./pages/Ingest";
import Playbooks from "./pages/Playbooks";

const nav = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/customers", label: "Customers", icon: Users },
  { to: "/ingest", label: "Ingest", icon: Upload },
  { to: "/playbooks", label: "Playbooks", icon: BookOpen },
];

export default function App() {
  const { pathname } = useLocation();
  return (
    <div className="flex min-h-screen">
      <aside className="w-56 bg-slate-900 text-slate-100 flex flex-col">
        <div className="px-5 py-6 text-lg font-semibold tracking-tight">
          Churn Copilot
        </div>
        <nav className="flex-1 px-2 space-y-1">
          {nav.map(({ to, label, icon: Icon }) => {
            const active =
              to === "/" ? pathname === "/" : pathname.startsWith(to);
            return (
              <Link
                key={to}
                to={to}
                className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm transition ${
                  active
                    ? "bg-slate-800 text-white"
                    : "text-slate-300 hover:bg-slate-800/60 hover:text-white"
                }`}
              >
                <Icon size={16} />
                {label}
              </Link>
            );
          })}
        </nav>
      </aside>
      <main className="flex-1 p-8">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/customers" element={<Customers />} />
          <Route path="/customers/:id" element={<CustomerDetail />} />
          <Route path="/ingest" element={<Ingest />} />
          <Route path="/playbooks" element={<Playbooks />} />
        </Routes>
      </main>
    </div>
  );
}
