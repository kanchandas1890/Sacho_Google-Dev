import React from 'react';
import { FileText, Link2, Image, ShieldAlert, ArrowRight, Loader2 } from 'lucide-react';

export default function ClaimInput({
  activeTab,
  onTabChange,
  inputVal,
  onInputChange,
  onSubmit,
  isSubmitting = false,
  language,
  validationError = '',
}) {
  const isNepali = language === 'ne';

  return (
    <div className="w-full bg-white rounded-xl border border-slate-200/80 shadow-sm p-6 sm:p-8">
      {/* Input Mode Tabs */}
      <div className="flex items-center border-b border-slate-200 mb-6 gap-2" role="tablist" aria-label="Investigation Input Types">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'text'}
          onClick={() => onTabChange('text')}
          className={`flex items-center gap-2 pb-3 px-3 border-b-2 text-sm font-medium transition-colors ${
            activeTab === 'text'
              ? 'border-slate-900 text-slate-900 font-semibold'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <FileText className="w-4 h-4" />
          <span>{isNepali ? 'पाठ (Text)' : 'Text'}</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'url'}
          onClick={() => onTabChange('url')}
          className={`flex items-center gap-2 pb-3 px-3 border-b-2 text-sm font-medium transition-colors ${
            activeTab === 'url'
              ? 'border-slate-900 text-slate-900 font-semibold'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <Link2 className="w-4 h-4" />
          <span>{isNepali ? 'वेब लिङ्क (URL)' : 'URL'}</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={false}
          disabled
          aria-disabled="true"
          className="flex items-center gap-2 pb-3 px-3 border-b-2 border-transparent text-sm font-medium text-slate-400 cursor-not-allowed opacity-60"
          title="Image & screenshot upload investigation coming soon"
        >
          <Image className="w-4 h-4" />
          <span>{isNepali ? 'तस्बिर (Image)' : 'Image'}</span>
          <span className="text-[10px] uppercase font-bold tracking-wider px-1.5 py-0.5 bg-slate-100 text-slate-500 rounded border border-slate-200">
            Coming soon
          </span>
        </button>
      </div>

      <form onSubmit={onSubmit} className="space-y-4">
        {activeTab === 'url' ? (
          <div>
            <label htmlFor="claim-url-input" className="block text-sm font-medium text-slate-700 mb-1.5">
              {isNepali ? 'जाँच गर्नुपर्ने समाचार वा पृष्ठको वेब लिङ्क (URL):' : 'Enter the article or web page URL to investigate:'}
            </label>
            <input
              id="claim-url-input"
              type="url"
              value={inputVal}
              onChange={(e) => onInputChange(e.target.value)}
              disabled={isSubmitting}
              placeholder="https://example.com/news-article"
              className={`w-full rounded-lg border p-3.5 text-sm leading-relaxed text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-900 focus:border-slate-900 transition-all ${
                validationError ? 'border-rose-400 bg-rose-50/20' : 'border-slate-300 bg-white hover:border-slate-400'
              }`}
            />
            <div className="mt-1 flex items-center justify-between text-xs text-slate-500">
              <span>Only public http:// or https:// URLs (ports 80/443) are accepted.</span>
              {validationError && (
                <span className="text-rose-600 font-medium">{validationError}</span>
              )}
            </div>
          </div>
        ) : (
          <div>
            <label htmlFor="claim-textarea" className="block text-sm font-medium text-slate-700 mb-1.5">
              {isNepali ? 'जाँच गर्नुपर्ने दाबी वा समाचार पाठ:' : 'Enter the claim, news snippet, or social post to investigate:'}
            </label>
            <div className="relative">
              <textarea
                id="claim-textarea"
                rows={5}
                value={inputVal}
                onChange={(e) => onInputChange(e.target.value)}
                disabled={isSubmitting}
                placeholder={
                  isNepali
                    ? 'उदाहरण: आगामी वैशाख १ गतेदेखि नेपालभरि सवारी चालक अनुमतिपत्र नवीकरण दस्तुर पूर्ण रूपमा निःशुल्क गरिएको छ रे...'
                    : 'e.g., The Government of Nepal has declared a 3-day nationwide public holiday starting tomorrow for a solar eclipse...'
                }
                className={`w-full rounded-lg border p-3.5 text-sm leading-relaxed text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-900 focus:border-slate-900 transition-all ${
                  validationError ? 'border-rose-400 bg-rose-50/20' : 'border-slate-300 bg-white hover:border-slate-400'
                }`}
              />
            </div>
            <div className="mt-1 flex items-center justify-between text-xs text-slate-500">
              <span>{inputVal.trim().length} characters (minimum 10 characters required)</span>
              {validationError && (
                <span className="text-rose-600 font-medium">{validationError}</span>
              )}
            </div>
          </div>
        )}

        {/* Privacy Note */}
        <div className="flex items-start gap-2.5 p-3 rounded-lg bg-amber-50/70 border border-amber-200/80 text-amber-900 text-xs leading-relaxed">
          <ShieldAlert className="w-4 h-4 flex-shrink-0 text-amber-700 mt-0.5" aria-hidden="true" />
          <div>
            <strong className="font-semibold text-amber-950">Privacy Notice: </strong>
            Submitted text and screenshots are securely transmitted to Google's Gemini API for claim extraction and research verification. Please avoid submitting personal identifiable information (PII), private conversations, or confidential credentials.
          </div>
        </div>

        {/* Submit Actions */}
        <div className="pt-2 flex flex-col sm:flex-row items-stretch sm:items-center justify-end gap-3">
          <button
            type="submit"
            disabled={isSubmitting || !inputVal.trim()}
            className="inline-flex items-center justify-center gap-2 px-6 py-2.5 bg-slate-900 text-white text-sm font-medium rounded-lg hover:bg-slate-800 active:bg-slate-950 focus:outline-none focus:ring-2 focus:ring-slate-900 focus:ring-offset-2 disabled:opacity-40 disabled:cursor-not-allowed shadow-sm transition-all"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>{isNepali ? 'अनुसन्धान सुरू हुँदैछ...' : 'Initiating investigation...'}</span>
              </>
            ) : (
              <>
                <span>{isNepali ? 'दाबी अनुसन्धान गर्नुहोस्' : 'Investigate claim'}</span>
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
