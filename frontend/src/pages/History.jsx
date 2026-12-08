import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getHistory, resetMockData, USE_MOCK } from '../services/api';
import VerdictBadge from '../components/VerdictBadge';
import { History as HistoryIcon, Search, AlertCircle, RefreshCw, RotateCcw, Calendar, ExternalLink } from 'lucide-react';

export default function HistoryPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadHistory = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await getHistory();
      setItems(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error('Failed to load history:', err);
      setError(err.message || 'Failed to load past investigations.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleReset = () => {
    if (confirm('Reset local mock store to default sample investigations?')) {
      resetMockData();
      loadHistory();
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6 py-4 sm:py-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-200">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <HistoryIcon className="w-6 h-6 text-slate-700" />
            <span>Investigation History</span>
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
            Past public investigations and verified factual reports.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {USE_MOCK && (
            <button
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 border border-slate-300 text-slate-600 hover:text-slate-900 rounded-md text-xs font-medium bg-white hover:bg-slate-50 transition-colors shadow-sm"
              title="Reset mock sample fixtures"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Reset mock data</span>
            </button>
          )}
          <Link
            to="/investigate"
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 bg-slate-900 text-white rounded-md text-xs font-medium hover:bg-slate-800 transition-colors shadow-sm"
          >
            <Search className="w-3.5 h-3.5" />
            <span>New investigation</span>
          </Link>
        </div>
      </div>

      {/* Loading state */}
      {loading && (
        <div className="py-16 text-center space-y-3 bg-white border border-slate-200 rounded-xl p-8">
          <div className="inline-flex p-3 rounded-full bg-slate-100 text-slate-600 animate-spin">
            <RefreshCw className="w-6 h-6" />
          </div>
          <p className="text-sm text-slate-500">Loading past investigations...</p>
        </div>
      )}

      {/* Error state */}
      {!loading && error && (
        <div className="p-6 bg-rose-50 border border-rose-200 rounded-xl text-rose-900 space-y-3">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-5 h-5 text-rose-600" />
            <h3 className="font-bold text-base">Failed to fetch investigations</h3>
          </div>
          <p className="text-sm">{error}</p>
          <button
            onClick={loadHistory}
            className="px-3.5 py-1.5 bg-rose-900 text-white rounded text-xs font-medium hover:bg-rose-800 transition-colors"
          >
            Retry
          </button>
        </div>
      )}

      {/* Empty state */}
      {!loading && !error && items.length === 0 && (
        <div className="py-16 text-center bg-white border border-slate-200 rounded-xl p-8 space-y-4">
          <div className="w-12 h-12 rounded-full bg-slate-100 text-slate-400 flex items-center justify-center mx-auto">
            <HistoryIcon className="w-6 h-6" />
          </div>
          <div className="space-y-1">
            <h3 className="text-base font-bold text-slate-800">No investigations recorded yet</h3>
            <p className="text-xs sm:text-sm text-slate-500 max-w-sm mx-auto">
              Submit your first claim or news snippet to start an epistemic fact investigation.
            </p>
          </div>
          <Link
            to="/investigate"
            className="inline-flex items-center gap-2 px-4 py-2 bg-slate-900 text-white text-xs font-medium rounded-lg hover:bg-slate-800 transition-colors"
          >
            <Search className="w-4 h-4" />
            <span>Investigate a claim</span>
          </Link>
        </div>
      )}

      {/* History List */}
      {!loading && !error && items.length > 0 && (
        <div className="space-y-3">
          {items.map((item) => {
            const primaryClaim = item.claims?.[0];
            const verdict = primaryClaim?.verdict || item.first_claim_verdict || 'UNVERIFIED';
            const dateStr = item.created_at
              ? new Date(item.created_at).toLocaleDateString('en-US', {
                  month: 'short',
                  day: 'numeric',
                  year: 'numeric',
                })
              : 'Unknown date';

            return (
              <Link
                key={item.investigation_id}
                to={`/investigation/${item.investigation_id}`}
                className="block bg-white border border-slate-200 hover:border-slate-300 rounded-xl p-5 shadow-sm hover:shadow transition-all group"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <VerdictBadge
                      verdict={verdict}
                      size="sm"
                      isNepali={item.language === 'ne'}
                    />
                    <span className="text-xs font-mono text-slate-400 bg-slate-50 px-2 py-0.5 rounded border border-slate-100">
                      {item.investigation_id}
                    </span>
                    {item.language && (
                      <span className="text-xs uppercase font-medium text-slate-500">
                        {item.language === 'ne' ? 'नेपाली (ne)' : 'English (en)'}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-2 text-xs text-slate-400">
                    <Calendar className="w-3.5 h-3.5" />
                    <span>{dateStr}</span>
                  </div>
                </div>

                <h3 className="text-sm sm:text-base font-semibold text-slate-900 group-hover:text-blue-700 transition-colors line-clamp-2 mb-2">
                  {primaryClaim ? primaryClaim.claim : item.summary || item.original_input || item.investigation_id}
                </h3>

                {(item.summary || item.original_input) && (
                  <p className="text-xs text-slate-500 line-clamp-2 leading-relaxed">
                    {item.summary || item.original_input}
                  </p>
                )}

                <div className="mt-3 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-400">
                  <span>
                    {item.status ? (
                      <>
                        Status: <strong className="font-mono text-slate-600">{item.status}</strong> ({item.stage})
                      </>
                    ) : (
                      'Completed / Saved Record'
                    )}
                  </span>
                  <span className="group-hover:translate-x-0.5 transition-transform text-slate-600 flex items-center gap-1 font-medium">
                    View report &rarr;
                  </span>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
