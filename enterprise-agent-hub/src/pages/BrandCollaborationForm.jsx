import React, { useState } from 'react';
import { Building2, Globe, Briefcase, DollarSign, Calendar, Target, CheckCircle, AlertCircle, Loader2 } from 'lucide-react';
import LogoImg from "../assets/Logo.png";

export default function BrandCollaborationForm() {
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState({ type: '', message: '' });

  const [formData, setFormData] = useState({
    targetCompanyUuid: '',
    brandName: '',
    website: '',
    industry: '',
    offerPayment: '',
    offerDeliverables: '',
    offerTimeline: '',
    campaignPlatform: '',
    campaignTargetAudience: ''
  });

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setStatus({ type: '', message: '' });

    try {
      // Shape the payload correctly
      const payload = {
        targetCompanyUuid: formData.targetCompanyUuid,
        brandName: formData.brandName,
        website: formData.website,
        industry: formData.industry,
        offer: {
          payment: formData.offerPayment,
          deliverables: formData.offerDeliverables,
          timeline: Number(formData.offerTimeline) || 0
        },
        campaign: {
          platform: formData.campaignPlatform,
          targetAudience: formData.campaignTargetAudience
        }
      };

      const response = await fetch('/api/collab/submit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Failed to submit proposal');
      }

      setStatus({ type: 'success', message: 'Your collaboration proposal has been successfully submitted! We will review it shortly.' });
      setFormData({
        targetCompanyUuid: '', brandName: '', website: '', industry: '',
        offerPayment: '', offerDeliverables: '', offerTimeline: '',
        campaignPlatform: '', campaignTargetAudience: ''
      });

    } catch (err) {
      setStatus({ type: 'error', message: err.message });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col py-12 px-4 sm:px-6 lg:px-8 font-sans">
      <div className="sm:mx-auto sm:w-full sm:max-w-2xl">
        <div className="flex justify-center mb-6">
          <img src={LogoImg} alt="Logo" className="w-16 h-16 rounded-2xl shadow-lg ring-1 ring-slate-900/5" />
        </div>
        <h2 className="text-center text-3xl font-extrabold tracking-tight text-slate-900">
          Submit a Collaboration Request
        </h2>
        <p className="mt-2 text-center text-sm text-slate-500 max-w-lg mx-auto">
          Propose a brand partnership through the Enterprise Agent Hub network. Our AI mediator will intelligently analyze your offer and match it to the target brand.
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-2xl animate-in slide-in-from-bottom-4 duration-500">
        <div className="bg-white py-8 px-4 shadow-xl shadow-slate-200/50 sm:rounded-2xl sm:px-10 border border-slate-100">
          
          {status.message && (
            <div className={`mb-6 p-4 rounded-xl flex items-start gap-3 ${
              status.type === 'success' ? 'bg-green-50 text-green-800 border-l-4 border-green-500' : 'bg-red-50 text-red-800 border-l-4 border-red-500'
            }`}>
              {status.type === 'success' ? <CheckCircle className="w-5 h-5 shrink-0" /> : <AlertCircle className="w-5 h-5 shrink-0" />}
              <p className="text-sm font-medium">{status.message}</p>
            </div>
          )}

          <form className="space-y-8" onSubmit={handleSubmit}>
            
            {/* 0. Target Company */}
            <div className="bg-indigo-50 border border-indigo-200 rounded-xl p-5 mb-2">
              <h3 className="text-base font-semibold text-indigo-900 mb-3 flex items-center gap-2">
                <Target className="w-4 h-4 text-indigo-600" />
                Target Company
              </h3>
              <label className="block text-sm font-medium text-indigo-800 mb-1">
                Company UUID <span className="text-red-500">*</span>
              </label>
              <input
                type="text"
                name="targetCompanyUuid"
                required
                value={formData.targetCompanyUuid}
                onChange={handleChange}
                className="block w-full rounded-lg border-indigo-300 border py-2.5 px-3 font-mono text-sm shadow-sm focus:border-indigo-500 focus:ring-indigo-500"
                placeholder="e.g. 4f1a2b3c-xxxx-xxxx-xxxx-xxxxxxxx"
              />
              <p className="mt-1.5 text-xs text-indigo-600">Enter the unique Company UUID shared by the brand you wish to collaborate with.</p>
            </div>

            {/* 1. Brand Profile */}
            <div>
              <h3 className="text-lg font-semibold text-slate-900 mb-4 flex items-center gap-2 border-b border-slate-100 pb-2">
                <Building2 className="w-5 h-5 text-indigo-500" />
                Brand Profile
              </h3>
              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
                <div className="sm:col-span-2">
                  <label className="block text-sm font-medium text-slate-700">Brand Name</label>
                  <input type="text" name="brandName" required value={formData.brandName} onChange={handleChange}
                    className="mt-1 block w-full rounded-lg border-slate-300 border py-2.5 px-3 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm"
                    placeholder="Acme Corp" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700">Website</label>
                  <div className="mt-1 relative rounded-lg shadow-sm">
                    <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                      <Globe className="h-4 w-4 text-slate-400" />
                    </div>
                    <input type="url" name="website" required value={formData.website} onChange={handleChange}
                      className="block w-full rounded-lg border-slate-300 border py-2.5 pl-10 pr-3 focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm"
                      placeholder="https://example.com" />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700">Industry</label>
                  <input type="text" name="industry" required value={formData.industry} onChange={handleChange}
                    className="mt-1 block w-full rounded-lg border-slate-300 border py-2.5 px-3 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm"
                    placeholder="e.g. Technology, Fashion, Finance" />
                </div>
              </div>
            </div>

            {/* 2. Proposal Offer */}
            <div>
              <h3 className="text-lg font-semibold text-slate-900 mb-4 flex items-center gap-2 border-b border-slate-100 pb-2">
                <Briefcase className="w-5 h-5 text-indigo-500" />
                Collaboration Offer
              </h3>
              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
                <div>
                  <label className="block text-sm font-medium text-slate-700">Proposed Budget / Payment</label>
                  <div className="mt-1 relative rounded-lg shadow-sm">
                    <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                      <DollarSign className="h-4 w-4 text-slate-400" />
                    </div>
                    <input type="text" name="offerPayment" required value={formData.offerPayment} onChange={handleChange}
                      className="block w-full rounded-lg border-slate-300 border py-2.5 pl-10 pr-3 focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm"
                      placeholder="e.g. 5000 or 'Negotiable'" />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700">Timeline (Days)</label>
                  <div className="mt-1 relative rounded-lg shadow-sm">
                    <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                      <Calendar className="h-4 w-4 text-slate-400" />
                    </div>
                    <input type="number" min="1" name="offerTimeline" required value={formData.offerTimeline} onChange={handleChange}
                      className="block w-full rounded-lg border-slate-300 border py-2.5 pl-10 pr-3 focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm"
                      placeholder="e.g. 30" />
                  </div>
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-sm font-medium text-slate-700">Expected Deliverables</label>
                  <textarea name="offerDeliverables" rows={3} required value={formData.offerDeliverables} onChange={handleChange}
                    className="mt-1 block w-full rounded-lg border-slate-300 border py-2.5 px-3 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm"
                    placeholder="What exactly are you offering? (e.g. 2 Dedicated YouTube Integration videos, 3 Instagram Posts)" />
                </div>
              </div>
            </div>

            {/* 3. Campaign Specs */}
            <div>
              <h3 className="text-lg font-semibold text-slate-900 mb-4 flex items-center gap-2 border-b border-slate-100 pb-2">
                <Target className="w-5 h-5 text-indigo-500" />
                Campaign Specifics
              </h3>
              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
                <div>
                  <label className="block text-sm font-medium text-slate-700">Primary Platform</label>
                  <input type="text" name="campaignPlatform" required value={formData.campaignPlatform} onChange={handleChange}
                    className="mt-1 block w-full rounded-lg border-slate-300 border py-2.5 px-3 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm"
                    placeholder="e.g. Instagram, YouTube, Newsletter" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700">Target Audience Match</label>
                  <input type="text" name="campaignTargetAudience" required value={formData.campaignTargetAudience} onChange={handleChange}
                    className="mt-1 block w-full rounded-lg border-slate-300 border py-2.5 px-3 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm"
                    placeholder="e.g. 18-25 Tech Enthusiasts" />
                </div>
              </div>
            </div>

            <div>
              <button
                type="submit"
                disabled={loading}
                className="w-full flex justify-center items-center gap-2 py-3 px-4 border border-transparent rounded-xl shadow-sm text-sm font-bold text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 transition-colors disabled:opacity-50"
              >
                {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : null}
                {loading ? 'Submitting to AI Routing...' : 'Submit Collaboration Proposal'}
              </button>
            </div>
            
          </form>
        </div>
      </div>
    </div>
  );
}
