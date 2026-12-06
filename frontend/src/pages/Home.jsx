import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck, Search, Scale, FileCheck2, ArrowRight, Eye, ShieldAlert } from 'lucide-react';
import VerdictBadge from '../components/VerdictBadge';

export default function Home() {
  return (
    <div className="space-y-12 py-4 sm:py-8">
      {/* Hero Section */}
      <section className="text-center max-w-3xl mx-auto space-y-6">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-slate-100 border border-slate-200 text-slate-700 text-xs font-medium">
          <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
          <span>Transparent Fact Verification for Nepal</span>
        </div>

        <h1 className="text-3xl sm:text-4xl md:text-5xl font-extrabold text-slate-900 tracking-tight leading-tight">
          Know Before You Share.
          <span className="block text-2xl sm:text-3xl font-normal text-slate-600 font-nepali mt-1">
            साँचो हो कि होइन, शेयर गर्नुअघि नै जान्नुहोस्।
          </span>
        </h1>

        <p className="text-base sm:text-lg text-slate-600 leading-relaxed font-normal">
          <strong>Sacho?</strong> is an AI-assisted misinformation investigation platform designed for Nepal. It analyzes viral claims, extracts checkable facts, interrogates authoritative sources with strict provenance, and provides clear epistemic assessments without guessing.
        </p>

        <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
          <Link
            to="/investigate"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3 bg-slate-900 text-white font-medium text-sm rounded-lg hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-900 focus:ring-offset-2 shadow-sm transition-all"
          >
            <Search className="w-4 h-4" />
            <span>Start investigation</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
          <Link
            to="/history"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-3 bg-white text-slate-700 font-medium text-sm rounded-lg border border-slate-300 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-400 shadow-sm transition-all"
          >
            <span>Browse past investigations</span>
          </Link>
        </div>
      </section>

      {/* Epistemic Guardrails Cards */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-6 pt-6">
        <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-3">
          <div className="w-10 h-10 rounded-lg bg-blue-50 text-blue-700 flex items-center justify-center">
            <Scale className="w-5 h-5" />
          </div>
          <h3 className="text-base font-bold text-slate-900">Epistemic Humility</h3>
          <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
            Verdicts are strictly limited to <code className="text-xs bg-slate-100 px-1 py-0.5 rounded">TRUE</code>, <code className="text-xs bg-slate-100 px-1 py-0.5 rounded">FALSE</code>, <code className="text-xs bg-slate-100 px-1 py-0.5 rounded">MISLEADING</code>, or <code className="text-xs bg-slate-100 px-1 py-0.5 rounded">UNVERIFIED</code>. A lack of evidence is never treated as disproof.
          </p>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-3">
          <div className="w-10 h-10 rounded-lg bg-emerald-50 text-emerald-700 flex items-center justify-center">
            <FileCheck2 className="w-5 h-5" />
          </div>
          <h3 className="text-base font-bold text-slate-900">Zero Fabricated Sources</h3>
          <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
            Every cited source documents direct retrieval provenance, domain records, verbatim excerpts, and timestamped retrieval status. We never invent citations or pretend an unread page was read.
          </p>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-3">
          <div className="w-10 h-10 rounded-lg bg-purple-50 text-purple-700 flex items-center justify-center">
            <Eye className="w-5 h-5" />
          </div>
          <h3 className="text-base font-bold text-slate-900">Bilingual Nepal Context</h3>
          <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
            Native support for both Nepali (<span className="font-nepali">नेपाली</span>) and English. Designed to navigate national portals, gazette notices, regional transport rules, and local public discourse accurately.
          </p>
        </div>
      </section>

      {/* Allowed Verdict Standards Showcase */}
      <section className="bg-white border border-slate-200 rounded-xl p-6 sm:p-8 shadow-sm space-y-5">
        <div>
          <h3 className="text-base font-bold text-slate-900">Epistemic Verdict Standards</h3>
          <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
            How Sacho? classifies factual statements according to verified primary and secondary evidence:
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="p-4 rounded-lg bg-slate-50 border border-slate-200/80 space-y-2">
            <VerdictBadge verdict="TRUE" size="sm" />
            <p className="text-xs text-slate-600 leading-relaxed">
              Directly substantiated by corroborated official sources or verified public records.
            </p>
          </div>

          <div className="p-4 rounded-lg bg-slate-50 border border-slate-200/80 space-y-2">
            <VerdictBadge verdict="FALSE" size="sm" />
            <p className="text-xs text-slate-600 leading-relaxed">
              Directly contradicted by credible institutional evidence or authentic public notices.
            </p>
          </div>

          <div className="p-4 rounded-lg bg-slate-50 border border-slate-200/80 space-y-2">
            <VerdictBadge verdict="MISLEADING" size="sm" />
            <p className="text-xs text-slate-600 leading-relaxed">
              Mixes real facts with false extrapolations, distorted figures, or decontextualized timelines.
            </p>
          </div>

          <div className="p-4 rounded-lg bg-slate-50 border border-slate-200/80 space-y-2">
            <VerdictBadge verdict="UNVERIFIED" size="sm" />
            <p className="text-xs text-slate-600 leading-relaxed">
              Public evidence is inconclusive or inaccessible. Explicitly not classified as false.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
