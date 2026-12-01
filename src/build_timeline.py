"""
Basement Reno Timeline Builder
------------------------------
Organizes messages and photos from raw_downloads/ (or downloads/) into
per-day sub-folders under timeline/YYYY-MM-DD/ and generates a standalone
React-based timeline/index.html that opens directly via file:// (no server needed).
"""

import json
import re
import shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = BASE_DIR / "dist"
SRC_DIR = DIST_DIR / "raw_downloads" if (DIST_DIR / "raw_downloads").exists() else DIST_DIR / "downloads"
TIMELINE_DIR = DIST_DIR / "timeline"


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Basement Reno — Timeline</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script crossorigin src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
  <script crossorigin src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
  <script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
</head>
<body class="bg-slate-950 text-slate-100 antialiased min-h-screen">
  <div id="root"></div>
  <script>
    window.TIMELINE_DATA = __TIMELINE_JSON__;
  </script>
  <script type="text/babel">
    const { useState, useEffect, useMemo } = React;

    function BeforeAfterModal({ photos, onClose }) {
      const [leftIdx, setLeftIdx] = useState(0);
      const [rightIdx, setRightIdx] = useState(Math.max(0, photos.length - 1));
      const [split, setSplit] = useState(50);

      if (!photos.length) return null;
      const left = photos[leftIdx];
      const right = photos[rightIdx];

      return (
        <div className="fixed inset-0 z-50 bg-black/90 flex flex-col items-center justify-center p-4" onClick={onClose}>
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 max-w-4xl w-full space-y-4" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-white">Before / After Comparison</h3>
              <button onClick={onClose} className="text-xs px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
              {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <select value={leftIdx} onChange={(e) => setLeftIdx(Number(e.target.value))} className="bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-200">
                {photos.map((p, i) => <option key={p.rel} value={i}>Before: {p.date} — {p.name}</option>)}
              </select>
              <select value={rightIdx} onChange={(e) => setRightIdx(Number(e.target.value))} className="bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-200">
                {photos.map((p, i) => <option key={p.rel} value={i}>After: {p.date} — {p.name}</option>)}
              </select>
              {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
            <div className="relative w-full h-[60vh] overflow-hidden rounded-xl bg-black select-none">
              <img src={right.rel} alt={right.name} className="absolute inset-0 w-full h-full object-contain" />
              <div className="absolute inset-0 overflow-hidden" style={{ clipPath: `inset(0 ${100 - split}% 0 0)` }}>
                <img src={left.rel} alt={left.name} className="w-full h-full object-contain" />
                {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
              <div className="absolute top-0 bottom-0 w-0.5 bg-sky-400 pointer-events-none" style={{ left: `${split}%` }} />
              {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
            <input type="range" min="0" max="100" value={split} onChange={(e) => setSplit(Number(e.target.value))} className="w-full accent-sky-500" />
            {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
          {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
      );
    }

    function App() {
      const days = window.TIMELINE_DATA.days;
      const [newestFirst, setNewestFirst] = useState(true);
      const [query, setQuery] = useState('');
      const [authorFilter, setAuthorFilter] = useState('all');
      const [viewMode, setViewMode] = useState('all');
      const [dateFrom, setDateFrom] = useState('');
      const [dateTo, setDateTo] = useState('');
      const [lightbox, setLightbox] = useState(null);
      const [playing, setPlaying] = useState(false);
      const [showSummary, setShowSummary] = useState(false);
      const [summaryTab, setSummaryTab] = useState('summary');
      const [showSettings, setShowSettings] = useState(false);
      const [cfg, setCfg] = useState({ OLLAMA_MODEL: 'qwen3-vl:2b', MAX_IMAGE_DIM: '1024', SF_LOGIN_URL: '', SF_USERNAME: '', SF_PASSWORD: '' });
      const [cfgMsg, setCfgMsg] = useState('');
      const isHttp = window.location.protocol.startsWith('http');

      const openSettings = () => {
        setShowSettings(true);
        setCfgMsg('');
        if (isHttp) {
          fetch('/api/settings').then(r => r.json()).then(d => setCfg(prev => ({ ...prev, ...d }))).catch(() => {});
        }
      };

      const saveSettings = (runSync) => {
        setCfgMsg('Saving...');
        fetch('/api/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cfg) })
          .then(r => r.json())
          .then(() => {
            if (!runSync) { setCfgMsg('Saved to .env'); return; }
            setCfgMsg('Saved. Sync started in background...');
            return fetch('/api/sync', { method: 'POST' });
          })
          .catch(() => setCfgMsg('Failed (requires src/server.py)'));
      };
      const [showCompare, setShowCompare] = useState(false);

      const allPhotosChrono = useMemo(() => {
        const list = [];
        days.forEach(d => d.photos.forEach(p => list.push({ ...p, date: d.date })));
        return list;
      }, [days]);

      const authors = useMemo(() => {
        const s = new Set();
        days.forEach(d => d.messages.forEach(m => s.add(m.author)));
        return Array.from(s).sort();
      }, [days]);

      const filteredDays = useMemo(() => {
        const q = query.trim().toLowerCase();
        const base = newestFirst ? [...days].reverse() : days;
        return base.filter(d => {
          if (dateFrom && d.date < dateFrom) return false;
          if (dateTo && d.date > dateTo) return false;
          return true;
        }).map(d => {
          const msgs = viewMode === 'photos' ? [] : d.messages.filter(m =>
            (authorFilter === 'all' || m.author === authorFilter) &&
            (!q || m.body.toLowerCase().includes(q) || m.author.toLowerCase().includes(q) || d.date.includes(q))
          );
          const photos = viewMode === 'messages' ? [] : d.photos.filter(p =>
            (!q || p.name.toLowerCase().includes(q) || d.date.includes(q) || (p.caption && p.caption.toLowerCase().includes(q)) || (p.phase && p.phase.toLowerCase().includes(q)) || (p.room && p.room.toLowerCase().includes(q))) &&
            (authorFilter === 'all' || p.name.toLowerCase().includes(authorFilter.toLowerCase()))
          );
          return { ...d, messages: msgs, photos };
        }).filter(d => d.messages.length > 0 || d.photos.length > 0);
      }, [days, newestFirst, query, authorFilter, viewMode, dateFrom, dateTo]);

      useEffect(() => {
        if (!lightbox || !playing) return;
        const id = setInterval(() => {
          setLightbox(prev => {
            if (!prev) return null;
            const next = prev.idx + 1;
            if (next >= prev.list.length) {
              setPlaying(false);
              return prev;
            }
            return { ...prev, idx: next };
          });
        }, 1500);
        return () => clearInterval(id);
      }, [lightbox, playing]);

      useEffect(() => {
        const onKey = (e) => {
          if (!lightbox) return;
          if (e.key === 'Escape') { setLightbox(null); setPlaying(false); }
          if (e.key === 'ArrowRight' && lightbox.idx < lightbox.list.length - 1) {
            setLightbox({ ...lightbox, idx: lightbox.idx + 1 });
          }
          if (e.key === 'ArrowLeft' && lightbox.idx > 0) {
            setLightbox({ ...lightbox, idx: lightbox.idx - 1 });
          }
        };
        window.addEventListener('keydown', onKey);
        return () => window.removeEventListener('keydown', onKey);
      }, [lightbox]);

      return (
        <div className="max-w-6xl mx-auto px-4 py-8">
          <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-5 mb-5">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
                <img src="icon.svg" alt="" className="w-7 h-7 rounded-md" />
                Basement Renovation Timeline
              </h1>
              <p className="text-sm text-slate-400 mt-1">
                {window.TIMELINE_DATA.total_days} days · {window.TIMELINE_DATA.total_messages} updates · {window.TIMELINE_DATA.total_photos} photos
              </p>
              {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
            <div className="flex flex-wrap items-center gap-2">
              {window.TIMELINE_DATA.has_summary && (
                <button onClick={() => setShowSummary(!showSummary)} className={`px-3 py-1.5 text-xs font-medium rounded-lg border transition ${showSummary ? 'bg-sky-600 border-sky-500 text-white' : 'bg-emerald-600/20 hover:bg-emerald-600/30 border-emerald-500/40 text-emerald-300'}`}>
                  {showSummary ? '← Back to Timeline' : 'Account Summary'}
                </button>
              )}
              {allPhotosChrono.length > 0 && (
                <button onClick={() => { setLightbox({ list: allPhotosChrono, idx: 0 }); setPlaying(true); }} className="px-3 py-1.5 text-xs font-medium rounded-lg bg-purple-600/20 hover:bg-purple-600/30 border border-purple-500/40 text-purple-300 transition">
                  Time-Lapse
                </button>
              )}
              <button onClick={() => setNewestFirst(!newestFirst)} className="px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 transition">
                Order: {newestFirst ? 'Newest First' : 'Oldest First'}
              </button>
              {isHttp && (
                <button onClick={openSettings} className="px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 transition">
                  Settings
                </button>
              )}
              {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
          </header>

          {showSummary ? (
            <div className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-base font-bold text-white mr-2">Account Summary</span>
                  <button onClick={() => setSummaryTab('summary')} className={`text-xs px-2.5 py-1 rounded-lg ${summaryTab === 'summary' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-300 hover:bg-slate-700'}`}>Summary</button>
                  <button onClick={() => setSummaryTab('payments')} className={`text-xs px-2.5 py-1 rounded-lg ${summaryTab === 'payments' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-300 hover:bg-slate-700'}`}>Payments ({(window.TIMELINE_DATA.payment_rows || []).length})</button>
                  <button onClick={() => setSummaryTab('changes')} className={`text-xs px-2.5 py-1 rounded-lg ${summaryTab === 'changes' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-300 hover:bg-slate-700'}`}>Change Orders ({(window.TIMELINE_DATA.change_order_rows || []).length})</button>
                  {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
                {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
              {summaryTab === 'summary' ? (
                <table className="w-full text-sm border-collapse">
                  <tbody>
                    {(window.TIMELINE_DATA.summary_rows || []).map((r, i) => (
                      <tr key={i} className={`border-b border-slate-800 ${/balance|grand total|total contract/i.test(r.label) ? 'font-bold text-white bg-slate-800/40' : 'text-slate-300'}`}>
                        <td className="py-2.5 px-3">{r.label}</td>
                        <td className="py-2.5 px-3 text-right font-mono">{r.value}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <div className="w-full">
                  <table className="w-full text-xs border-collapse table-fixed">
                    <thead>
                      <tr className="border-b border-slate-700 text-slate-400 text-left">
                        <th className="py-2.5 px-2 w-[18%]">Transaction</th>
                        <th className="py-2.5 px-2 w-[10%]">Date</th>
                        <th className="py-2.5 px-2 w-[42%]">Summary</th>
                        <th className="py-2.5 px-2 w-[11%] text-right">Subtotal</th>
                        <th className="py-2.5 px-2 w-[11%] text-right">Total w/ Tax</th>
                        <th className="py-2.5 px-2 w-[8%]">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(summaryTab === 'payments' ? (window.TIMELINE_DATA.payment_rows || []) : (window.TIMELINE_DATA.change_order_rows || [])).map((p, i) => (
                        <tr key={i} className="border-b border-slate-800/80 text-slate-300 hover:bg-slate-800/40 align-top">
                          <td className="py-3 px-2 font-mono break-words text-sky-300">{p.tx}</td>
                          <td className="py-3 px-2 break-words text-slate-400">{p.date}</td>
                          <td className="py-3 px-2 break-words leading-relaxed">{p.summary}</td>
                          <td className="py-3 px-2 text-right font-mono break-words">{p.subtotal}</td>
                          <td className="py-3 px-2 text-right font-mono break-words font-medium text-white">{p.total}</td>
                          <td className="py-3 px-2">
                            <span className={`inline-block px-1.5 py-0.5 rounded text-[10px] ${/cashed|approved|paid/i.test(p.status) ? 'bg-emerald-500/15 text-emerald-300' : 'bg-amber-500/15 text-amber-300'}`}>{p.status}</span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
              )}
              {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
          ) : (<>
          {/* Search & Date Range Filter Bar */}
          <div className="flex flex-wrap items-center gap-2.5 mb-6 pb-4 border-b border-slate-800/80">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search updates or photo names (e.g. drywall, electrical, IMG_8053)..."
              className="flex-1 min-w-[200px] px-3 py-1.5 text-xs rounded-lg bg-slate-900 border border-slate-700 text-slate-100 placeholder-slate-500 focus:outline-none focus:border-sky-500"
            />
            <select value={authorFilter} onChange={(e) => setAuthorFilter(e.target.value)} className="px-2.5 py-1.5 text-xs rounded-lg bg-slate-900 border border-slate-700 text-slate-200">
              <option value="all">All Authors</option>
              {authors.map(a => <option key={a} value={a}>{a}</option>)}
            </select>
            <div className="flex items-center gap-1.5 text-xs text-slate-400">
              <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="px-2 py-1 rounded-lg bg-slate-900 border border-slate-700 text-slate-200" title="From date" />
              <span>–</span>
              <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="px-2 py-1 rounded-lg bg-slate-900 border border-slate-700 text-slate-200" title="To date" />
              {(dateFrom || dateTo) && (
                <button onClick={() => { setDateFrom(''); setDateTo(''); }} className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-sky-300">All Dates</button>
              )}
              {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
            <div className="flex rounded-lg border border-slate-700 overflow-hidden text-xs">
              {[['all', 'All'], ['messages', 'Updates Only'], ['photos', 'Photos Only']].map(([k, label]) => (
                <button key={k} onClick={() => setViewMode(k)} className={`px-2.5 py-1.5 ${viewMode === k ? 'bg-sky-600 text-white' : 'bg-slate-900 text-slate-400 hover:text-white'}`}>
                  {label}
                </button>
              ))}
              {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
            {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>

          <div className="space-y-10">
            {filteredDays.map((day) => (
              <section key={day.date} id={`day-${day.date}`} className="scroll-mt-14 relative pl-6 border-l-2 border-slate-800">
                <div className="absolute -left-[9px] top-1 w-4 h-4 rounded-full bg-sky-500 border-4 border-slate-950" />
                <h2 className="text-lg font-semibold text-sky-400 mb-4">{day.date}</h2>

                {day.messages.length > 0 && (
                  <div className="space-y-3 mb-5">
                    {day.messages.map((m, i) => (
                      <div key={i} className="p-4 rounded-xl bg-slate-900/80 border border-slate-800">
                        <div className="flex items-center justify-between text-xs text-slate-400 mb-2">
                          <span className="font-semibold text-emerald-400">{m.author}</span>
                          <span>{m.time}</span>
                          {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
                        <pre className="whitespace-pre-wrap font-sans text-sm text-slate-200 leading-relaxed">{m.body}</pre>
                        {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
                    ))}
                    {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
                )}

                {day.photos.length > 0 && (
                  <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
                    {day.photos.map((p, idx) => (
                      <div
                        key={p.rel}
                        onClick={() => { setLightbox({ list: day.photos, idx }); setPlaying(false); }}
                        className="group cursor-pointer rounded-lg overflow-hidden bg-slate-900 border border-slate-800 hover:border-sky-500/60 transition"
                      >
                        <img src={p.rel} alt={p.name} loading="lazy" className="w-full h-36 object-cover group-hover:scale-105 transition duration-200" />
                        <div className="px-2 py-1.5 space-y-1">
                          <div className="flex items-center justify-between gap-1">
                            <span className="text-[11px] text-slate-400 truncate" title={p.name}>{p.name}</span>
                            {p.phase && <span className="shrink-0 text-[10px] px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-300 border border-sky-500/30">{p.phase}</span>}
                            {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
                          {p.caption && <p className="text-[11px] text-slate-300 line-clamp-2 leading-snug">{p.caption}</p>}
                          {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
                        {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
                    ))}
                    {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
                )}
              </section>
            ))}
            {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>

          {lightbox && (
            <div className="fixed inset-0 z-50 bg-black/90 flex flex-col items-center justify-center p-4" onClick={() => { setLightbox(null); setPlaying(false); }}>
              <img src={lightbox.list[lightbox.idx].rel} alt={lightbox.list[lightbox.idx].name} className="max-h-[82vh] max-w-[92vw] object-contain rounded-lg" onClick={(e) => e.stopPropagation()} />
              <div className="mt-3 text-xs text-slate-300 flex items-center gap-4" onClick={(e) => e.stopPropagation()}>
                <button onClick={() => setPlaying(!playing)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-sky-300">
                  {playing ? 'Pause' : 'Play Slideshow'}
                </button>
                <span>{lightbox.list[lightbox.idx].date ? `${lightbox.list[lightbox.idx].date} · ` : ''}{lightbox.list[lightbox.idx].name}</span>
                <span className="text-slate-500">({lightbox.idx + 1} / {lightbox.list.length})</span>
                {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
              {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
          )}
          </>)}

          {showSettings && (
            <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4" onClick={() => setShowSettings(false)}>
              <div className="max-w-lg w-full rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-base font-bold text-white">Settings</span>
                  <button onClick={() => setShowSettings(false)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
                </div>
                <div className="space-y-3">
                  <label className="block">
                    <span className="text-slate-400">Vision Model (OLLAMA_MODEL)</span>
                    <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                      <option value="qwen3-vl:2b">qwen3-vl:2b (Fast / CPU &amp; iGPU)</option>
                      <option value="qwen3-vl:4b">qwen3-vl:4b (Balanced)</option>
                      <option value="qwen3-vl:8b">qwen3-vl:8b (Sharp / 8GB+ VRAM)</option>
                      <option value="gemma3:27b">gemma3:27b (High-detail / 24GB+ VRAM)</option>
                      <option value="qwen3-vl:32b">qwen3-vl:32b (Max detail / 24GB+ VRAM)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-400">SF_LOGIN_URL</span>
                    <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block">
                      <span className="text-slate-400">SF_USERNAME</span>
                      <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                    <label className="block">
                      <span className="text-slate-400">SF_PASSWORD</span>
                      <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
                    </label>
                  </div>
                </div>
                {cfgMsg && <p className="text-emerald-400">{cfgMsg}</p>}
                <div className="flex justify-end gap-2 pt-2">
                  <button onClick={() => saveSettings(false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">Save</button>
                  <button onClick={() => saveSettings(true)} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium">Save &amp; Run Sync</button>
                </div>
              </div>
            </div>
          )}

        </div>
      );
    }

    ReactDOM.createRoot(document.getElementById('root')).render(<App />);
  </script>
</body>
</html>
"""


def main() -> None:
    if TIMELINE_DIR.exists():
        shutil.rmtree(TIMELINE_DIR)
    TIMELINE_DIR.mkdir(parents=True, exist_ok=True)
    icon_src = BASE_DIR / "docs" / "images" / "icon.svg"
    if icon_src.exists():
        shutil.copy2(icon_src, TIMELINE_DIR / "icon.svg")

    has_summary = False
    summary_text = ""
    summary_rows = []
    payment_rows = []
    change_order_rows = []
    summary_json_src = SRC_DIR / "account_summary.json"
    if summary_json_src.exists():
        acct = json.loads(summary_json_src.read_text(encoding="utf-8"))
        summary_rows = acct.get("summary_rows", [])
        payment_rows = acct.get("payment_rows", [])
        change_order_rows = acct.get("change_order_rows", [])
        has_summary = bool(summary_rows or payment_rows or change_order_rows)

    days_data = defaultdict(lambda: {"messages": [], "photos": []})

    msg_src = SRC_DIR / "messages"
    if msg_src.exists():
        for f in sorted(msg_src.glob("*.txt")):
            m = re.match(r"^(\d{4}-\d{2}-\d{2})_(\d{2}-\d{2})_(.+)_\d+\.txt$", f.name)
            day = m.group(1) if m else "unknown_date"
            time_str = m.group(2).replace("-", ":") if m else ""
            raw = f.read_text(encoding="utf-8", errors="ignore")
            author_m = re.search(r"^Author:\s*(.+)$", raw, re.M)
            author = author_m.group(1).strip() if author_m else "Unknown"
            body = re.sub(r"^Author:.*\nDate:.*\n+", "", raw).strip()

            dest_dir = TIMELINE_DIR / day / "messages"
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest_dir / f.name)
            days_data[day]["messages"].append({"author": author, "time": time_str, "body": body})

    meta_file = DIST_DIR / "photo_metadata.json"
    photo_meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}

    photo_src = SRC_DIR / "photos"
    if photo_src.exists():
        for f in sorted(photo_src.iterdir()):
            if not f.is_file():
                continue
            dt = datetime.fromtimestamp(f.stat().st_mtime)
            day = dt.strftime("%Y-%m-%d")
            dest_dir = TIMELINE_DIR / day / "photos"
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest_dir / f.name)
            m_info = photo_meta.get(f.name, {})
            days_data[day]["photos"].append({
                "name": f.name,
                "rel": f"{day}/photos/{f.name}",
                "phase": m_info.get("phase", ""),
                "room": m_info.get("room", ""),
                "caption": m_info.get("caption", ""),
            })

    ordered_days = [
        {"date": d, "messages": days_data[d]["messages"], "photos": days_data[d]["photos"]}
        for d in sorted(days_data.keys())
    ]
    payload = {
        "total_days": len(ordered_days),
        "total_messages": sum(len(d["messages"]) for d in ordered_days),
        "total_photos": sum(len(d["photos"]) for d in ordered_days),
        "has_summary": has_summary,
        "summary_rows": summary_rows,
        "payment_rows": payment_rows,
        "change_order_rows": change_order_rows,
        "days": ordered_days,
    }
    html = HTML_TEMPLATE.replace("__TIMELINE_JSON__", json.dumps(payload))
    (TIMELINE_DIR / "index.html").write_text(html, encoding="utf-8")
    import logging
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s [%(levelname)s] [build_timeline] %(message)s",
        handlers=[logging.FileHandler(DIST_DIR / "debug.log", encoding="utf-8")],
    )
    logging.debug("============================================================")
    logging.debug(
        "OVERALL: days=%d, messages=%d, photos=%d",
        payload["total_days"],
        payload["total_messages"],
        payload["total_photos"],
    )
    logging.debug("============================================================")
    print(f"Built timeline/index.html ({payload['total_days']} days, {payload['total_messages']} messages, {payload['total_photos']} photos)")


if __name__ == "__main__":
    main()
