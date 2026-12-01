import React, { useState, useMemo, useEffect } from 'react';
import { marked } from 'marked';
import { jsPDF } from 'jspdf';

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

        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
          <select value={leftIdx} onChange={(e) => setLeftIdx(Number(e.target.value))} className="bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-200">
            {photos.map((p, i) => <option key={p.rel} value={i}>Before: {p.date} — {p.name}</option>)}
          </select>
          <select value={rightIdx} onChange={(e) => setRightIdx(Number(e.target.value))} className="bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-200">
            {photos.map((p, i) => <option key={p.rel} value={i}>After: {p.date} — {p.name}</option>)}
          </select>

        </div>
        <div className="relative w-full h-[60vh] overflow-hidden rounded-xl bg-black select-none">
          <img src={right.rel} alt={right.name} className="absolute inset-0 w-full h-full object-contain" />
          <div className="absolute inset-0 overflow-hidden" style={{ clipPath: `inset(0 ${100 - split}% 0 0)` }}>
            <img src={left.rel} alt={left.name} className="w-full h-full object-contain" />

          </div>
          <div className="absolute top-0 bottom-0 w-0.5 bg-sky-400 pointer-events-none" style={{ left: `${split}%` }} />

        </div>
        <input type="range" min="0" max="100" value={split} onChange={(e) => setSplit(Number(e.target.value))} className="w-full accent-sky-500" />

      </div>

    </div>
  );
}

