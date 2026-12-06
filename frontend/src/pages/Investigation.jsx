import React, { useEffect, useState, useRef } from 'react';
import { useParams, Link } from 'react-router-dom';
import { getInvestigation } from '../services/api';
import StageProgress from '../components/StageProgress';
import ReportView from '../components/ReportView';
import { ArrowLeft, AlertCircle, RefreshCw } from 'lucide-react';

export default function Investigation() {
  const { id } = useParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const timerRef = useRef(null);

  const fetchRecord = async (isInitial = false) => {
    try {
      if (isInitial) setLoading(true);
      const res = await getInvestigation(id);
      setData(res);
      setError(null);
      return res;
    } catch (err) {
      console.error('Failed to fetch investigation:', err);
      setError(err.message || 'Unable to load investigation record.');
      return null;
    } finally {
      if (isInitial) setLoading(false);
    }
  };

  useEffect(() => {
    let isMounted = true;

    // Initial load
    fetchRecord(true).then((initialRecord) => {
      if (!isMounted) return;

      // Check if we need to poll (if status is queued or processing, or stage != done)
      const shouldPoll =
        initialRecord &&
        (initialRecord.status === 'processing' ||
          initialRecord.status === 'queued' ||
          (initialRecord.stage !== 'done' && initialRecord.status !== 'failed'));

      if (shouldPoll) {
        // Polling exactly every 1.5 seconds per specification
        timerRef.current = setInterval(async () => {
          const updated = await fetchRecord(false);
          if (
            updated &&
            (updated.status === 'completed' ||
              updated.status === 'failed' ||
              updated.stage === 'done')
          ) {
            clearInterval(timerRef.current);
          }
        }, 1500);
      }
    });

    return () => {
      isMounted = false;
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
    };
  }, [id]);

  if (loading) {
    return (
      <div className="py-16 text-center space-y-4">
        <div className="inline-flex p-3 rounded-full bg-slate-100 text-slate-600 animate-spin">
          <RefreshCw className="w-6 h-6" />
        </div>
        <p className="text-sm text-slate-500">Loading investigation record...</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="max-w-2xl mx-auto py-12 space-y-4">
        <div className="p-6 bg-rose-50 border border-rose-200 rounded-xl text-rose-900 space-y-3">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
            <h3 className="font-bold text-base">Unable to retrieve investigation</h3>
          </div>
          <p className="text-sm leading-relaxed">
            {error || 'The requested investigation ID does not exist or could not be loaded.'}
          </p>
          <div className="pt-2 flex items-center gap-3">
            <button
              onClick={() => fetchRecord(true)}
              className="px-3.5 py-1.5 bg-rose-900 text-white rounded text-xs font-medium hover:bg-rose-800 transition-colors"
            >
              Retry lookup
            </button>
            <Link
              to="/history"
              className="text-xs text-rose-800 underline hover:text-rose-950 font-medium"
            >
              Return to history
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const isCompleted = data.status === 'completed' || data.stage === 'done';
  const isFailed = data.status === 'failed';
  const isNepali = data.language === 'ne';

  return (
    <div className="max-w-4xl mx-auto space-y-6 py-4 sm:py-6">
      {/* Back button link */}
      <div>
        <Link
          to="/history"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-800 transition-colors"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Back to past investigations</span>
        </Link>
      </div>

      {/* When processing: show StageProgress stepper driven ONLY by real stage field */}
      {!isCompleted && !isFailed && (
        <div className="space-y-6">
          <StageProgress currentStage={data.stage} isNepali={isNepali} />
          <div className="p-4 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-500 flex items-center justify-between">
            <span>State updates poll automatically every 1.5 seconds.</span>
            <span className="font-mono">Current stage: {data.stage}</span>
          </div>
        </div>
      )}

      {/* When failed: show error details */}
      {isFailed && (
        <div className="p-6 bg-rose-50 border border-rose-200 rounded-xl text-rose-900 space-y-3">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
            <h3 className="font-bold text-base">Investigation Failed</h3>
          </div>
          <p className="text-sm leading-relaxed">
            {data.error || 'The investigation failed due to an unrecoverable processing error.'}
          </p>
        </div>
      )}

      {/* When completed: show full ReportView */}
      {isCompleted && <ReportView investigation={data} />}
    </div>
  );
}
