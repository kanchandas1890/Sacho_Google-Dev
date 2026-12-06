import React from 'react';
import { Languages } from 'lucide-react';

export default function LanguageSelect({ value, onChange, disabled = false }) {
  return (
    <div className="flex items-center gap-2">
      <label htmlFor="language-select" className="flex items-center gap-1.5 text-xs font-medium text-slate-600">
        <Languages className="w-3.5 h-3.5 text-slate-500" aria-hidden="true" />
        <span>Report Language:</span>
      </label>
      <div className="relative inline-block">
        <select
          id="language-select"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          disabled={disabled}
          className="appearance-none bg-white border border-slate-300 text-slate-800 text-xs font-medium rounded-md pl-3 pr-8 py-1.5 hover:border-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-800 focus:border-slate-800 disabled:opacity-50 disabled:bg-slate-100 disabled:cursor-not-allowed shadow-sm transition-all"
        >
          <option value="en">English (en)</option>
          <option value="ne">नेपाली (ne)</option>
        </select>
        <span className="pointer-events-none absolute inset-y-0 right-0 flex items-center pr-2 text-slate-400 text-xs">
          ▼
        </span>
      </div>
    </div>
  );
}
