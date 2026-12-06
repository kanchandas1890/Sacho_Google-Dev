import React from 'react';
import { Shield, ExternalLink } from 'lucide-react';

export default function Footer() {
  return (
    <footer className="mt-auto border-t border-slate-200 bg-white text-slate-500 text-xs py-8">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Shield className="w-4 h-4 text-slate-400" />
            <span>
              <strong>Sacho? (Know Before You Share)</strong> — Epistemic Misinformation Investigation Platform for Nepal.
            </span>
          </div>

          <div className="flex items-center gap-4 text-slate-400">
            <span>Powered by Gemini & Public Fact-Checking Standards</span>
            <span>•</span>
            <span className="font-mono text-[11px]">Strict Zero-Fabrication Guardrails</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
