import React, { useEffect, useState } from 'react';
import { FileText, Link2, Image, ShieldAlert, ArrowRight, Loader2, Upload, X } from 'lucide-react';

const ALLOWED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const MAX_IMAGE_BYTES = 5 * 1024 * 1024;

export default function ClaimInput({
  activeTab,
  onTabChange,
  inputVal,
  onInputChange,
  imageFile,
  onImageChange,
  onValidationError,
  onSubmit,
  isSubmitting = false,
  language,
  validationError = '',
}) {
  const isNepali = language === 'ne';
  const [previewUrl, setPreviewUrl] = useState(null);

  useEffect(() => {
    if (!imageFile) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(imageFile);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [imageFile]);

  const handleFileSelect = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
      onImageChange?.(null);
      onValidationError?.('Only JPEG, PNG, and WebP images are supported.');
      return;
    }
    if (file.size === 0) {
      onImageChange?.(null);
      onValidationError?.('The selected image file is empty.');
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      onImageChange?.(null);
      onValidationError?.('Image exceeds the 5 MB maximum size limit.');
      return;
    }

    onValidationError?.('');
    onImageChange?.(file);
  };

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
          aria-selected={activeTab === 'image'}
          onClick={() => onTabChange('image')}
          className={`flex items-center gap-2 pb-3 px-3 border-b-2 text-sm font-medium transition-colors ${
            activeTab === 'image'
              ? 'border-slate-900 text-slate-900 font-semibold'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <Image className="w-4 h-4" />
          <span>{isNepali ? 'तस्बिर (Image)' : 'Image'}</span>
        </button>
      </div>

      <form onSubmit={onSubmit} className="space-y-4">
        {activeTab === 'image' ? (
          <div className="space-y-3">
            <label className="block text-sm font-medium text-slate-700">
              {isNepali
                ? 'जाँच गर्नुपर्ने समाचार वा पोस्टको स्क्रिनसट अपलोड गर्नुहोस्:'
                : 'Upload a screenshot or image containing the claim (JPEG, PNG, WebP, max 5 MB):'}
            </label>

            {!imageFile ? (
              <label
                htmlFor="claim-image-input"
                className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 hover:border-slate-400 rounded-lg p-8 cursor-pointer bg-slate-50/50 transition-colors"
              >
                <Upload className="w-7 h-7 text-slate-400 mb-2" />
                <span className="text-sm font-medium text-slate-700">
                  Click to choose an image file
                </span>
                <span className="text-xs text-slate-500 mt-1">
                  JPEG, PNG, or WebP up to 5 MB
                </span>
                <input
                  id="claim-image-input"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={handleFileSelect}
                  disabled={isSubmitting}
                  className="hidden"
                />
              </label>
            ) : (
              <div className="relative border border-slate-200 rounded-lg p-3 bg-slate-50">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-mono text-slate-600 truncate max-w-xs">
                    {imageFile.name} ({(imageFile.size / 1024).toFixed(1)} KB)
                  </span>
                  <button
                    type="button"
                    onClick={() => onImageChange?.(null)}
                    disabled={isSubmitting}
                    className="inline-flex items-center gap-1 text-xs text-rose-600 hover:text-rose-800 font-medium"
                  >
                    <X className="w-3.5 h-3.5" />
                    <span>Remove</span>
                  </button>
                </div>
                {previewUrl && (
                  <img
                    src={previewUrl}
                    alt="Uploaded claim preview"
                    className="max-h-64 mx-auto rounded border border-slate-200 object-contain"
                  />
                )}
              </div>
            )}

            {validationError && (
              <p className="text-xs text-rose-600 font-medium">{validationError}</p>
            )}
          </div>
        ) : activeTab === 'url' ? (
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
            {activeTab === 'image'
              ? 'Uploaded images are processed by third-party AI services to extract text for verification. Please avoid uploading personal data, private conversations, or sensitive credentials.'
              : 'Submitted text and URLs are processed by third-party AI services for claim extraction and research verification. Please avoid submitting personal identifiable information (PII), private conversations, or confidential credentials.'}
          </div>
        </div>

        {/* Submit Actions */}
        <div className="pt-2 flex flex-col sm:flex-row items-stretch sm:items-center justify-end gap-3">
          <button
            type="submit"
            disabled={isSubmitting || (activeTab === 'image' ? !imageFile : !inputVal.trim())}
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
