import React from 'react';
import { ExternalLink, Calendar, Check, AlertCircle, Bookmark } from 'lucide-react';

const STANCE_BADGES = {
  supporting: {
    label: 'Supporting',
    classes: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  },
  contradicting: {
    label: 'Contradicting',
    classes: 'bg-rose-50 text-rose-800 border-rose-200',
  },
  contextual: {
    label: 'Contextual',
    classes: 'bg-blue-50 text-blue-800 border-blue-200',
  },
  inconclusive: {
    label: 'Inconclusive',
    classes: 'bg-slate-100 text-slate-700 border-slate-200',
  },
};

/**
 * Format ISO datetime cleanly
 */
function formatDate(isoString) {
  if (!isoString) return 'date unavailable';
  try {
    const d = new Date(isoString);
    if (isNaN(d.getTime())) return 'date unavailable';
    return d.toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  } catch {
    return 'date unavailable';
  }
}

function getSourceTypeLabel(sourceTier, sourceType, isNepali) {
  if (sourceTier === 'official_gov') {
    return isNepali ? 'आधिकारिक सरकारी स्रोत' : 'Official Gov Source';
  }
  if (sourceTier === 'reliable_news') {
    return isNepali ? 'स्थापित समाचार / तथ्य-जाँच' : 'Established News / Fact-Check';
  }
  if (sourceTier === 'social_media') {
    return isNepali ? 'सामाजिक सञ्जाल' : 'Social Media';
  }
  if (sourceTier === 'other') {
    return isNepali ? 'अन्य वेब स्रोत' : 'Other Web Source';
  }
  if (sourceType === 'primary') {
    return isNepali ? 'प्राथमिक स्रोत' : 'Primary source';
  }
  return isNepali ? 'द्वितीयक स्रोत' : 'Secondary source';
}

export default function EvidenceCard({ evidence, isNepali = false }) {
  const {
    title,
    source,
    domain,
    url,
    stance = 'inconclusive',
    published_at,
    page_retrieved = false,
    excerpt,
    reason,
    source_type = 'secondary',
    source_tier,
  } = evidence || {};

  const stanceStyle = STANCE_BADGES[stance] || STANCE_BADGES.inconclusive;
  const publishedDateText = formatDate(published_at);
  const displayExcerpt = excerpt && excerpt.trim().length > 0 ? excerpt : 'Excerpt unavailable';
  const sourceTypeLabel = getSourceTypeLabel(source_tier, source_type, isNepali);

  return (
    <article className="bg-white border border-slate-200 rounded-lg p-4 sm:p-5 shadow-sm hover:border-slate-300 transition-colors">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <div className="flex flex-wrap items-center gap-2">
          {/* Stance tag */}
          <span
            className={`inline-flex items-center text-xs font-semibold px-2 py-0.5 rounded border ${stanceStyle.classes}`}
          >
            {stanceStyle.label}
          </span>

          {/* Primary / Secondary / Tier Tag */}
          <span className="inline-flex items-center text-xs text-slate-600 bg-slate-100 px-2 py-0.5 rounded font-mono">
            {sourceTypeLabel}
          </span>
        </div>

        {/* Source domain */}
        <span className="text-xs font-mono text-slate-500 bg-slate-50 px-2 py-0.5 rounded border border-slate-100">
          {domain || 'domain unavailable'}
        </span>
      </div>

      {/* Title with link */}
      <h4 className="text-sm sm:text-base font-semibold text-slate-900 mb-1.5 leading-snug">
        {url ? (
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="group inline-flex items-center gap-1.5 hover:text-blue-700 hover:underline focus:outline-none focus:ring-1 focus:ring-blue-700 rounded"
          >
            <span>{title || 'Untitled Source'}</span>
            <ExternalLink className="w-3.5 h-3.5 opacity-60 group-hover:opacity-100 transition-opacity flex-shrink-0" />
          </a>
        ) : (
          <span>{title || 'Untitled Source'}</span>
        )}
      </h4>

      {/* Source attribution & publication date */}
      <div className="flex flex-wrap items-center text-xs text-slate-500 gap-x-3 gap-y-1 mb-3">
        {source && <span className="font-medium text-slate-700">{source}</span>}
        <span className="flex items-center gap-1">
          <Calendar className="w-3 h-3 text-slate-400" />
          <span>{isNepali ? 'प्रकाशित:' : 'Published:'} {publishedDateText}</span>
        </span>
      </div>

      {/* Retrieved page status alert if false */}
      {!page_retrieved && (
        <div className="mb-3 flex items-start gap-2 p-2.5 bg-amber-50/80 border border-amber-200 rounded text-xs text-amber-900">
          <AlertCircle className="w-4 h-4 flex-shrink-0 text-amber-700 mt-0.5" />
          <span>
            <strong>Note:</strong> This web page was not directly retrieved by the crawler at time of verification (connection timed out, unreachable, or restricted). Evaluated from verified search metadata and citations.
          </span>
        </div>
      )}

      {/* Excerpt quote */}
      <div className="bg-slate-50 border-l-2 border-slate-300 pl-3 py-1.5 pr-2 mb-3 text-xs sm:text-sm text-slate-700 italic leading-relaxed">
        "{displayExcerpt}"
      </div>

      {/* Epistemic reason */}
      {reason && (
        <p className="text-xs text-slate-600 leading-normal">
          <span className="font-semibold text-slate-700">
            {isNepali ? 'निष्कर्षको कारण: ' : 'Reason: '}
          </span>
          {reason}
        </p>
      )}
    </article>
  );
}
