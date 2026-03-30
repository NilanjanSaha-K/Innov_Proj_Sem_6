import React, { useState, useEffect } from 'react';
import { Briefcase, Loader2, Target, DollarSign, TrendingUp, ShieldAlert, Sparkles, Building2 } from 'lucide-react';
import { Radar, RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer, Legend, Tooltip, ScatterChart, Scatter, XAxis, YAxis, CartesianGrid, ZAxis } from 'recharts';

export default function BrandCollaborations() {
  const [proposals, setProposals] = useState([]);
  const [loading, setLoading] = useState(true);
  
  const [brandA, setBrandA] = useState('');
  const [brandB, setBrandB] = useState('');
  
  const [comparing, setComparing] = useState(false);
  const [results, setResults] = useState(null);
  const [error, setError] = useState('');

  // 1. Fetch all collaboration requests for this tenant on mount
  useEffect(() => {
    fetch('/api/collab/list')
      .then(res => res.json())
      .then(data => {
        if (Array.isArray(data)) {
          setProposals(data);
          // Auto-select the first two if available
          if (data.length >= 1) setBrandA(data[0].proposalId);
          if (data.length >= 2) setBrandB(data[1].proposalId);
        } else {
          setError(data.error || "Failed to load requests");
        }
        setLoading(false);
      })
      .catch(err => {
        console.error(err);
        setError("Network error fetching proposals");
        setLoading(false);
      });
  }, []);

  // 2. Trigger Comparison
  const handleCompare = async () => {
    if (!brandA || !brandB) {
      setError("Please select two brands to compare.");
      return;
    }
    if (brandA === brandB) {
      setError("Please select two different brands.");
      return;
    }

    setComparing(true);
    setError('');
    setResults(null);

    try {
      const response = await fetch('/api/collab/compare', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ proposalId_A: brandA, proposalId_B: brandB })
      });
      const data = await response.json();
      
      if (!response.ok) throw new Error(data.error || "Failed to analyze.");
      
      // Transform data for Recharts Radar
      const chartData = [
        { subject: 'Financial Offer (Money)', A: data.metrics.money[0], B: data.metrics.money[1], fullMark: 100 },
        { subject: 'Growth Potential', A: data.metrics.growth[0], B: data.metrics.growth[1], fullMark: 100 },
        { subject: 'Audience / Platform Fit', A: data.metrics.fit[0], B: data.metrics.fit[1], fullMark: 100 },
        { subject: 'Brand Value',        A: data.metrics.brandValue[0], B: data.metrics.brandValue[1], fullMark: 100 },
        { subject: 'Safe/Risk',          A: data.metrics.safeRisk[0], B: data.metrics.safeRisk[1], fullMark: 100 },
      ];

      const scatterData = [
        { name: data.brands[0], risk: 100 - data.metrics.safeRisk[0], reward: data.metrics.final[0], z: 200 },
        { name: data.brands[1], risk: 100 - data.metrics.safeRisk[1], reward: data.metrics.final[1], z: 200 }
      ];
      
      setResults({ ...data, chartData, scatterData, names: data.brands });
      
    } catch (err) {
      setError(err.message);
    } finally {
      setComparing(false);
    }
  };

  if (loading) return <div className="p-8"><Loader2 className="w-6 h-6 animate-spin text-indigo-500" /></div>;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <Briefcase className="w-7 h-7 text-indigo-500" />
          Brand Collaborations
        </h1>
        <p className="text-slate-500 mt-1">
          Evaluate and compare incoming partnership requests using mathematical models and AI insights.
        </p>
      </div>

      {error && (
        <div className="bg-red-50 text-red-700 p-4 rounded-xl border border-red-200">
          {error}
        </div>
      )}

      {/* Control Panel */}
      <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-6">
        <div className="grid grid-cols-1 md:grid-cols-[1fr_auto_1fr_auto] items-end gap-4">
          
          <div className="w-full">
            <label className="block text-sm font-medium text-slate-700 mb-1">Brand A</label>
            <select 
              value={brandA} 
              onChange={e => setBrandA(e.target.value)}
              className="w-full rounded-lg border-slate-300 py-2 pl-3 pr-10 hover:border-indigo-400 focus:border-indigo-500 focus:ring-indigo-500 bg-slate-50"
            >
              <option value="">-- Select Brand --</option>
              {proposals.map(p => (
                <option key={p.proposalId} value={p.proposalId}>
                  {p.brandName} ({new Date(p.submittedAt).toLocaleDateString()})
                </option>
              ))}
            </select>
          </div>

          <div className="hidden md:flex items-center justify-center p-2 mb-1 bg-slate-100 rounded-full font-bold text-slate-400 shrink-0">
            VS
          </div>
          
          <div className="flex md:hidden items-center justify-center py-1 w-full relative">
              <div className="absolute inset-x-0 top-1/2 h-px bg-slate-200"></div>
              <span className="relative bg-white px-3 text-xs font-bold text-slate-400">VS</span>
          </div>

          <div className="w-full">
            <label className="block text-sm font-medium text-slate-700 mb-1">Brand B</label>
            <select 
              value={brandB} 
              onChange={e => setBrandB(e.target.value)}
              className="w-full rounded-lg border-slate-300 py-2 pl-3 pr-10 hover:border-indigo-400 focus:border-indigo-500 focus:ring-indigo-500 bg-slate-50"
            >
              <option value="">-- Select Brand --</option>
              {proposals.map(p => (
                <option key={p.proposalId} value={p.proposalId}>
                  {p.brandName} ({new Date(p.submittedAt).toLocaleDateString()})
                </option>
              ))}
            </select>
          </div>

          <button
            onClick={handleCompare}
            disabled={comparing || proposals.length < 2}
            className="w-full md:w-auto px-6 py-2.5 bg-indigo-600 text-white font-medium flex items-center justify-center gap-2 rounded-lg hover:bg-indigo-700 disabled:opacity-50 transition-colors"
          >
            {comparing ? <Loader2 className="w-5 h-5 animate-spin" /> : <Target className="w-5 h-5" />}
            Compare & Analyze
          </button>
        </div>

        {proposals.length < 2 && (
          <p className="text-sm text-yellow-600 mt-4">
            You need at least two collaboration requests to perform a comparison.
          </p>
        )}
      </div>

      {/* Results Section */}
      {results && (
        <div className="flex flex-col gap-6 animate-in fade-in zoom-in duration-500">
          {/* Final Score Showdown - Moved to Top */}
          <div className="w-full bg-white rounded-xl shadow-sm border border-slate-200 p-6 flex flex-col">
            <h3 className="text-lg font-bold text-slate-800 self-start mb-4">Overall Score Showdown</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="flex items-center justify-between p-4 rounded-xl bg-indigo-50 border border-indigo-100 shadow-sm transition-transform hover:scale-[1.02]">
                <span className="font-semibold text-slate-800 truncate pr-2 text-lg">{results.names[0]}</span>
                <span className="font-mono font-bold text-indigo-600 text-2xl">
                  {results.metrics.final[0].toFixed(1)}
                </span>
              </div>
              <div className="flex items-center justify-between p-4 rounded-xl bg-sky-50 border border-sky-100 shadow-sm transition-transform hover:scale-[1.02]">
                <span className="font-semibold text-slate-800 truncate pr-2 text-lg">{results.names[1]}</span>
                <span className="font-mono font-bold text-sky-600 text-2xl">
                  {results.metrics.final[1].toFixed(1)}
                </span>
              </div>
            </div>
          </div>

          {/* Radar Chart Panel */}
          <div className="w-full bg-white rounded-xl shadow-sm border border-slate-200 p-6 flex flex-col items-center overflow-hidden">
            <h3 className="text-lg font-bold text-slate-800 self-start mb-4">Metric Comparison</h3>
            <div style={{ width: '100%', height: 400, minHeight: 400, position: 'relative' }}>
              <ResponsiveContainer width="100%" height="100%">
                <RadarChart cx="50%" cy="50%" outerRadius="70%" data={results.chartData}>
                  <PolarGrid stroke="#e2e8f0" />
                  <PolarAngleAxis dataKey="subject" tick={{ fill: '#475569', fontSize: 12, fontWeight: 500 }} />
                  <PolarRadiusAxis angle={30} domain={[0, 100]} tick={{ fill: '#94a3b8' }} />
                  <Tooltip 
                    contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}
                  />
                  <Legend wrapperStyle={{ paddingTop: '20px' }} />
                  <Radar name={results.names[0]} dataKey="A" stroke="#4f46e5" fill="#4f46e5" fillOpacity={0.4} />
                  <Radar name={results.names[1]} dataKey="B" stroke="#0ea5e9" fill="#0ea5e9" fillOpacity={0.4} />
                </RadarChart>
              </ResponsiveContainer>
            </div>

            {/* Risk vs Reward Scatter Plot */}
            <div className="w-full mt-8 border-t border-slate-100 pt-8">
              <h4 className="text-md font-bold text-slate-700 mb-6 text-center">Risk vs Reward Positioning</h4>
              <div style={{ width: '100%', height: 350, position: 'relative' }}>
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart margin={{ top: 20, right: 30, bottom: 20, left: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" dataKey="risk" name="Risk" domain={[0, 100]} tick={{ fill: '#64748b' }} label={{ value: 'Risk Index (Higher = Riskier)', position: 'insideBottom', offset: -15, fill: '#475569', fontSize: 13, fontWeight: 500 }} />
                    <YAxis type="number" dataKey="reward" name="Reward" domain={[0, 100]} tick={{ fill: '#64748b' }} label={{ value: 'Reward (Final Score)', angle: -90, position: 'insideLeft', offset: 15, fill: '#475569', fontSize: 13, fontWeight: 500 }} />
                    <ZAxis type="number" dataKey="z" range={[200, 400]} />
                    <Tooltip cursor={{ strokeDasharray: '3 3' }} contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }} />
                    <Legend wrapperStyle={{ paddingTop: '20px' }} />
                    <Scatter name={results.names[0]} data={[results.scatterData[0]]} fill="#4f46e5" fillOpacity={0.7} />
                    <Scatter name={results.names[1]} data={[results.scatterData[1]]} fill="#0ea5e9" fillOpacity={0.7} />
                  </ScatterChart>
                </ResponsiveContainer>
              </div>
            </div>
            
            {/* Quick Stats blocks below the radar */}
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 w-full mt-4">
              {[
                { label: 'Money', icon: DollarSign,  a: results.metrics.money[0], b: results.metrics.money[1] },
                { label: 'Growth', icon: TrendingUp, a: results.metrics.growth[0], b: results.metrics.growth[1] },
                { label: 'Fit', icon: Target,        a: results.metrics.fit[0], b: results.metrics.fit[1] },
                { label: 'Value', icon: Building2,   a: results.metrics.brandValue[0], b: results.metrics.brandValue[1] },
                { label: 'Safety', icon: ShieldAlert,a: results.metrics.safeRisk[0], b: results.metrics.safeRisk[1] },
              ].map((m, i) => (
                <div key={i} className="bg-slate-50 p-3 rounded-lg border border-slate-100 text-center">
                  <div className="flex justify-center mb-1 text-slate-400"><m.icon className="w-4 h-4" /></div>
                  <div className="text-xs font-semibold text-slate-500 uppercase">{m.label}</div>
                  <div className="mt-1 flex justify-center gap-2 items-center text-sm">
                    <span className="font-bold text-indigo-600">{m.a.toFixed(0)}</span>
                    <span className="text-slate-300">/</span>
                    <span className="font-bold text-sky-500">{m.b.toFixed(0)}</span>
                  </div>
                </div>
              ))}
            </div>

          </div>

          {/* AI Verdict Panel */}
          <div className="w-full bg-white rounded-xl shadow-lg border border-slate-200 p-1 flex flex-col overflow-hidden relative">
            
            {/* Background effects */}
            <div className="absolute top-0 right-0 -mt-10 -mr-10 w-40 h-40 bg-blue-100 rounded-full blur-[80px] opacity-60"></div>
            
            <div className="bg-white/50 backdrop-blur-xl h-full rounded-[10px] p-6 flex flex-col relative z-10">
              <div className="flex items-center gap-3 mb-6">
                <div className="p-2 bg-blue-50 rounded-lg text-blue-600">
                  <Sparkles className="w-6 h-6" />
                </div>
                <h3 className="text-xl font-bold text-blue-600 tracking-tight">AI Verdict</h3>
              </div>

              <div className="flex-1 prose prose-blue prose-sm max-w-none">
                {results.verdict && results.verdict.split('\n\n').map((paragraph, idx) => (
                   <p key={idx} className="text-black leading-relaxed pt-2"
                      // Safely render the markdown-style bold tags
                      dangerouslySetInnerHTML={{ __html: paragraph.replace(/\*\*(.*?)\*\*/g, '<strong class="text-blue-800 font-bold">$1</strong>') }}
                   />
                ))}
              </div>

              {/* Final Score Showdown removed and placed at the top of the results */}

            </div>
          </div>

        </div>
      )}
    </div>
  );
}
