import { useState, useEffect } from "react";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell
} from "recharts";
import {
  Building2, Users, Plus, Trash2, ToggleLeft, ToggleRight,
  ShieldCheck, ShieldOff, Loader2, X, CheckCircle2, AlertCircle
} from "lucide-react";
import LogoImg from "../assets/Logo.png";

const ACCENT = "#6366f1";
const COLORS = ["#6366f1","#8b5cf6","#a78bfa","#c4b5fd","#ddd6fe","#4f46e5","#7c3aed"];

export default function PlatformAdminDashboard() {
  const [companies, setCompanies]     = useState([]);
  const [loading, setLoading]         = useState(true);
  const [showCreate, setShowCreate]   = useState(false);
  const [form, setForm]               = useState({ companyName: "", adminEmail: "", adminPassword: "" });
  const [submitting, setSubmitting]   = useState(false);
  const [toast, setToast]             = useState(null); // { type: 'success'|'error', msg }

  const notify = (type, msg) => {
    setToast({ type, msg });
    setTimeout(() => setToast(null), 3500);
  };

  const fetchCompanies = async () => {
    setLoading(true);
    const res  = await fetch("/api/platform/companies", { credentials: "include" });
    const data = await res.json();
    setCompanies(Array.isArray(data) ? data : []);
    setLoading(false);
  };

  useEffect(() => { fetchCompanies(); }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res  = await fetch("/api/platform/create-company", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify(form),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed");
      notify("success", `✅ Company "${form.companyName}" created! UUID: ${data.company_uuid}`);
      setForm({ companyName: "", adminEmail: "", adminPassword: "" });
      setShowCreate(false);
      fetchCompanies();
    } catch (err) {
      notify("error", err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggle = async (uid) => {
    const res  = await fetch(`/api/platform/admin/toggle/${uid}`, { method: "PATCH", credentials: "include" });
    const data = await res.json();
    if (data.success) {
      notify("success", `Admin status changed to ${data.isActive ? "Active" : "Inactive"}`);
      fetchCompanies();
    } else {
      notify("error", data.error);
    }
  };

  const handleDelete = async (uid, name) => {
    if (!window.confirm(`Delete admin for "${name}"? This cannot be undone.`)) return;
    const res  = await fetch(`/api/platform/admin/${uid}`, { method: "DELETE", credentials: "include" });
    const data = await res.json();
    if (data.success) {
      notify("success", `Admin deleted.`);
      fetchCompanies();
    } else {
      notify("error", data.error);
    }
  };

  const chartData = companies.map(c => ({
    name:  c.companyName,
    users: c.userCount,
  }));

  return (
    <div className="min-h-screen bg-slate-950 text-white font-['Inter',sans-serif]" style={{ fontFamily: "'Inter', sans-serif" }}>
      {/* Top Nav */}
      <header className="border-b border-slate-800 px-8 py-4 flex items-center justify-between bg-slate-900/80 backdrop-blur">
        <div className="flex items-center gap-3">
          <img src={LogoImg} alt="EAH" className="w-9 h-9 rounded-xl" />
          <div>
            <p className="text-xs text-slate-500 uppercase tracking-widest">Enterprise Agent Hub</p>
            <h1 className="text-sm font-bold text-white leading-tight">Platform Control Centre</h1>
          </div>
        </div>
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-indigo-600/20 text-indigo-400 text-xs font-semibold border border-indigo-500/30">
          <ShieldCheck className="w-3.5 h-3.5" /> PLATFORM ADMIN
        </span>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-10 space-y-10">

        {/* KPI Strip */}
        <div className="grid grid-cols-3 gap-5">
          {[
            { label: "Total Companies", value: companies.length, icon: Building2 },
            { label: "Total Users", value: companies.reduce((a, c) => a + c.userCount, 0), icon: Users },
            { label: "Active Admins", value: companies.filter(c => c.admin.isActive).length, icon: ShieldCheck },
          ].map(({ label, value, icon: Icon }) => (
            <div key={label} className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex items-center gap-4">
              <div className="p-3 rounded-xl bg-indigo-600/15">
                <Icon className="w-6 h-6 text-indigo-400" />
              </div>
              <div>
                <p className="text-2xl font-bold text-white">{value}</p>
                <p className="text-xs text-slate-500 mt-0.5">{label}</p>
              </div>
            </div>
          ))}
        </div>

        {/* Bar Chart */}
        <section className="bg-slate-900 border border-slate-800 rounded-2xl p-6">
          <h2 className="text-sm font-semibold text-slate-300 mb-5 uppercase tracking-wider">Users per Company</h2>
          {loading ? (
            <div className="flex justify-center py-12"><Loader2 className="w-6 h-6 text-indigo-400 animate-spin" /></div>
          ) : chartData.length === 0 ? (
            <p className="text-center text-slate-500 py-12">No companies yet.</p>
          ) : (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={chartData} barSize={32}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 12 }} />
                <YAxis tick={{ fill: "#94a3b8", fontSize: 12 }} allowDecimals={false} />
                <Tooltip
                  contentStyle={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 10 }}
                  labelStyle={{ color: "#e2e8f0" }}
                  itemStyle={{ color: "#a5b4fc" }}
                />
                <Bar dataKey="users" radius={[6, 6, 0, 0]}>
                  {chartData.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </section>

        {/* Companies Table */}
        <section className="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden">
          <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800">
            <h2 className="text-sm font-semibold text-slate-300 uppercase tracking-wider">Company Admins</h2>
            <button
              onClick={() => setShowCreate(true)}
              className="flex items-center gap-2 bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium px-4 py-2 rounded-xl transition-all"
            >
              <Plus className="w-4 h-4" /> New Company
            </button>
          </div>

          {loading ? (
            <div className="flex justify-center py-12"><Loader2 className="w-6 h-6 text-indigo-400 animate-spin" /></div>
          ) : companies.length === 0 ? (
            <p className="text-center text-slate-500 py-12">No companies onboarded yet.</p>
          ) : (
            <table className="w-full text-sm">
              <thead className="bg-slate-800/60">
                <tr>
                  {["Company", "Admin Email", "UUID", "Users", "Status", "Actions"].map(h => (
                    <th key={h} className="px-5 py-3 text-left text-xs font-semibold text-slate-400 uppercase tracking-wider">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {companies.map(c => (
                  <tr key={c.companyUuid} className="hover:bg-slate-800/40 transition-colors">
                    <td className="px-5 py-4 font-medium text-white flex items-center gap-2">
                      <Building2 className="w-4 h-4 text-indigo-400 shrink-0" />
                      {c.companyName}
                    </td>
                    <td className="px-5 py-4 text-slate-300">{c.admin.email}</td>
                    <td className="px-5 py-4 font-mono text-xs text-slate-500 truncate max-w-[160px]">{c.companyUuid}</td>
                    <td className="px-5 py-4 text-slate-300">{c.userCount}</td>
                    <td className="px-5 py-4">
                      {c.admin.isActive ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 text-xs font-semibold border border-emerald-500/20">
                          <ShieldCheck className="w-3 h-3" /> Active
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-red-500/10 text-red-400 text-xs font-semibold border border-red-500/20">
                          <ShieldOff className="w-3 h-3" /> Inactive
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => handleToggle(c.admin.uid)}
                          title={c.admin.isActive ? "Deactivate" : "Activate"}
                          className="p-1.5 rounded-lg hover:bg-slate-700 text-slate-400 hover:text-indigo-400 transition-colors"
                        >
                          {c.admin.isActive ? <ToggleRight className="w-5 h-5 text-emerald-400" /> : <ToggleLeft className="w-5 h-5" />}
                        </button>
                        <button
                          onClick={() => handleDelete(c.admin.uid, c.companyName)}
                          title="Delete"
                          className="p-1.5 rounded-lg hover:bg-slate-700 text-slate-400 hover:text-red-400 transition-colors"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </main>

      {/* Create Company Modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-md shadow-2xl">
            <div className="flex items-center justify-between p-6 border-b border-slate-800">
              <h3 className="font-semibold text-white flex items-center gap-2">
                <Plus className="w-4 h-4 text-indigo-400" /> Onboard New Company
              </h3>
              <button onClick={() => setShowCreate(false)} className="text-slate-400 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleCreate} className="p-6 space-y-4">
              {[
                { label: "Company Name", key: "companyName", type: "text", placeholder: "e.g. Acme Corp" },
                { label: "Super Admin Email", key: "adminEmail", type: "email", placeholder: "admin@acme.com" },
                { label: "Temporary Password", key: "adminPassword", type: "password", placeholder: "Min 8 characters" },
              ].map(({ label, key, type, placeholder }) => (
                <div key={key}>
                  <label className="block text-xs font-medium text-slate-400 mb-1.5">{label}</label>
                  <input
                    type={type}
                    value={form[key]}
                    onChange={e => setForm(f => ({ ...f, [key]: e.target.value }))}
                    placeholder={placeholder}
                    required
                    className="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 transition"
                  />
                </div>
              ))}
              <button
                type="submit"
                disabled={submitting}
                className="w-full bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold py-3 rounded-xl mt-2 flex items-center justify-center gap-2 transition-all"
              >
                {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Building2 className="w-4 h-4" />}
                {submitting ? "Provisioning..." : "Create Company"}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Toast */}
      {toast && (
        <div className={`fixed bottom-6 right-6 z-50 flex items-center gap-3 px-5 py-3.5 rounded-2xl shadow-2xl text-sm font-medium transition-all
          ${toast.type === "success"
            ? "bg-emerald-900/90 border border-emerald-600 text-emerald-100"
            : "bg-red-900/90 border border-red-600 text-red-100"}`}>
          {toast.type === "success"
            ? <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            : <AlertCircle className="w-4 h-4 text-red-400 shrink-0" />}
          {toast.msg}
        </div>
      )}
    </div>
  );
}
