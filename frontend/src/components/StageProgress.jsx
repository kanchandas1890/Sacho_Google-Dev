import React from 'react';
import { Loader2, CheckCircle2, Clock } from 'lucide-react';

/**
 * Seven-step investigation workflow progress stepper:
 * Stages: queued -> extracting -> researching -> analyzing -> reporting -> done
 * Driven ONLY by the real stage field. Never shows simulated fake progress.
 */
const PIPELINE_STAGES = [
  {
    key: 'extracting',
    title: 'Extracting claims',
    nepaliTitle: 'दाबी पहिचान (Extracting)',
    desc: 'Normalizing input and identifying verifiable factual claims via Gemini.',
  },
  {
    key: 'researching',
    title: 'Researching sources',
    nepaliTitle: 'स्रोत अनुसन्धान (Researching)',
    desc: 'Querying trusted Nepali and international archives with provenance checks.',
  },
  {
    key: 'analyzing',
    title: 'Analyzing evidence',
    nepaliTitle: 'प्रमाण विश्लेषण (Analyzing)',
    desc: 'Evaluating source stance (supporting, contradicting, contextual, inconclusive).',
  },
  {
    key: 'reporting',
    title: 'Synthesizing report',
    nepaliTitle: 'प्रतिवेदन तयारी (Reporting)',
    desc: 'Formulating verdicts (TRUE, FALSE, MISLEADING, UNVERIFIED) and confidence assessment.',
  },
];

export default function StageProgress({ currentStage = 'queued', isNepali = false }) {
  // Mapping stage indices
  const stageOrder = ['queued', 'extracting', 'researching', 'analyzing', 'reporting', 'done'];
  const currentIndex = stageOrder.indexOf(currentStage);

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-6 sm:p-8 shadow-sm">
      <div className="flex items-center justify-between pb-4 border-b border-slate-100 mb-6">
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            {isNepali ? 'अनुसन्धान प्रगति विवरण' : 'Investigation In Progress'}
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Progress is strictly driven by the backend state machine. Stage updates refresh automatically.
          </p>
        </div>
        <div className="flex items-center gap-1.5 px-3 py-1 bg-blue-50 text-blue-700 border border-blue-200 rounded-full text-xs font-mono font-medium">
          <Loader2 className="w-3.5 h-3.5 animate-spin" />
          <span>stage: {currentStage}</span>
        </div>
      </div>

      <div className="space-y-6">
        {PIPELINE_STAGES.map((step, idx) => {
          // step.key matches index in stageOrder (1 to 4)
          const stepIndex = stageOrder.indexOf(step.key);
          const isDone = currentIndex > stepIndex || currentStage === 'done';
          const isInProgress = currentStage === step.key;
          const isPending = currentIndex < stepIndex;

          return (
            <div key={step.key} className="flex items-start gap-4">
              {/* Stepper icon indicator */}
              <div className="flex flex-col items-center flex-shrink-0 mt-0.5">
                <div
                  className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-all ${
                    isDone
                      ? 'bg-emerald-600 text-white'
                      : isInProgress
                      ? 'bg-blue-600 text-white ring-4 ring-blue-100'
                      : 'bg-slate-100 text-slate-400 border border-slate-200'
                  }`}
                >
                  {isDone ? (
                    <CheckCircle2 className="w-4 h-4" />
                  ) : isInProgress ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <span>{idx + 1}</span>
                  )}
                </div>
                {idx < PIPELINE_STAGES.length - 1 && (
                  <div
                    className={`w-0.5 h-8 my-1 transition-colors ${
                      isDone ? 'bg-emerald-500' : 'bg-slate-200'
                    }`}
                  />
                )}
              </div>

              {/* Step info */}
              <div className="pt-0.5">
                <h4
                  className={`text-sm font-semibold transition-colors ${
                    isInProgress
                      ? 'text-blue-900 font-bold'
                      : isDone
                      ? 'text-slate-900'
                      : 'text-slate-400'
                  }`}
                >
                  {isNepali ? step.nepaliTitle : step.title}
                  {isInProgress && (
                    <span className="ml-2 text-xs font-normal text-blue-600 animate-pulse">
                      (active)
                    </span>
                  )}
                </h4>
                <p
                  className={`text-xs mt-0.5 transition-colors ${
                    isInProgress || isDone ? 'text-slate-600' : 'text-slate-400'
                  }`}
                >
                  {step.desc}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
