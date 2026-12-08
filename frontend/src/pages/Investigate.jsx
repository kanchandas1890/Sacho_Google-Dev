import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import ClaimInput from '../components/ClaimInput';
import LanguageSelect from '../components/LanguageSelect';
import { submitInvestigation } from '../services/api';
import { AlertCircle, HelpCircle } from 'lucide-react';

export default function Investigate() {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('text');
  const [inputVal, setInputVal] = useState('');
  const [imageFile, setImageFile] = useState(null);
  const [language, setLanguage] = useState('en');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [validationError, setValidationError] = useState('');
  const [serverError, setServerError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setValidationError('');
    setServerError('');

    if (activeTab === 'image') {
      if (!imageFile) {
        setValidationError('Please select a JPEG, PNG, or WebP image (max 5 MB).');
        return;
      }
    } else {
      const trimmed = inputVal.trim();
      if (!trimmed) {
        setValidationError(
          activeTab === 'url'
            ? 'Please enter a URL to investigate.'
            : 'Please enter a claim or text snippet to investigate.'
        );
        return;
      }

      if (activeTab === 'url') {
        if (!/^https?:\/\/.+/i.test(trimmed)) {
          setValidationError('Please enter a valid http:// or https:// URL.');
          return;
        }
      } else if (trimmed.length < 10) {
        setValidationError('Please provide at least 10 characters for a verifiable claim.');
        return;
      }
    }

    try {
      setIsSubmitting(true);
      const res = await submitInvestigation(
        activeTab === 'image'
          ? { input_type: 'image', file: imageFile, language }
          : { input_type: activeTab, original_input: inputVal.trim(), language }
      );

      if (res && res.investigation_id) {
        navigate(`/investigation/${res.investigation_id}`);
      } else {
        throw new Error('Server did not return a valid investigation identifier.');
      }
    } catch (err) {
      console.error('Submission failed:', err);
      setServerError(err.message || 'Failed to submit investigation. Please verify connection.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-8 py-4 sm:py-6">
      {/* Top Header & Language Control */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            {language === 'ne' ? 'नयाँ दाबी अनुसन्धान' : 'New Investigation'}
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
            {language === 'ne'
              ? 'शंकास्पद समाचार वा सामाजिक सञ्जालमा आएका दाबीहरूको निष्पक्ष प्रमाणीकरण'
              : 'Submit claims, viral forwards, or unconfirmed statements for epistemic analysis.'}
          </p>
        </div>

        <div>
          <LanguageSelect
            value={language}
            onChange={(newLang) => setLanguage(newLang)}
            disabled={isSubmitting}
          />
        </div>
      </div>

      {serverError && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-lg text-rose-800 text-sm flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5 text-rose-600" />
          <div className="space-y-2">
            <div>
              <strong>Error: </strong>
              <span>{serverError}</span>
            </div>
            {activeTab !== 'text' && (
              <button
                type="button"
                onClick={() => {
                  setActiveTab('text');
                  setServerError('');
                  setValidationError('');
                }}
                className="text-xs font-semibold underline text-rose-900 hover:text-rose-950"
              >
                Switch to Text tab and paste the claim instead
              </button>
            )}
          </div>
        </div>
      )}

      {/* Main Form Component */}
      <ClaimInput
        activeTab={activeTab}
        onTabChange={(tab) => {
          setActiveTab(tab);
          setValidationError('');
          setServerError('');
        }}
        inputVal={inputVal}
        onInputChange={(val) => {
          setInputVal(val);
          if (validationError && val.trim().length >= 10) {
            setValidationError('');
          }
        }}
        imageFile={imageFile}
        onImageChange={setImageFile}
        onValidationError={setValidationError}
        onSubmit={handleSubmit}
        isSubmitting={isSubmitting}
        language={language}
        validationError={validationError}
      />

      {/* Quick Example Suggestions */}
      <div className="bg-slate-50 border border-slate-200/80 rounded-xl p-5 space-y-3">
        <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
          <HelpCircle className="w-3.5 h-3.5" />
          <span>Try an example claim:</span>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => {
              setLanguage('en');
              setInputVal(
                "Nepal's standard time is 5 hours and 45 minutes ahead of Coordinated Universal Time (UTC+05:45)."
              );
            }}
            className="text-xs bg-white text-slate-700 px-3 py-1.5 rounded-md border border-slate-200 hover:border-slate-400 hover:bg-slate-100/50 text-left transition-colors"
          >
            Nepal Standard Time offset (UTC+05:45)
          </button>
          <button
            type="button"
            onClick={() => {
              setLanguage('en');
              setInputVal(
                'The Government of Nepal has declared a 3-day nationwide public holiday starting tomorrow for an unscheduled solar eclipse.'
              );
            }}
            className="text-xs bg-white text-slate-700 px-3 py-1.5 rounded-md border border-slate-200 hover:border-slate-400 hover:bg-slate-100/50 text-left transition-colors"
          >
            Solar eclipse 3-day holiday
          </button>
          <button
            type="button"
            onClick={() => {
              setLanguage('ne');
              setInputVal(
                'आगामी वैशाख १ गतेदेखि नेपालभरि सवारी चालक अनुमतिपत्र (लाइसेन्स) नवीकरण दस्तुर पूर्ण रूपमा निःशुल्क गरिएको छ।'
              );
            }}
            className="text-xs bg-white text-slate-700 px-3 py-1.5 rounded-md border border-slate-200 hover:border-slate-400 hover:bg-slate-100/50 text-left transition-colors font-nepali"
          >
            सवारी चालक अनुमतिपत्र नवीकरण निःशुल्क (नेपाली)
          </button>
        </div>
      </div>
    </div>
  );
}
