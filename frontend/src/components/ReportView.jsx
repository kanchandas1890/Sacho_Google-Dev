import React from 'react';
import VerdictBadge from './VerdictBadge';
import EvidenceCard from './EvidenceCard';
import { ShieldCheck, AlertCircle, Info, Calendar, FileText, CheckCircle2 } from 'lucide-react';

export default function ReportView({ investigation }) {
  if (!investigation) return null;

  const {
    investigation_id,
    language = 'en',
    original_input,
    claims = [],
    evidence = [],
    summary,
    limitations = [],
    created_at,
  } = investigation;

  const isNepali = language === 'ne';

  // Format date helper
  const formattedDate = created_at
    ? new Date(created_at).toLocaleString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        timeZoneName: 'short',
      })
    : 'Unknown date';

  return (
    <div className="space-y-8">
      {/* Investigation Header */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 sm:p-8 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-100 mb-4">
          <div className="flex items-center gap-2">
            <span className="text-xs uppercase font-mono tracking-wider text-slate-500 font-semibold">
              Investigation ID:
            </span>
            <span className="font-mono text-xs bg-slate-100 text-slate-800 px-2 py-0.5 rounded border border-slate-200">
              {investigation_id}
            </span>
          </div>

          <div className="flex items-center gap-2 text-xs text-slate-500">
            <Calendar className="w-3.5 h-3.5" />
            <span>{formattedDate}</span>
          </div>
        </div>

        {/* Original Input Section */}
        <div className="mb-6">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
            {isNepali ? 'जाँच गरिएको मूल सामग्री (Original Input)' : 'Original Submitted Content'}
          </h2>
          <div className="p-4 bg-slate-50 border border-slate-200/80 rounded-lg text-sm text-slate-900 leading-relaxed font-sans">
            {original_input}
          </div>
        </div>

        {/* Executive Summary */}
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
            {isNepali ? 'अनुसन्धान निष्कर्ष सारांश (Executive Summary)' : 'Executive Summary'}
          </h2>
          <div className="p-4 bg-slate-50/80 border-l-4 border-slate-800 rounded-r-lg text-sm sm:text-base text-slate-800 leading-relaxed">
            {summary}
          </div>
        </div>
      </div>

      {/* Claims Breakdown */}
      <section className="space-y-6">
        <div>
          <h2 className="text-lg font-bold text-slate-900">
            {isNepali ? 'दाबी तथा तथ्य प्रमाणीकरण' : 'Extracted Claims & Verdicts'}
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Each distinct factual statement is evaluated independently against verified sources.
          </p>
        </div>

        {claims.map((claimItem, idx) => {
          // Resolve linked evidence items
          const linkedEvidence = (evidence || []).filter((ev) =>
            (claimItem.evidence_ids || []).includes(ev.id)
          );

          const confidencePct = Math.round((claimItem.confidence ?? 0) * 100);

          return (
            <div
              key={idx}
              className="bg-white border border-slate-200 rounded-xl p-6 sm:p-8 shadow-sm space-y-6"
            >
              {/* Claim Title and Verdict */}
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 pb-4 border-b border-slate-100">
                <div className="space-y-1">
                  <span className="text-xs font-mono font-semibold uppercase text-slate-400">
                    Claim #{idx + 1}
                  </span>
                  <h3 className="text-base sm:text-lg font-bold text-slate-900 leading-snug">
                    "{claimItem.claim}"
                  </h3>
                </div>

                <div className="flex sm:flex-col items-start sm:items-end gap-2 flex-shrink-0">
                  <VerdictBadge verdict={claimItem.verdict} size="lg" isNepali={isNepali} />
                  <div className="text-right">
                    <span className="text-xs text-slate-500 block">System assessment:</span>
                    <span className="font-mono text-xs font-bold text-slate-700 bg-slate-100 px-2 py-0.5 rounded border border-slate-200">
                      {confidencePct}% confidence
                    </span>
                  </div>
                </div>
              </div>

              {/* Explanation */}
              <div>
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">
                  {isNepali ? 'तथ्यगत व्याख्या (Explanation)' : 'Detailed Assessment'}
                </h4>
                <p className="text-sm text-slate-800 leading-relaxed">
                  {claimItem.explanation}
                </p>
              </div>

              {/* Evidence Cards linked to this claim */}
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    {isNepali ? 'संलग्न प्रमाण तथा स्रोतहरू (Cited Evidence)' : 'Cited Evidence & Sources'} ({linkedEvidence.length})
                  </h4>
                  <span className="text-[11px] text-slate-400">Zero fabricated citations</span>
                </div>

                {linkedEvidence.length > 0 ? (
                  <div className="grid grid-cols-1 gap-4">
                    {linkedEvidence.map((ev) => (
                      <EvidenceCard key={ev.id} evidence={ev} isNepali={isNepali} />
                    ))}
                  </div>
                ) : (
                  <div className="p-4 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-500 italic">
                    No individual evidence citations linked to this claim item.
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </section>

      {/* Limitations Section */}
      {limitations && limitations.length > 0 && (
        <section className="bg-white border border-slate-200 rounded-xl p-6 sm:p-8 shadow-sm">
          <div className="flex items-center gap-2 mb-3 text-slate-900 font-semibold text-sm">
            <Info className="w-4 h-4 text-slate-500" />
            <span>Investigation Limitations & Contextual Caveats</span>
          </div>
          <ul className="list-disc pl-5 space-y-1.5 text-xs sm:text-sm text-slate-600">
            {limitations.map((lim, i) => (
              <li key={i}>{lim}</li>
            ))}
          </ul>
        </section>
      )}

      {/* Mandatory AI Assessment Disclaimer */}
      <footer className="p-4 rounded-xl bg-slate-100/80 border border-slate-200 text-slate-600 text-xs leading-relaxed flex items-start gap-3">
        <AlertCircle className="w-4 h-4 flex-shrink-0 text-slate-500 mt-0.5" />
        <div>
          <strong className="text-slate-800">Standard Legal & Epistemic Disclaimer: </strong>
          This report is an automated AI assessment generated using Google Gemini and public web retrieval. It does not constitute a judicial ruling, official government proclamation, or certified legal determination. Citations and excerpts should always be verified directly at their official primary sources.
        </div>
      </footer>
    </div>
  );
}