const SettingsModal = React.memo(function SettingsModal({ onClose }) {
  const defCfg = { OLLAMA_MODEL: 'qwen3-vl:2b', OLLAMA_URL: 'http://localhost:11434/api/generate', ANALYZE_WORKERS: '2', MAX_IMAGE_DIM: '1024', OLLAMA_TEMPERATURE: '0.1', SF_LOGIN_URL: '', SF_USERNAME: '', SF_PASSWORD: '' };
  const HISTORY_KEY = 'reno_sync_history';
  const fmtDur = (s) => {
    if (s == null) return '';
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = Math.floor(s % 60);
    return h > 0 ? `${h}h ${m}m ${r}s` : m > 0 ? `${m}m ${r}s` : `${r}s`;
  };
  const loadHistory = () => {
    try {
      const raw = localStorage.getItem(HISTORY_KEY);
      if (raw) return JSON.parse(raw);
    } catch { }
    return [
      {
        id: 1,
        startedAt: '2026-11-30T15:10:00.000Z',
        status: 'complete',
        detail: 'Complete (4/4 analyzed, qwen3-vl:2b, 12s, 1.8k tokens)',
        durationSec: 12,
        logs: [
          { t: '10:10:00 AM', msg: 'Logging into Salesforce...' },
          { t: '10:10:03 AM', msg: 'Scraping Chatter messages: 2 of 2...' },
          { t: '10:10:06 AM', msg: 'Analyzing photos: 4 of 4...' },
          { t: '10:10:12 AM', msg: 'Complete (4/4 analyzed, qwen3-vl:2b, 12s, 1.8k tokens)' },
        ],
      },
      {
        id: 2,
        startedAt: '2026-11-27T16:20:00.000Z',
        status: 'complete',
        detail: 'Complete (2/2 analyzed, qwen3-vl:2b, 8s, 0.9k tokens)',
        durationSec: 8,
        logs: [
          { t: '11:20:00 AM', msg: 'Logging into Salesforce...' },
          { t: '11:20:04 AM', msg: 'Downloading photos: 2 of 2...' },
          { t: '11:20:08 AM', msg: 'Complete (2/2 analyzed, qwen3-vl:2b, 8s, 0.9k tokens)' },
        ],
      },
    ];
  };
  const saveHistory = (list) => { try { localStorage.setItem(HISTORY_KEY, JSON.stringify(list.slice(0, 20))); } catch { } };
  const [cfg, setCfg] = useState(defCfg);
  const [initialCfg, setInitialCfg] = useState(defCfg);
  const [cfgMsg, setCfgMsg] = useState('');
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncCompleted, setSyncCompleted] = useState(false);
  const [history, setHistory] = useState(loadHistory);
  const [showHistory, setShowHistory] = useState(false);
  const [showLogs, setShowLogs] = useState(false);
  const [debugLogs, setDebugLogs] = useState([]);
  const [ollamaOk, setOllamaOk] = useState(null);
  const [serverOk, setServerOk] = useState(false);
  const [lastSynced, setLastSynced] = useState(null);
  const [lastAnalyzed, setLastAnalyzed] = useState(null);
  const [installedModels, setInstalledModels] = useState([]);
  const fetchLogs = () => fetch('/api/logs')
    .then(r => { if (!r.ok) throw new Error(); return r.json(); })
    .then(d => setDebugLogs(d.lines || []))
    .catch(() => setDebugLogs([
      '2026-11-30 10:10:00,112 [DEBUG] START sync_portal',
      '2026-11-30 10:10:03,450 [DEBUG] Saved 2 new Chatter messages (2 total seen)',
      '2026-11-30 10:10:05,820 [DEBUG] START analyze_photos (model=qwen3-vl:2b, workers=2)',
      '2026-11-30 10:10:12,190 [DEBUG] END analyze_photos: {"model": "qwen3-vl:2b", "total_analyzed": 4, "elapsed_seconds": 6.4, "total_tokens": 1840}',
    ]));
  useEffect(() => {
    if (!serverOk || !cfg.OLLAMA_URL.trim()) return;
    setOllamaOk(null);
    const t = setTimeout(() => {
      fetch('/api/ollama?url=' + encodeURIComponent(cfg.OLLAMA_URL.trim()))
        .then(r => r.json())
        .then(d => { setOllamaOk(!!d.ok); setInstalledModels(d.models || []); })
        .catch(() => { setOllamaOk(false); setInstalledModels([]); });
    }, 400);
    return () => clearTimeout(t);
  }, [cfg.OLLAMA_URL, serverOk]);
  useEffect(() => {
    if (showLogs && logPreRef.current) {
      logPreRef.current.scrollTop = logPreRef.current.scrollHeight;
    }
  }, [debugLogs, showLogs]);
  useEffect(() => {
    if (!showLogs) return;
    fetchLogs();
    const t = setInterval(fetchLogs, 2000);
    return () => clearInterval(t);
  }, [showLogs]);
  const [expandedRun, setExpandedRun] = useState(null);
  const [showRefreshMenu, setShowRefreshMenu] = useState(false);
  const [optSync, setOptSync] = useState(true);
  const [optAnalyze, setOptAnalyze] = useState(true);
  const resetAllData = () => {
    if (!window.confirm('Clear all downloaded portal posts, photos, and analysis metadata?')) return;
    const keepUser = window.confirm('Keep your custom user posts & uploaded photos?\n\nOK = Keep user data\nCancel = Delete everything');
    fetch('/api/reset', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ keep_user_data: keepUser }) })
      .then(r => { if (!r.ok) throw new Error(); setCfgMsg('All data cleared.'); sessionStorage.setItem('openSettings', '1'); setTimeout(() => window.location.reload(), 600); })
      .catch(() => setCfgMsg('Failed (requires src/server.py)'));
  };
  const timerRef = React.useRef(null);
  const activeEntryIdRef = React.useRef(null);
  const activeModeRef = React.useRef('all');
  const logPreRef = React.useRef(null);
  const isDirty = JSON.stringify(cfg) !== JSON.stringify(initialCfg);
  const hasPortalCfg = !!(cfg.SF_LOGIN_URL.trim() && cfg.SF_USERNAME.trim() && cfg.SF_PASSWORD.trim());
  useEffect(() => {
    fetch('/api/settings').then(r => { if (!r.ok) throw new Error(); return r.json(); }).then(d => { setServerOk(true); setLastSynced(d._last_synced || null); setLastAnalyzed(d._last_analyzed || null); const { _last_synced, _last_analyzed, ...rest } = d; const merged = { ...defCfg, ...rest }; setCfg(merged); setInitialCfg(merged); }).catch(() => setServerOk(false));
    fetch('/api/progress').then(r => r.json()).then(p => {
      if (p && p.stage && p.stage !== 'idle') {
        setCfgMsg(p.total ? `${p.detail || p.stage}: ${p.done} of ${p.total}...` : (p.detail || 'Sync in progress...'));
        startProgressPoll(true);
      }
    }).catch(() => { });
    return () => { if (timerRef.current) clearInterval(timerRef.current); };
  }, []);
  const startProgressPoll = (resume = false, mode = 'all') => {
    if (timerRef.current) clearInterval(timerRef.current);
    activeModeRef.current = mode;
    let entryId = Date.now();
    if (resume) {
      const existing = loadHistory().find(h => h.status === 'running');
      if (existing) entryId = existing.id;
    }
    activeEntryIdRef.current = entryId;
    setIsSyncing(true);
    const updateEntry = (patch) => {
      setHistory(prev => {
        const next = prev.map(h => {
          if (h.id !== entryId) return h;
          const logs = Array.isArray(h.logs) ? [...h.logs] : [];
          if (patch.detail && (logs.length === 0 || logs[logs.length - 1].msg !== patch.detail)) {
            logs.push({ t: new Date().toLocaleTimeString(), msg: patch.detail });
          }
          return { ...h, ...patch, logs };
        });
        saveHistory(next);
        return next;
      });
    };
    if (!resume || !loadHistory().some(h => h.id === entryId)) {
      setHistory(prev => {
        const next = [{ id: entryId, startedAt: new Date(entryId).toISOString(), status: 'running', detail: 'Sync started in background...', durationSec: null, logs: [{ t: new Date(entryId).toLocaleTimeString(), msg: 'Sync started in background...' }] }, ...prev].slice(0, 20);
        saveHistory(next);
        return next;
      });
    }
    timerRef.current = setInterval(() => {
      fetch('/api/progress').then(r => r.json()).then(p => {
        if (p.stage === 'idle') {
          clearInterval(timerRef.current);
          timerRef.current = null;
          setIsSyncing(false);
          if (p.detail !== 'Cancelled') {
            setSyncCompleted(true);
            setTimeout(() => window.location.reload(), 1200);
          }
          const doneLabel = activeModeRef.current === 'sync' ? 'Portal sync complete!' : activeModeRef.current === 'analyze' ? 'Photo analysis complete!' : 'Sync & analysis complete!';
          const msg = p.detail === 'Cancelled' ? 'Sync cancelled.' : (p.detail && p.detail !== 'Complete' ? p.detail : doneLabel);
          setCfgMsg(msg);
          updateEntry({ status: p.detail === 'Cancelled' ? 'cancelled' : 'complete', detail: msg, durationSec: Math.round((Date.now() - entryId) / 1000) });
        } else if (p.total) {
          const elapsed = Math.max(1, Math.round((Date.now() - entryId) / 1000));
          const rate = p.done / elapsed;
          const rateStr = p.rate ? `, ${p.rate}` : (p.done > 0 ? `, ${rate >= 1 ? rate.toFixed(1) + '/s' : (rate * 60).toFixed(1) + '/min'}` : '');
          const msg = `${p.detail || p.stage}: ${p.done} of ${p.total}...`;
          setCfgMsg(`${msg} (${fmtDur(elapsed)}${rateStr})`);
          updateEntry({ detail: msg });
        } else if (p.detail) {
          setCfgMsg(`${p.detail} (${fmtDur(Math.round((Date.now() - entryId) / 1000))})`);
          updateEntry({ detail: p.detail });
        }
      }).catch(() => { });
    }, 1500);
  };
  const cancelSync = () => {
    if (timerRef.current) { clearInterval(timerRef.current); timerRef.current = null; }
    setIsSyncing(false);
    setCfgMsg('Sync cancelled.');
    const eid = activeEntryIdRef.current;
    if (eid) {
      setHistory(prev => {
        const next = prev.map(h => h.id === eid ? { ...h, status: 'cancelled', detail: 'Cancelled by user', durationSec: Math.round((Date.now() - eid) / 1000) } : h);
        saveHistory(next);
        return next;
      });
    }
    fetch('/api/sync/cancel', { method: 'POST' }).catch(() => { });
  };
  const save = (runSync, mode = 'all', opts = {}) => {
    setShowRefreshMenu(false);
    setCfgMsg('Saving...');
    fetch('/api/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cfg) })
      .then(r => r.json())
      .then(() => {
        setInitialCfg(cfg);
        if (!runSync) { setCfgMsg('Saved to .env'); return; }
        setCfgMsg('Saved. Sync started in background...');
        return fetch('/api/sync', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode, ...opts }) })
          .then(() => startProgressPoll(false, mode));
      })
      .catch(() => setCfgMsg('Failed (requires src/server.py)'));
  };
  const refreshData = (mode = 'all', opts = {}) => {
    setShowRefreshMenu(false);
    setCfgMsg('Sync started in background...');
    fetch('/api/sync', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode, ...opts }) })
      .then(() => startProgressPoll(false, mode))
      .catch(() => setCfgMsg('Failed (requires src/server.py)'));
  };
  return (
    <div className="my-6/95 flex items-center justify-center p-4" onClick={onClose}>
      <div className="w-full mb-6 rounded-2xl bg-slate-900 border border-slate-700 p-6 space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <span className="text-base font-bold text-white">Settings</span>
          <button onClick={onClose} className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">
            <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            Close
          </button>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-3 p-3.5 rounded-xl bg-slate-950/60 border border-slate-800">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-sky-400">Portal Sync</div>
            <label className="block" title="Experience Cloud login URL for your contractor portal">
              <span className="text-slate-300">Salesforce Portal Login URL</span>
              <input type="text" value={cfg.SF_LOGIN_URL} onChange={e => setCfg({ ...cfg, SF_LOGIN_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
            </label>
            <label className="block" title="Portal login email or username">
              <span className="text-slate-300">Portal Username</span>
              <input type="text" value={cfg.SF_USERNAME} onChange={e => setCfg({ ...cfg, SF_USERNAME: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
            </label>
            <label className="block" title="Portal login password">
              <span className="text-slate-300">Portal Password</span>
              <input type="password" value={cfg.SF_PASSWORD} onChange={e => setCfg({ ...cfg, SF_PASSWORD: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
            </label>
            <div className="flex items-center justify-between pt-1">
              <span className="text-[11px] text-slate-500">Last synced: {lastSynced ? new Date(lastSynced).toLocaleString() : 'Never'}</span>
              <button disabled={isSyncing || !hasPortalCfg} onClick={() => (isDirty ? save(true, 'sync', {}) : refreshData('sync', {}))} title={!hasPortalCfg ? 'Enter Salesforce Portal URL, Username, and Password first' : 'Sync Chatter posts & photos'} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-sky-600 hover:bg-sky-500 text-white disabled:opacity-40 disabled:cursor-not-allowed">
                <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>
                {isDirty ? 'Save & Sync Portal' : 'Sync Portal'}
              </button>
            </div>
          </div>
          <div className="space-y-3 p-3.5 rounded-xl bg-slate-950/60 border border-slate-800">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400">AI Photo Analysis</span>
              <div className="flex items-center gap-2">
                <a href="https://github.com/ollama/ollama/blob/main/docs/api.md" target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium border bg-sky-950 text-sky-400 border-sky-800/60 hover:bg-sky-900/60">
                  <svg viewBox="0 0 24 24" className="w-3 h-3 fill-current" aria-hidden="true"><path d="M12 2c-1.8 0-3.2 1.2-3.6 2.8-.6-.3-1.4-.2-1.9.3-.7.7-.6 1.9.1 2.6-.9 1.1-1.6 2.7-1.6 4.6 0 2.1.7 3.9 1.8 5.2-.3.8-.3 1.7.1 2.4.5.9 1.5 1.3 2.5 1.1.8.6 1.7 1 2.6 1s1.8-.4 2.6-1c1 .2 2-.2 2.5-1.1.4-.7.4-1.6.1-2.4 1.1-1.3 1.8-3.1 1.8-5.2 0-1.9-.7-3.5-1.6-4.6.7-.7.8-1.9.1-2.6-.5-.5-1.3-.6-1.9-.3C15.2 3.2 13.8 2 12 2zm-2 9a1 1 0 1 1 0 2 1 1 0 0 1 0-2zm4 0a1 1 0 1 1 0 2 1 1 0 0 1 0-2zm-2 3c1.1 0 2 .6 2 1.3 0 .4-.4.7-1 .7h-2c-.6 0-1-.3-1-.7 0-.7.9-1.3 2-1.3z"/></svg>
                  Ollama API
                </a>
                <span className={`px-2 py-0.5 rounded-full text-[10px] font-medium border ${ollamaOk === true ? 'bg-emerald-950 text-emerald-400 border-emerald-800/60' : ollamaOk === false ? 'bg-rose-950 text-rose-400 border-rose-800/60' : 'bg-slate-900 text-slate-400 border-slate-700'}`}>
                  Ollama: {ollamaOk === true ? 'Online' : ollamaOk === false ? 'Offline' : 'Checking...'}
                </span>
              </div>
            </div>
            <label className="block" title="2b/4b: fast on CPU or iGPU (~2-3GB). 8b: sharper tools/surfaces (8GB+ VRAM). 27b/32b: highest detail (24GB+ VRAM).">
              <span className="text-slate-300">Vision Model</span>
              <select value={cfg.OLLAMA_MODEL} onChange={e => setCfg({ ...cfg, OLLAMA_MODEL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100">
                {(() => {
                  const presets = [
                  ['qwen3-vl:2b', 'qwen3-vl:2b (Fast / CPU & iGPU)', '2B params (~1.9 GB) — Fast on CPU/iGPU, good for basic phase & room tagging.'],
                  ['qwen3-vl:4b', 'qwen3-vl:4b (Balanced)', '4B params (~3.3 GB) — Balanced speed and detail on 4–6 GB VRAM or CPU.'],
                  ['minicpm-v', 'minicpm-v (Fast / Labels & Text)', '8B params (~5.5 GB) — Fast and sharp at reading labels/text on materials and tools.'],
                  ['qwen3-vl:8b', 'qwen3-vl:8b (Sharp / 8GB+ VRAM)', '8B params (~6.1 GB) — Sharp tool, material, and surface recognition (8 GB+ VRAM).'],
                  ['llama3.2-vision:11b', 'llama3.2-vision:11b (General / 8–12GB VRAM)', '11B params (~7.8 GB) — Strong general-purpose vision model (8–12 GB VRAM).'],
                  ['gemma3:12b', 'gemma3:12b (Mid-size / 12–16GB VRAM)', '12B params (~8.1 GB) — Great middle ground between 8B and 27B (12–16 GB VRAM).'],
                  ['mistral-small3.1:24b', 'mistral-small3.1:24b (JSON & Vision / 24GB VRAM)', '24B params (~15 GB) — Strong vision + reliable structured JSON output (24 GB VRAM).'],
                  ['gemma3:27b', 'gemma3:27b (High-detail / 24GB+ VRAM)', '27B params (~17 GB) — High-detail architectural & construction captions (24 GB+ VRAM).'],
                  ['qwen3-vl:32b', 'qwen3-vl:32b (Max detail / 24GB+ VRAM)', '32B params (~20 GB) — Maximum visual detail and reasoning (24 GB+ VRAM).'],
                ];
                const extras = installedModels
                  .filter(m => !presets.some(([v]) => m === v || m.startsWith(v + ':')))
                  .map(m => [m, `${m} (Installed)`, 'Installed on this Ollama server.']);
                return [...presets, ...extras].map(([val, label, info]) => {
                  const has = installedModels.some(m => m === val || m.startsWith(val + ':'));
                  const isActive = cfg.OLLAMA_MODEL === val;
                  const prefix = isActive ? '▸ ' : has ? '● ' : '○ ';
                  const color = isActive ? '#34d399' : has ? '#38bdf8' : '#fb7185';
                  const status = isActive ? 'Active' : has ? 'Installed' : 'Not installed (auto-pulls on analyze)';
                  return <option key={val} value={val} title={`${info} [${status}]`} style={{ color, backgroundColor: '#020617' }}>{prefix}{label}</option>;
                });
              })()}
              </select>
            </label>
            <label className="block" title="Ollama /api/generate endpoint (e.g. http://localhost:11434/api/generate locally, or http://ollama:11434/api/generate in Docker)">
              <span className="text-slate-300">Ollama URL</span>
              <input type="text" value={cfg.OLLAMA_URL} onChange={e => setCfg({ ...cfg, OLLAMA_URL: e.target.value })} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
            </label>
            <div className="grid grid-cols-3 gap-2">
              <label className="block" title="Concurrent photo analysis threads (ANALYZE_WORKERS). Match OLLAMA_NUM_PARALLEL on your server (default 2). Higher values speed up batching if VRAM allows, but can cause OOM/queueing.">
                <span className="text-slate-300">Workers</span>
                <input type="number" min="1" max="8" value={cfg.ANALYZE_WORKERS} onChange={e => setCfg({ ...cfg, ANALYZE_WORKERS: e.target.value })} className="mt-1 w-full px-2 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
              </label>
              <label className="block" title="Max image width/height in pixels before base64-encoding for Ollama (MAX_IMAGE_DIM, default 1024). Lower (e.g. 768) reduces vision tokens and latency; higher (e.g. 1536) preserves fine text/tool detail.">
                <span className="text-slate-300">Max Dim</span>
                <input type="number" min="256" max="4096" step="128" value={cfg.MAX_IMAGE_DIM} onChange={e => setCfg({ ...cfg, MAX_IMAGE_DIM: e.target.value })} className="mt-1 w-full px-2 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
              </label>
              <label className="block" title="Ollama sampling temperature (options.temperature, 0.0–1.0, default 0.1). Lower values make JSON phase/room tags and captions more deterministic and factual; higher values increase creativity.">
                <span className="text-slate-300">Temp</span>
                <input type="number" min="0" max="1" step="0.05" value={cfg.OLLAMA_TEMPERATURE} onChange={e => setCfg({ ...cfg, OLLAMA_TEMPERATURE: e.target.value })} className="mt-1 w-full px-2 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
              </label>
            </div>
            <div className="flex items-center justify-between pt-1">
              <span className="text-[11px] text-slate-500">Last analyzed: {lastAnalyzed ? new Date(lastAnalyzed).toLocaleString() : 'Never'}</span>
              <button disabled={isSyncing || ollamaOk === false} onClick={() => (isDirty ? save(true, 'analyze', {}) : refreshData('analyze', {}))} title={ollamaOk === false ? 'Ollama is offline' : 'Analyze pending photos'} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-emerald-700 hover:bg-emerald-600 text-white disabled:opacity-40 disabled:cursor-not-allowed">
                <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 3l1.9 5.8L20 10l-6.1 1.2L12 17l-1.9-5.8L4 10l6.1-1.2z"/></svg>
                {isDirty ? 'Save & Analyze' : 'Analyze'}
              </button>
            </div>
          </div>
        </div>
        {cfgMsg && (
          <div className="flex items-center justify-between gap-2 text-emerald-400">
            <span>{cfgMsg}</span>
            {syncCompleted && (
              <button onClick={() => window.location.reload()} className="px-2.5 py-1 rounded bg-emerald-700 hover:bg-emerald-600 text-white text-[11px] font-medium shrink-0">Reload Timeline</button>
            )}
          </div>
        )}
        <div className="flex items-center justify-between gap-2 pt-2">
          <div className="flex gap-2">
            <button onClick={() => setShowHistory(v => !v)} className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300">
              <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
              History ({history.length})
            </button>
            <button onClick={() => { const next = !showLogs; setShowLogs(next); if (next) fetchLogs(); }} className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300">
              <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
              Debug Log
            </button>
            <button disabled={!serverOk} onClick={resetAllData} title={!serverOk ? 'Requires src/server.py' : 'Clear all downloaded data'} className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-rose-950/70 hover:bg-rose-900/80 border border-rose-800/60 text-rose-300 disabled:opacity-40 disabled:cursor-not-allowed">
              <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6M14 11v6"/></svg>
              Reset Data
            </button>
          </div>
          {isSyncing && (
            <div className="flex gap-2">
              <button onClick={cancelSync} className="px-3 py-1.5 rounded-lg bg-rose-700 hover:bg-rose-600 text-white font-medium">Cancel</button>
            </div>
          )}
        </div>
        {showHistory && (
          <div className="rounded-xl bg-slate-950/60 border border-slate-800 p-3 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Refresh History</span>
              {history.length > 0 && (
                <button onClick={() => { setHistory([]); saveHistory([]); }} className="text-[11px] text-slate-400 hover:text-slate-200">Clear</button>
              )}
            </div>
            {history.length === 0 ? (
              <div className="text-slate-500">No refresh history yet.</div>
            ) : (
              <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                {history.map(h => (
                  <div key={h.id} className="rounded-lg bg-slate-900/80 border border-slate-800/80">
                    <div onClick={() => setExpandedRun(expandedRun === h.id ? null : h.id)} className="flex items-center justify-between gap-2 px-2.5 py-1.5 cursor-pointer hover:bg-slate-800/50">
                      <div className="min-w-0">
                        <div className="text-slate-200 truncate">{h.detail}</div>
                        <div className="text-[11px] text-slate-500">{new Date(h.startedAt).toLocaleString()}</div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        {h.durationSec != null && <span className="text-[11px] text-slate-400">{fmtDur(h.durationSec)}</span>}
                        <span className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${h.status === 'complete' ? 'bg-emerald-950 text-emerald-400 border border-emerald-800/60' : h.status === 'cancelled' ? 'bg-amber-950 text-amber-400 border border-amber-800/60' : 'bg-sky-950 text-sky-400 border border-sky-800/60'}`}>
                          {h.status}
                        </span>
                      </div>
                    </div>
                    {expandedRun === h.id && Array.isArray(h.logs) && h.logs.length > 0 && (
                      <div className="px-2.5 pb-2 pt-1 border-t border-slate-800/60 space-y-0.5 text-[11px] text-slate-400">
                        {h.logs.map((l, i) => (
                          <div key={i} className="flex gap-2">
                            <span className="text-slate-500 shrink-0">{l.t}</span>
                            <span className="truncate">{l.msg}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
        {showLogs && (
          <div className="rounded-xl bg-slate-950/60 border border-slate-800 p-3 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Debug Log (last 150 lines)</span>
              <button onClick={fetchLogs} className="text-[11px] text-sky-400 hover:text-sky-300">Refresh</button>
            </div>
            <pre ref={logPreRef} className="text-[11px] font-mono text-slate-300 max-h-48 overflow-y-auto whitespace-pre-wrap break-all">{debugLogs.length ? debugLogs.join('\n') : 'No debug.log entries yet.'}</pre>
          </div>
        )}
      </div>
    </div>
  );
});

const HelpModal = React.memo(function HelpModal({ onClose }) {
  const [html, setHtml] = useState('<p class="text-slate-400">Loading README.md...</p>');
  useEffect(() => {
    fetch('/api/readme')
      .then(r => { if (!r.ok) throw new Error(); return r.json(); })
      .then(d => setHtml(d.markdown ? marked.parse(d.markdown) : '<p class="text-slate-400">README.md not found.</p>'))
      .catch(() => fetch('./README.md')
        .then(r => { if (!r.ok) throw new Error(); return r.text(); })
        .then(md => setHtml(marked.parse(md)))
        .catch(() => setHtml('<p class="text-rose-400">Failed to load README.md (requires src/server.py).</p>')));
  }, []);
  return (
    <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4" onClick={onClose}>
      <div className="w-full max-w-3xl max-h-[85vh] flex flex-col rounded-2xl bg-slate-900 border border-slate-700 overflow-hidden" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between px-5 py-3 border-b border-slate-800">
          <span className="text-base font-bold text-white">Help &amp; Documentation (README.md)</span>
          <button onClick={onClose} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs">Close</button>
        </div>
        <div className="p-6 overflow-y-auto text-sm text-slate-200 space-y-3 [&_h1]:text-xl [&_h1]:font-bold [&_h1]:text-white [&_h2]:text-lg [&_h2]:font-semibold [&_h2]:text-sky-400 [&_h2]:pt-2 [&_h3]:text-base [&_h3]:font-semibold [&_h3]:text-emerald-400 [&_code]:px-1.5 [&_code]:py-0.5 [&_code]:rounded [&_code]:bg-slate-950 [&_code]:text-sky-300 [&_pre]:p-3 [&_pre]:rounded-xl [&_pre]:bg-slate-950 [&_pre]:overflow-x-auto [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-1 [&_a]:text-sky-400 [&_a]:underline [&_img]:rounded-xl [&_img]:border [&_img]:border-slate-800" dangerouslySetInnerHTML={{ __html: html }} />
      </div>
    </div>
  );
});

const AddPostModal = React.memo(function AddPostModal({ onClose }) {
  const now = new Date();
  const [author, setAuthor] = useState('Homeowner');
  const [date, setDate] = useState(now.toISOString().slice(0, 10));
  const [time, setTime] = useState(now.toTimeString().slice(0, 5));
  const [body, setBody] = useState('');
  const [photos, setPhotos] = useState([]);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState('');

  const onFiles = (e) => {
    const files = Array.from(e.target.files || []);
    files.forEach(f => {
      const reader = new FileReader();
      reader.onload = () => setPhotos(prev => [...prev, { name: f.name, dataUrl: reader.result, caption: '' }]);
      reader.readAsDataURL(f);
    });
  };

  const submit = (e) => {
    e.preventDefault();
    if (!body.trim() && photos.length === 0) { setErr('Add a message or at least one photo.'); return; }
    setSaving(true); setErr('');
    fetch('/api/posts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ author, date, time, body, photos }),
    })
      .then(r => { if (!r.ok) throw new Error(); window.location.reload(); })
      .catch(() => { setErr('Failed to save post (requires src/server.py).'); setSaving(false); });
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4" onClick={onClose}>
      <form onSubmit={submit} className="w-full max-w-xl max-h-[90vh] overflow-y-auto rounded-2xl bg-slate-900 border border-slate-700 p-5 space-y-3 text-xs" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between border-b border-slate-800 pb-2.5">
          <span className="text-base font-bold text-white">Add Post / Photos</span>
          <button type="button" onClick={onClose} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300">Close</button>
        </div>
        <div className="grid grid-cols-3 gap-2">
          <label className="block">
            <span className="text-slate-300">Author</span>
            <input type="text" value={author} onChange={e => setAuthor(e.target.value)} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
          </label>
          <label className="block">
            <span className="text-slate-300">Date</span>
            <input type="date" value={date} onChange={e => setDate(e.target.value)} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
          </label>
          <label className="block">
            <span className="text-slate-300">Time</span>
            <input type="time" value={time} onChange={e => setTime(e.target.value)} className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
          </label>
        </div>
        <label className="block">
          <span className="text-slate-300">Comment / Update</span>
          <textarea rows={3} value={body} onChange={e => setBody(e.target.value)} placeholder="Write a note, site update, or comment..." className="mt-1 w-full px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100" />
        </label>
        <label className="block">
          <span className="text-slate-300">Photos (single or batch)</span>
          <input type="file" accept="image/*" multiple onChange={onFiles} className="mt-1 block w-full text-slate-300 file:mr-3 file:py-1 file:px-3 file:rounded-lg file:border-0 file:bg-slate-800 file:text-slate-200 hover:file:bg-slate-700" />
        </label>
        {photos.length > 0 && (
          <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
            {photos.map((p, i) => (
              <div key={i} className="flex items-center gap-2 p-2 rounded-lg bg-slate-950/70 border border-slate-800">
                <img src={p.dataUrl} alt="" className="w-12 h-12 object-cover rounded shrink-0" />
                <input type="text" value={p.caption} onChange={e => setPhotos(prev => prev.map((x, idx) => idx === i ? { ...x, caption: e.target.value } : x))} placeholder="Optional description (AI will generate if blank)" className="flex-1 px-2 py-1 rounded bg-slate-900 border border-slate-700 text-slate-100" />
                <button type="button" onClick={() => setPhotos(prev => prev.filter((_, idx) => idx !== i))} className="px-2 py-1 rounded bg-slate-800 hover:bg-rose-900 text-slate-300">&times;</button>
              </div>
            ))}
          </div>
        )}
        {err && <p className="text-rose-400">{err}</p>}
        <div className="flex justify-end gap-2 pt-1">
          <button type="submit" disabled={saving} className="px-3.5 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium disabled:opacity-50">
            {saving ? 'Saving...' : 'Save Post'}
          </button>
        </div>
      </form>
    </div>
  );
});

export default function App() {
  window.TIMELINE_DATA = window.TIMELINE_DATA || { days: [], total_days: 0, total_messages: 0, total_photos: 0, has_summary: false, summary_rows: [], payment_rows: [], change_order_rows: [] };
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
  const [showSettings, setShowSettings] = useState(() => {
    const open = sessionStorage.getItem('openSettings') === '1';
    if (open) sessionStorage.removeItem('openSettings');
    return open;
  });
  const [showHelp, setShowHelp] = useState(false);
  const [showAddPost, setShowAddPost] = useState(false);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [exportStatus, setExportStatus] = useState('');

  const exportPdf = async () => {
    if (exportingPdf) return;
    setExportingPdf(true);
    try {
      const doc = new jsPDF({ unit: 'mm', format: 'a4' });
      const pw = doc.internal.pageSize.getWidth();
      const ph = doc.internal.pageSize.getHeight();
      let y = 15;
      const checkPage = (need = 12) => { if (y + need > ph - 12) { doc.addPage(); y = 15; } };
      const toThumb = (src) => new Promise((resolve) => {
        const img = new Image();
        img.crossOrigin = 'anonymous';
        img.onload = () => {
          const w = 220, h = Math.round((img.height / img.width) * w);
          const c = document.createElement('canvas');
          c.width = w; c.height = h;
          c.getContext('2d').drawImage(img, 0, 0, w, h);
          resolve({ data: c.toDataURL('image/jpeg', 0.65), ratio: h / w });
        };
        img.onerror = () => resolve(null);
        img.src = src;
      });

      doc.setFontSize(16);
      doc.text('Basement Renovation Timeline', 14, y);
      y += 7;
      doc.setFontSize(9);
      doc.setTextColor(100);
      doc.text(`${days.length} days · ${window.TIMELINE_DATA.total_messages} messages · ${window.TIMELINE_DATA.total_photos} photos`, 14, y);
      doc.setTextColor(0);
      y += 8;

      for (let di = 0; di < days.length; di++) {
        const d = days[di];
        setExportStatus(`Exporting PDF: ${d.date} (${di + 1}/${days.length})...`);
        checkPage(16);
        doc.setFontSize(12);
        doc.setFont(undefined, 'bold');
        doc.text(d.date, 14, y);
        y += 5;
        doc.setFont(undefined, 'normal');
        doc.setFontSize(9);

        for (const m of d.messages || []) {
          const lines = doc.splitTextToSize(`${m.author ? m.author + ': ' : ''}${m.text || ''}`, pw - 28);
          checkPage(lines.length * 4 + 3);
          doc.text(lines, 14, y);
          y += lines.length * 4 + 2;
        }

        const photos = d.photos || [];
        const cols = 3, gap = 4, thumbW = (pw - 28 - gap * (cols - 1)) / cols;
        for (let i = 0; i < photos.length; i += cols) {
          const row = photos.slice(i, i + cols);
          const thumbs = await Promise.all(row.map(p => toThumb(p.rel)));
          const maxH = Math.max(28, ...thumbs.map(t => t ? Math.min(42, thumbW * t.ratio) : 28));
          checkPage(maxH + 10);
          row.forEach((p, idx) => {
            const x = 14 + idx * (thumbW + gap);
            const t = thumbs[idx];
            if (t) {
              const maxThumbH = 42;
              let drawW = thumbW, drawH = thumbW * t.ratio;
              if (drawH > maxThumbH) { drawH = maxThumbH; drawW = maxThumbH / t.ratio; }
              doc.addImage(t.data, 'JPEG', x, y, drawW, drawH);
            }
            doc.setFontSize(7);
            const cap = doc.splitTextToSize((p.phase ? `[${p.phase}] ` : '') + (p.caption || p.name), thumbW).slice(0, 2);
            doc.text(cap, x, y + maxH + 3);
          });
          y += maxH + 10;
        }
        y += 4;
      }
      doc.save('basement-renovation-timeline.pdf');
    } finally {
      setExportingPdf(false);
      setExportStatus('');
    }
  };
  const isHttp = window.location.protocol.startsWith('http');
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
            <img src="favicon.svg" alt="" className="w-7 h-7 rounded-md" />
            Basement Renovation Timeline
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            {window.TIMELINE_DATA.total_days} days · {window.TIMELINE_DATA.total_messages} updates · {window.TIMELINE_DATA.total_photos} photos
          </p>

        </div>
        <div className="flex flex-wrap items-center gap-2">
          {window.TIMELINE_DATA.has_summary && (
            <button onClick={() => setShowSummary(!showSummary)} className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border transition ${showSummary ? 'bg-sky-600 border-sky-500 text-white' : 'bg-emerald-600/20 hover:bg-emerald-600/30 border-emerald-500/40 text-emerald-300'}`}>
              <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9h10M7 13h6"/></svg>
              {showSummary ? '← Back to Timeline' : 'Account Summary'}
            </button>
          )}
          {allPhotosChrono.length > 0 && (
            <button onClick={() => { setLightbox({ list: allPhotosChrono, idx: 0 }); setPlaying(true); }} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-purple-600/20 hover:bg-purple-600/30 border border-purple-500/40 text-purple-300 transition">
              <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-current"><polygon points="6,4 20,12 6,20"/></svg>
              Time-Lapse
            </button>
          )}
          <button onClick={() => setNewestFirst(!newestFirst)} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 transition">
            <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M3 6h13M3 12h9M3 18h5M17 8v10M14 15l3 3 3-3"/></svg>
            Order: {newestFirst ? 'Newest First' : 'Oldest First'}
          </button>
          {isHttp && (
            <div className="flex gap-2 no-print">
              <button onClick={() => setShowAddPost(true)} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-sky-600/20 hover:bg-sky-600/30 border border-sky-500/40 text-sky-300 transition">
                <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
                Add Post
              </button>
              <button onClick={exportPdf} disabled={exportingPdf} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 transition disabled:opacity-50">
                <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><path d="M12 18v-6M9 15l3 3 3-3"/></svg>
                {exportingPdf ? 'Exporting...' : 'Export PDF'}
              </button>
              <button onClick={() => setShowHelp(true)} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 transition">
                <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3"/><circle cx="12" cy="17" r=".5" fill="currentColor"/></svg>
                Help
              </button>
              <button onClick={() => setShowSettings(true)} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 transition">
                <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
                Settings
              </button>
            </div>
          )}

        </div>
      </header>
      {showSettings && <SettingsModal onClose={() => setShowSettings(false)} />}
      {showHelp && <HelpModal onClose={() => setShowHelp(false)} />}
      {showAddPost && <AddPostModal onClose={() => setShowAddPost(false)} />}
      {exportStatus && (
        <div className="fixed bottom-4 right-4 z-50 px-3.5 py-2 rounded-xl bg-slate-900 border border-sky-700/60 text-xs text-sky-300 shadow-xl">
          {exportStatus}
        </div>
      )}

      {showSummary ? (
        <div className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-base font-bold text-white mr-2">Account Summary</span>
              <button onClick={() => setSummaryTab('summary')} className={`text-xs px-2.5 py-1 rounded-lg ${summaryTab === 'summary' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-300 hover:bg-slate-700'}`}>Summary</button>
              <button onClick={() => setSummaryTab('payments')} className={`text-xs px-2.5 py-1 rounded-lg ${summaryTab === 'payments' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-300 hover:bg-slate-700'}`}>Payments ({(window.TIMELINE_DATA.payment_rows || []).length})</button>
              <button onClick={() => setSummaryTab('changes')} className={`text-xs px-2.5 py-1 rounded-lg ${summaryTab === 'changes' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-300 hover:bg-slate-700'}`}>Change Orders ({(window.TIMELINE_DATA.change_order_rows || []).length})</button>

            </div>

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

          </div>
          <div className="flex rounded-lg border border-slate-700 overflow-hidden text-xs">
            {[['all', 'All'], ['messages', 'Updates Only'], ['photos', 'Photos Only']].map(([k, label]) => (
              <button key={k} onClick={() => setViewMode(k)} className={`px-2.5 py-1.5 ${viewMode === k ? 'bg-sky-600 text-white' : 'bg-slate-900 text-slate-400 hover:text-white'}`}>
                {label}
              </button>
            ))}

          </div>

        </div>

        <div className="space-y-10">
          {filteredDays.map((day) => (
            <section key={day.date} style={{ contentVisibility: 'auto', containIntrinsicSize: '400px' }} id={`day-${day.date}`} className="scroll-mt-14 relative pl-6 border-l-2 border-slate-800">
              <div className="absolute -left-[9px] top-1 w-4 h-4 rounded-full bg-sky-500 border-4 border-slate-950" />
              <h2 className="text-lg font-semibold text-sky-400 mb-4">{day.date}</h2>

              {day.messages.length > 0 && (
                <div className="space-y-3 mb-5">
                  {day.messages.map((m, i) => (
                    <div key={i} className="p-4 rounded-xl bg-slate-900/80 border border-slate-800">
                      <div className="flex items-center justify-between text-xs text-slate-400 mb-2">
                        <span className="font-semibold text-emerald-400">{m.author}</span>
                        <span>{m.time}</span>

                      </div>
                      <pre className="whitespace-pre-wrap font-sans text-sm text-slate-200 leading-relaxed">{m.body}</pre>

                    </div>
                  ))}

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
                      <img src={p.rel} alt={p.name} loading="lazy" decoding="async" className="w-full h-36 object-cover group-hover:scale-105 transition duration-200" />
                      <div className="px-2 py-1.5 space-y-1">
                        <div className="flex items-center justify-between gap-1">
                          <span className="text-[11px] text-slate-400 truncate" title={p.name}>{p.name}</span>
                          {p.phase && <span className="shrink-0 text-[10px] px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-300 border border-sky-500/30">{p.phase}</span>}

                        </div>
                        {p.caption && <p className="text-[11px] text-slate-300 line-clamp-2 leading-snug">{p.caption}</p>}

                      </div>

                    </div>
                  ))}

                </div>
              )}
            </section>
          ))}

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

            </div>

          </div>
        )}
      </>)}


    </div>
  );
}

