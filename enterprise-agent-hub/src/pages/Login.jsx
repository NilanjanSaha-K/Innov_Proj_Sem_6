import { useState, useEffect } from "react";
import { useAuth } from "../context/AuthContext";
import { useNavigate } from "react-router-dom";
import { Loader2, LogIn } from "lucide-react";
import { initGoogleClient } from "../lib/googleDriveExport";
import LogoImg from "../assets/Logo.png";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [isLoggingIn, setIsLoggingIn] = useState(false);
  const [error, setError] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [companyUuid, setCompanyUuid] = useState("");

  useEffect(() => {
    initGoogleClient().catch(console.error);
  }, []);

  const handleLogin = async (e) => {
    e.preventDefault();
    if (!email || !password) {
      setError("Please enter both email and password.");
      return;
    }
    
    setIsLoggingIn(true);
    setError("");
    try {
      await login(email, password, companyUuid);
      navigate("/"); 
    } catch (err) {
      console.error(err);
      setError(err.message || "Failed to sign in. Please try again.");
    } finally {
      setIsLoggingIn(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 p-4">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-xl overflow-hidden border border-slate-100">
        <div className="p-8">
          
          <div className="flex justify-center mb-6">
            <img 
              src={LogoImg} 
              alt="Enterprise Agent Hub Logo" 
              className="w-24 h-24 rounded-full shadow-lg transition-transform hover:scale-105"
            />
          </div>
          
          <div className="text-center mb-8">
            <h1 className="text-2xl font-bold text-slate-900 mb-2">Enterprise Agent Hub</h1>
            <p className="text-slate-500">
              AI-Powered Workforce Analytics & Support
            </p>
          </div>

          {error && (
            <div className="mb-4 p-3 bg-red-50 text-red-600 text-sm rounded-lg border border-red-100">
              {error}
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Email</label>
              <input 
                type="email" 
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-4 py-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 transition-all"
                placeholder="you@company.com"
                required
              />
            </div>
            
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Password</label>
              <input 
                type="password" 
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-4 py-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 transition-all"
                placeholder="••••••••"
                required
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Company Code (UUID)</label>
              <input 
                type="text" 
                value={companyUuid}
                onChange={(e) => setCompanyUuid(e.target.value)}
                className="w-full px-4 py-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 transition-all font-mono text-sm"
                placeholder="Required for Employees (Leave blank if Admin)"
              />
            </div>

            <button
              type="submit"
              disabled={isLoggingIn}
              className="w-full flex items-center justify-center gap-3 bg-slate-900 hover:bg-slate-800 text-white p-4 rounded-xl transition-all duration-200 font-medium disabled:opacity-70 disabled:cursor-not-allowed group mt-2"
            >
              {isLoggingIn ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <LogIn className="w-5 h-5" />
              )}
              {isLoggingIn ? "Authenticating..." : "Sign In"}
            </button>
          </form>

          <div className="mt-6 text-center space-y-2">
            <div className="text-xs text-slate-400">
              Protected by Enterprise Security Standards
            </div>
            <div className="inline-flex items-center gap-2 px-3 py-1 bg-slate-50 rounded-full text-[10px] font-bold text-slate-500 uppercase tracking-wide border border-slate-100">
              Built on Google Cloud
            </div>
          </div>
        </div>
        
        <div className="bg-slate-50 px-8 py-4 border-t border-slate-100 flex items-center justify-center gap-2 text-slate-500 text-sm">
          <LogIn className="w-4 h-4" />
          <span>Authorized Access Only</span>
        </div>
      </div>
    </div>
  );
}