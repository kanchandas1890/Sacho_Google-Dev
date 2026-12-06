import React from 'react';
import { CheckCircle2, XCircle, AlertTriangle, HelpCircle } from 'lucide-react';

const VERDICT_CONFIG = {
  TRUE: {
    label: 'TRUE',
    nepaliLabel: 'साँचो (TRUE)',
    badgeClass: 'bg-emerald-50 text-emerald-800 border-emerald-300',
    indicatorClass: 'bg-emerald-600',
    icon: CheckCircle2,
    description: 'Directly supported by verified primary or corroborated sources.',
  },
  FALSE: {
    label: 'FALSE',
    nepaliLabel: 'गलत (FALSE)',
    badgeClass: 'bg-rose-50 text-rose-800 border-rose-300',
    indicatorClass: 'bg-rose-600',
    icon: XCircle,
    description: 'Contradicted by authoritative evidence or official records.',
  },
  MISLEADING: {
    label: 'MISLEADING',
    nepaliLabel: 'भ्रामक (MISLEADING)',
    badgeClass: 'bg-amber-50 text-amber-900 border-amber-300',
    indicatorClass: 'bg-amber-600',
    icon: AlertTriangle,
    description: 'Contains partial truths mixed with inaccurate conclusions, false context, or exaggerated scope.',
  },
  UNVERIFIED: {
    label: 'UNVERIFIED',
    nepaliLabel: 'अपुष्ट (UNVERIFIED)',
    badgeClass: 'bg-slate-100 text-slate-800 border-slate-300',
    indicatorClass: 'bg-slate-500',
    icon: HelpCircle,
    description: 'Insufficient verifiable public evidence available. Lack of evidence is never treated as disproof.',
  },
};

/**
 * Renders a standard, epistemic-compliant verdict badge
 * Allowed Verdicts: TRUE | FALSE | MISLEADING | UNVERIFIED
 */
export default function VerdictBadge({
  verdict = 'UNVERIFIED',
  size = 'md',
  isNepali = false,
  showDescription = false,
}) {
  const normVerdict = (verdict || 'UNVERIFIED').toUpperCase();
  const config = VERDICT_CONFIG[normVerdict] || VERDICT_CONFIG.UNVERIFIED;
  const IconComponent = config.icon;

  const sizeClasses = {
    sm: 'text-xs px-2.5 py-0.5 tracking-wider gap-1.5',
    md: 'text-sm px-3.5 py-1 tracking-wider gap-2',
    lg: 'text-base px-4 py-1.5 font-bold tracking-wider gap-2.5',
  };

  const iconSizes = {
    sm: 'w-3.5 h-3.5',
    md: 'w-4 h-4',
    lg: 'w-5 h-5',
  };

  return (
    <div className="inline-flex flex-col">
      <span
        role="status"
        aria-label={`Verdict: ${config.label}`}
        className={`inline-flex items-center font-semibold rounded-md border shadow-sm transition-colors ${config.badgeClass} ${sizeClasses[size] || sizeClasses.md}`}
      >
        <IconComponent className={`${iconSizes[size] || iconSizes.md} flex-shrink-0`} aria-hidden="true" />
        <span>{isNepali ? config.nepaliLabel : config.label}</span>
      </span>
      {showDescription && (
        <p className="mt-1 text-xs text-slate-500 max-w-sm">
          {config.description}
        </p>
      )}
    </div>
  );
}
