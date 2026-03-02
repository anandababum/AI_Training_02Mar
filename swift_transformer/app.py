#!/usr/bin/env python3
"""
Swift MT103 → ISO 20022 pacs.008.001.09  |  Web Dashboard
Uses only Python standard library (no Flask / third-party packages).

Reads  : C:/OFC_Local/TechDays_2026/Swift_MT/   (*.txt  MT103 messages)
Writes : C:/OFC_Local/TechDays_2026/Swift_MX/   (*.xml  pacs.008.001.09)

Run:  python app.py
URL:  http://localhost:7074
"""

import json
import os
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

# ── ensure the transformer module can be imported regardless of cwd ────────────
sys.path.insert(0, str(Path(__file__).parent))
import transformer

PORT    = 7074
MT_DIR  = Path('C:/OFC_Local/TechDays_2026/Swift_MT')
MX_DIR  = Path('C:/OFC_Local/TechDays_2026/Swift_MX')

# ─────────────────────────────────────────────────────────────────────────────
# Business logic helpers
# ─────────────────────────────────────────────────────────────────────────────

def _mt_files() -> list[Path]:
    return sorted(MT_DIR.glob('*.txt'))


def _mx_files() -> list[Path]:
    return sorted(MX_DIR.glob('*.xml'))


def _get_status() -> dict:
    mt = [p.name for p in _mt_files()]
    mx = [p.name for p in _mx_files()]
    rows = []
    for name in mt:
        stem       = Path(name).stem
        out_name   = f'PACS008_{stem}.xml'
        transformed = out_name in mx
        rows.append({
            'input':       name,
            'output':      out_name if transformed else None,
            'transformed': transformed,
        })
    return {'inputs': rows, 'outputs': mx}


def _transform_one(filename: str) -> dict:
    src = MT_DIR / filename
    if not src.exists():
        return {'status': 'error', 'input': filename, 'error': 'File not found'}
    return transformer.transform_file(src, MX_DIR)


def _transform_all() -> list[dict]:
    return [transformer.transform_file(p, MX_DIR) for p in _mt_files()]


# ─────────────────────────────────────────────────────────────────────────────
# Background watcher — auto-transforms new MT103 files every 10 s
# ─────────────────────────────────────────────────────────────────────────────

_seen: set[str] = set()

def _watcher():
    """Poll Swift_MT every 10 s; transform any file not yet in Swift_MX."""
    global _seen
    while True:
        try:
            for p in _mt_files():
                out_name = f'PACS008_{p.stem}.xml'
                if out_name not in _seen and not (MX_DIR / out_name).exists():
                    result = transformer.transform_file(p, MX_DIR)
                    if result['status'] == 'ok':
                        print(f'[watcher] auto-transformed {p.name} → {out_name}')
                        _seen.add(out_name)
                    else:
                        print(f'[watcher] error on {p.name}: {result.get("error")}')
                elif (MX_DIR / out_name).exists():
                    _seen.add(out_name)
        except Exception as exc:
            print(f'[watcher] exception: {exc}')
        time.sleep(10)


# ─────────────────────────────────────────────────────────────────────────────
# Embedded HTML dashboard (Temenos Composable Explorer theme)
# Colors sourced from Temenos Journey / UUX design system tokens
# ─────────────────────────────────────────────────────────────────────────────

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Temenos Payments Hub Transformer</title>
<link rel="icon" type="image/jpeg" href="data:image/jpeg;base64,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"/>
<style>
  :root {
    /* ── Temenos primary palette (Journey API / UUX tokens) ── */
    --t-50:   #E3E7F1;
    --t-100:  #BCC9E1;
    --t-200:  #91AAD0;
    --t-300:  #618BBE;
    --t-400:  #3A6DAC;
    --t-500:  #174F9A;   /* brand primary */
    --t-600:  #154489;
    --t-700:  #113671;
    --t-800:  #0C2A5A;
    --t-900:  #081D42;   /* brand darkest */

    /* ── Surfaces ── */
    --surface:  #FFFFFF;
    --lvl1:     #F0F3FA;
    --lvl2:     #E3E7F1;
    --border:   #D0D9EE;

    /* ── Text ── */
    --text-primary:   #1C2234;
    --text-secondary: #4D576C;
    --text-muted:     #7A869B;
    --text-inverse:   #FFFFFF;

    /* ── Semantic ── */
    --ok:   #2E7D32;
    --ok-bg:#E8F5E9;
    --err:  #C62828;
    --err-bg:#FFEBEE;
    --warn: #E65100;
    --warn-bg:#FFF3E0;

    /* ── Layout ── */
    --header-h: 60px;
    --radius:   8px;
    --radius-sm:4px;
    --shadow:   0 2px 8px rgba(8,29,66,.12);
    --shadow-md:0 4px 20px rgba(8,29,66,.16);
  }
  /* ═══════════════════════════════════════════════════════════════
     Base
  ═══════════════════════════════════════════════════════════════ */
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  body {
    font-family: 'Segoe UI', 'Inter', system-ui, Arial, sans-serif;
    background: var(--lvl1);
    color: var(--text-primary);
    min-height: 100vh;
    font-size: 14px;
    line-height: 1.5;
  }

  /* ═══════════════════════════════════════════════════════════════
     Top navigation bar  (Temenos dark-gradient header)
  ═══════════════════════════════════════════════════════════════ */
  .topbar {
    height: var(--header-h);
    background: linear-gradient(135deg, var(--t-600) 0%, var(--t-900) 100%);
    display: flex;
    align-items: center;
    padding: 0 1.5rem;
    gap: 1rem;
    box-shadow: 0 2px 12px rgba(8,29,66,.35);
    position: sticky;
    top: 0;
    z-index: 100;
  }

  /* Temenos wordmark block */
  .topbar-brand {
    display: flex;
    align-items: center;
    gap: .75rem;
    text-decoration: none;
    flex-shrink: 0;
  }
  .topbar-logo {
    height: 34px;
    display: flex; align-items: center;
    flex-shrink: 0;
  }
  .topbar-logo img { height: 34px; width: auto; display: block; }
  .topbar-wordmark {
    display: flex; flex-direction: column;
  }
  .topbar-wordmark .product { font-size: .7rem; font-weight: 400; color: rgba(255,255,255,.65); letter-spacing: .08em; text-transform: uppercase; }
  .topbar-wordmark .title   { font-size: .95rem; font-weight: 600; color: #fff; letter-spacing: .01em; }

  /* Divider */
  .topbar-divider {
    width: 1px; height: 28px;
    background: rgba(255,255,255,.2);
    margin: 0 .5rem;
    flex-shrink: 0;
  }

  .topbar-subtitle {
    font-size: .78rem;
    color: rgba(255,255,255,.7);
    font-weight: 400;
    flex: 1;
  }

  /* Topbar right-side controls */
  .topbar-actions { display: flex; align-items: center; gap: .75rem; }

  /* Watcher dot */
  .watcher-badge {
    display: flex; align-items: center; gap: .4rem;
    font-size: .72rem; color: rgba(255,255,255,.7);
    background: rgba(255,255,255,.1);
    border: 1px solid rgba(255,255,255,.18);
    border-radius: 20px;
    padding: .28rem .75rem;
  }
  .watcher-dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: #4CAF50;
    box-shadow: 0 0 0 2px rgba(76,175,80,.3);
    animation: pulse 2s ease-in-out infinite;
  }
  @keyframes pulse {
    0%, 100% { box-shadow: 0 0 0 2px rgba(76,175,80,.3); }
    50%       { box-shadow: 0 0 0 5px rgba(76,175,80,.12); }
  }

  /* ═══════════════════════════════════════════════════════════════
     Breadcrumb / sub-header
  ═══════════════════════════════════════════════════════════════ */
  .subheader {
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: .6rem 1.5rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
  }
  .breadcrumb {
    display: flex; align-items: center; gap: .4rem;
    font-size: .75rem; color: var(--text-muted);
  }
  .breadcrumb .sep { color: var(--border); }
  .breadcrumb .current { color: var(--t-500); font-weight: 600; }

  .subheader-meta {
    font-size: .72rem;
    color: var(--text-muted);
  }
  .subheader-meta span { color: var(--t-500); font-weight: 600; }

  /* ═══════════════════════════════════════════════════════════════
     Page content
  ═══════════════════════════════════════════════════════════════ */
  .page { padding: 1.5rem; }

  /* ═══════════════════════════════════════════════════════════════
     Notification toast
  ═══════════════════════════════════════════════════════════════ */
  #toast {
    display: none;
    position: fixed;
    bottom: 1.5rem; right: 1.5rem;
    min-width: 280px; max-width: 420px;
    padding: .875rem 1.1rem .875rem 1rem;
    border-radius: var(--radius);
    font-size: .82rem;
    font-weight: 500;
    z-index: 999;
    box-shadow: var(--shadow-md);
    animation: slideUp .25s ease;
    display: none;
    align-items: flex-start;
    gap: .6rem;
  }
  @keyframes slideUp {
    from { transform: translateY(12px); opacity: 0; }
    to   { transform: translateY(0);    opacity: 1; }
  }
  #toast.ok  { background: var(--ok-bg);  border-left: 4px solid var(--ok);  color: var(--ok);  }
  #toast.err { background: var(--err-bg); border-left: 4px solid var(--err); color: var(--err); }
  #toast-icon { font-size: 1rem; line-height: 1; flex-shrink: 0; margin-top: .05rem; }
  #toast-msg  { flex: 1; }

  /* ═══════════════════════════════════════════════════════════════
     Buttons
  ═══════════════════════════════════════════════════════════════ */
  .btn {
    display: inline-flex; align-items: center; gap: .4rem;
    padding: .5rem 1.1rem;
    border: none; border-radius: var(--radius-sm);
    cursor: pointer; font-size: .82rem; font-weight: 600;
    font-family: inherit;
    transition: background .15s, box-shadow .15s, transform .1s;
    white-space: nowrap;
    text-decoration: none;
  }
  .btn:active:not(:disabled) { transform: translateY(1px); }
  .btn:disabled { opacity: .5; cursor: not-allowed; }

  /* Primary — Temenos blue */
  .btn-primary {
    background: var(--t-500);
    color: #fff;
    box-shadow: 0 1px 4px rgba(23,79,154,.3);
  }
  .btn-primary:hover:not(:disabled) {
    background: var(--t-600);
    box-shadow: 0 2px 8px rgba(23,79,154,.4);
  }

  /* Outline */
  .btn-outline {
    background: transparent;
    color: var(--t-500);
    border: 1.5px solid var(--t-300);
  }
  .btn-outline:hover:not(:disabled) {
    background: var(--t-50);
    border-color: var(--t-500);
  }

  /* Ghost (subtle, for inline rows) */
  .btn-ghost {
    background: var(--lvl1);
    color: var(--t-500);
    border: 1px solid var(--border);
    padding: .3rem .75rem;
    font-size: .75rem;
  }
  .btn-ghost:hover:not(:disabled) {
    background: var(--t-50);
    border-color: var(--t-400);
  }

  /* ═══════════════════════════════════════════════════════════════
     KPI / stat cards row
  ═══════════════════════════════════════════════════════════════ */
  .kpi-row {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 1rem;
    margin-bottom: 1.5rem;
  }
  .kpi-card {
    background: var(--surface);
    border-radius: var(--radius);
    padding: 1.1rem 1.25rem;
    box-shadow: var(--shadow);
    border-top: 3px solid var(--t-300);
    position: relative;
    overflow: hidden;
  }
  .kpi-card::after {
    content: '';
    position: absolute; top: 0; right: 0; bottom: 0;
    width: 4px;
    border-radius: 0 var(--radius) var(--radius) 0;
  }
  .kpi-card.blue   { border-top-color: var(--t-500); }
  .kpi-card.green  { border-top-color: var(--ok); }
  .kpi-card.amber  { border-top-color: var(--warn); }
  .kpi-card.indigo { border-top-color: var(--t-300); }

  .kpi-card .kpi-icon {
    font-size: 1.4rem; line-height: 1;
    margin-bottom: .4rem;
  }
  .kpi-card .kpi-value {
    font-size: 2rem; font-weight: 700;
    color: var(--t-600);
    line-height: 1;
    margin-bottom: .25rem;
  }
  .kpi-card.green  .kpi-value { color: var(--ok); }
  .kpi-card.amber  .kpi-value { color: var(--warn); }
  .kpi-card.indigo .kpi-value { color: var(--t-400); }
  .kpi-card .kpi-label {
    font-size: .72rem; font-weight: 500; text-transform: uppercase;
    letter-spacing: .05em; color: var(--text-muted);
  }

  /* ═══════════════════════════════════════════════════════════════
     Section heading
  ═══════════════════════════════════════════════════════════════ */
  .section-heading {
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: .75rem;
  }
  .section-heading h2 {
    font-size: .82rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: .07em; color: var(--text-secondary);
  }
  .section-heading .line {
    flex: 1; height: 1px; background: var(--border); margin-left: .75rem;
  }

  /* ═══════════════════════════════════════════════════════════════
     File grid (2 panels side by side)
  ═══════════════════════════════════════════════════════════════ */
  .file-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 1.25rem;
    margin-bottom: 1.5rem;
  }

  /* ═══════════════════════════════════════════════════════════════
     Card / Panel
  ═══════════════════════════════════════════════════════════════ */
  .card {
    background: var(--surface);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    overflow: hidden;
    border: 1px solid var(--border);
  }

  .card-header {
    display: flex; align-items: center; justify-content: space-between;
    padding: .875rem 1.1rem;
    border-bottom: 1px solid var(--border);
    background: var(--lvl2);
  }
  .card-header-left {
    display: flex; align-items: center; gap: .6rem;
  }
  .card-header-icon {
    width: 28px; height: 28px;
    border-radius: var(--radius-sm);
    background: var(--t-500);
    color: #fff;
    display: flex; align-items: center; justify-content: center;
    font-size: .85rem; flex-shrink: 0;
  }
  .card-header-icon.out { background: var(--ok); }
  .card-header h3 {
    font-size: .875rem; font-weight: 600; color: var(--text-primary);
  }
  .card-header .card-sub {
    font-size: .7rem; color: var(--text-muted); margin-top: 1px;
  }

  /* Count pill */
  .pill {
    display: inline-flex; align-items: center; justify-content: center;
    min-width: 22px; height: 20px;
    background: var(--t-500); color: #fff;
    border-radius: 10px;
    font-size: .7rem; font-weight: 700;
    padding: 0 .45rem;
  }
  .pill.out { background: var(--ok); }

  /* ═══════════════════════════════════════════════════════════════
     File list rows
  ═══════════════════════════════════════════════════════════════ */
  .file-list { padding: .25rem 0; min-height: 60px; }

  .file-row {
    display: flex; align-items: center;
    padding: .6rem 1.1rem;
    border-bottom: 1px solid var(--lvl1);
    gap: .75rem;
    transition: background .12s;
  }
  .file-row:last-child { border-bottom: none; }
  .file-row:hover { background: var(--lvl1); }

  .file-icon {
    width: 30px; height: 30px; flex-shrink: 0;
    border-radius: var(--radius-sm);
    display: flex; align-items: center; justify-content: center;
    font-size: .8rem; font-weight: 700; color: #fff;
  }
  .file-icon.mt  { background: var(--t-400); }
  .file-icon.mx  { background: var(--ok); }

  .file-body { flex: 1; min-width: 0; }
  .file-name {
    font-size: .82rem; font-weight: 600; color: var(--text-primary);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .file-meta { font-size: .7rem; color: var(--text-muted); margin-top: .1rem; }

  .status-chip {
    display: inline-flex; align-items: center; gap: .3rem;
    padding: .2rem .6rem;
    border-radius: 20px;
    font-size: .68rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: .04em; white-space: nowrap; flex-shrink: 0;
  }
  .chip-done    { background: var(--ok-bg);   color: var(--ok);   }
  .chip-pending { background: var(--warn-bg);  color: var(--warn); }
  .chip-err     { background: var(--err-bg);   color: var(--err);  }
  .chip-dot { width: 5px; height: 5px; border-radius: 50%; background: currentColor; flex-shrink: 0; }

  .empty-state {
    padding: 2.5rem 1rem;
    text-align: center;
  }
  .empty-state .empty-icon { font-size: 1.8rem; margin-bottom: .5rem; opacity: .4; }
  .empty-state p { font-size: .8rem; color: var(--text-muted); }

  /* ═══════════════════════════════════════════════════════════════
     Activity log card
  ═══════════════════════════════════════════════════════════════ */
  .log-card .card-header-icon { background: var(--t-800); }
  .log-wrap {
    background: var(--t-900);
    padding: .75rem 1rem;
    min-height: 100px;
    max-height: 200px;
    overflow-y: auto;
    font-family: 'Cascadia Code', 'Consolas', 'Courier New', monospace;
    font-size: .75rem;
    line-height: 1.7;
    color: rgba(255,255,255,.65);
  }
  .log-wrap::-webkit-scrollbar { width: 4px; }
  .log-wrap::-webkit-scrollbar-track { background: transparent; }
  .log-wrap::-webkit-scrollbar-thumb { background: rgba(255,255,255,.15); border-radius: 2px; }

  .log-ok   { color: #81C784; }
  .log-err  { color: #EF9A9A; }
  .log-info { color: #90CAF9; }
  .log-ts   { color: rgba(255,255,255,.3); font-size: .68rem; margin-right: .4rem; }

  /* ═══════════════════════════════════════════════════════════════
     Spinner
  ═══════════════════════════════════════════════════════════════ */
  @keyframes spin { to { transform: rotate(360deg); } }
  .spinner {
    display: inline-block; width: 13px; height: 13px;
    border: 2px solid rgba(255,255,255,.4);
    border-top-color: #fff;
    border-radius: 50%;
    animation: spin .55s linear infinite;
    vertical-align: middle;
  }

  /* ═══════════════════════════════════════════════════════════════
     Process flow visual (header strip)
  ═══════════════════════════════════════════════════════════════ */
  .flow-strip {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: .875rem 1.5rem;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0;
    margin-bottom: 1.5rem;
    box-shadow: var(--shadow);
  }
  .flow-step {
    display: flex; align-items: center; gap: .6rem;
    padding: .3rem .9rem;
  }
  .flow-step-icon {
    width: 32px; height: 32px;
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: .75rem; font-weight: 700; color: #fff; flex-shrink: 0;
  }
  .flow-step-icon.s1 { background: var(--t-400); }
  .flow-step-icon.s2 { background: var(--t-600); }
  .flow-step-icon.s3 { background: var(--ok);    }
  .flow-step-text { display: flex; flex-direction: column; }
  .flow-step-text .fs-label { font-size: .62rem; text-transform: uppercase; letter-spacing: .06em; color: var(--text-muted); }
  .flow-step-text .fs-value { font-size: .78rem; font-weight: 600; color: var(--text-primary); }
  .flow-arrow {
    font-size: .9rem; color: var(--t-300);
    margin: 0 .2rem;
    flex-shrink: 0;
  }
</style>
</head>
<body>

<!-- ═══════════════════════════════════════════════════════
     Top Navigation Bar
═══════════════════════════════════════════════════════ -->
<header class="topbar">
  <a class="topbar-brand" href="#">
    <div class="topbar-logo">
      <img src="data:image/jpeg;base64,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" alt="TPH Logo"/>
    </div>
    <div class="topbar-wordmark">
      <span class="product">Temenos Payments Hub</span>
      <span class="title">Swift MT &rarr; ISO 20022 Transformer</span>
    </div>
  </a>

  <div class="topbar-actions">
    <div class="watcher-badge">
      <div class="watcher-dot"></div>
      Auto-watch active
    </div>
    <button class="btn btn-primary" id="transformAllBtn" onclick="transformAll()">
      Transform All
    </button>
  </div>
</header>

<div class="subheader">
  <div class="subheader-meta">
    Input: <span>C:\OFC_Local\TechDays_2026\Swift_MT</span>
    &nbsp;&nbsp;|&nbsp;&nbsp;
    Output: <span>C:\OFC_Local\TechDays_2026\Swift_MX</span>
  </div>
</div>

<!-- ═══════════════════════════════════════════════════════
     Page
═══════════════════════════════════════════════════════ -->
<div class="page">

  <!-- Process flow strip -->
  <div class="flow-strip">
    <div class="flow-step">
      <div class="flow-step-icon s1">MT</div>
      <div class="flow-step-text">
        <span class="fs-label">Input format</span>
        <span class="fs-value">Swift MT103</span>
      </div>
    </div>
    <span class="flow-arrow">&rsaquo;</span>
    <div class="flow-step">
      <div class="flow-step-icon s2">ISO</div>
      <div class="flow-step-text">
        <span class="fs-label">Standard</span>
        <span class="fs-value">ISO 20022</span>
      </div>
    </div>
    <span class="flow-arrow">&rsaquo;</span>
    <div class="flow-step">
      <div class="flow-step-icon s3">MX</div>
      <div class="flow-step-text">
        <span class="fs-label">Output schema</span>
        <span class="fs-value">pacs.008.001.09</span>
      </div>
    </div>
  </div>

  <!-- KPI row -->
  <div class="kpi-row">
    <div class="kpi-card blue">
      <div class="kpi-icon">&#128196;</div>
      <div class="kpi-value" id="stat-inputs">—</div>
      <div class="kpi-label">MT103 input files</div>
    </div>
    <div class="kpi-card green">
      <div class="kpi-icon">&#10003;</div>
      <div class="kpi-value" id="stat-transformed">—</div>
      <div class="kpi-label">Transformed</div>
    </div>
    <div class="kpi-card amber">
      <div class="kpi-icon">&#8987;</div>
      <div class="kpi-value" id="stat-pending">—</div>
      <div class="kpi-label">Pending</div>
    </div>
    <div class="kpi-card indigo">
      <div class="kpi-icon">&#128196;</div>
      <div class="kpi-value" id="stat-outputs">—</div>
      <div class="kpi-label">pacs.008 outputs</div>
    </div>
  </div>

  <!-- File panels -->
  <div class="section-heading">
    <h2>Message Files</h2>
    <div class="line"></div>
    <button class="btn btn-outline" style="margin-left:.75rem;font-size:.75rem;" onclick="loadStatus()">
      &#8635; Refresh
    </button>
  </div>

  <div class="file-grid">

    <!-- Input panel -->
    <div class="card">
      <div class="card-header">
        <div class="card-header-left">
          <div class="card-header-icon">MT</div>
          <div>
            <h3>Input &mdash; Swift MT103</h3>
            <div class="card-sub">C:\...\Swift_MT\ &nbsp;&bull;&nbsp; *.txt</div>
          </div>
        </div>
        <span class="pill" id="input-badge">0</span>
      </div>
      <div class="file-list" id="input-list">
        <div class="empty-state">
          <div class="empty-icon">&#128196;</div>
          <p>Loading&hellip;</p>
        </div>
      </div>
    </div>

    <!-- Output panel -->
    <div class="card">
      <div class="card-header">
        <div class="card-header-left">
          <div class="card-header-icon out">MX</div>
          <div>
            <h3>Output &mdash; pacs.008.001.09</h3>
            <div class="card-sub">C:\...\Swift_MX\ &nbsp;&bull;&nbsp; *.xml</div>
          </div>
        </div>
        <span class="pill out" id="output-badge">0</span>
      </div>
      <div class="file-list" id="output-list">
        <div class="empty-state">
          <div class="empty-icon">&#128196;</div>
          <p>Loading&hellip;</p>
        </div>
      </div>
    </div>

  </div>

  <!-- Activity log -->
  <div class="section-heading" style="margin-top:.25rem;">
    <h2>Activity Log</h2>
    <div class="line"></div>
  </div>
  <div class="card log-card">
    <div class="card-header">
      <div class="card-header-left">
        <div class="card-header-icon">&#9998;</div>
        <div>
          <h3>Console</h3>
          <div class="card-sub">Transform events &amp; errors</div>
        </div>
      </div>
      <button class="btn btn-ghost" onclick="clearLog()">Clear</button>
    </div>
    <div class="log-wrap" id="log">
<span class="log-info"><span class="log-ts">--:--:--</span>System ready. Watching Swift_MT for MT103 files.</span>
    </div>
  </div>

</div><!-- /page -->

<!-- Toast notification -->
<div id="toast" role="alert">
  <span id="toast-icon"></span>
  <span id="toast-msg"></span>
</div>

<script>
// ─── Log ──────────────────────────────────────────────────────────────────────
function logMsg(msg, type = 'info') {
  const el   = document.getElementById('log');
  const line = document.createElement('div');
  const ts   = new Date().toLocaleTimeString('en-GB');
  line.innerHTML = `<span class="log-ts">${ts}</span><span class="log-${type}">${msg}</span>`;
  el.appendChild(line);
  el.scrollTop = el.scrollHeight;
}
function clearLog() {
  document.getElementById('log').innerHTML = '';
  logMsg('Log cleared.', 'info');
}

// ─── Toast ────────────────────────────────────────────────────────────────────
let _toastTimer;
function showToast(msg, type) {
  const el = document.getElementById('toast');
  document.getElementById('toast-icon').textContent = type === 'ok' ? '\u2713' : '\u2717';
  document.getElementById('toast-msg').textContent  = msg;
  el.className = type;
  el.style.display = 'flex';
  clearTimeout(_toastTimer);
  _toastTimer = setTimeout(() => { el.style.display = 'none'; }, 4500);
}

// ─── Render ───────────────────────────────────────────────────────────────────
function render(data) {
  const inputs  = data.inputs  || [];
  const outputs = data.outputs || [];

  const transformed = inputs.filter(r => r.transformed).length;
  const pending     = inputs.filter(r => !r.transformed).length;

  document.getElementById('stat-inputs').textContent      = inputs.length;
  document.getElementById('stat-transformed').textContent = transformed;
  document.getElementById('stat-pending').textContent     = pending;
  document.getElementById('stat-outputs').textContent     = outputs.length;
  document.getElementById('input-badge').textContent      = inputs.length;
  document.getElementById('output-badge').textContent     = outputs.length;

  // Input list
  const inList = document.getElementById('input-list');
  if (inputs.length === 0) {
    inList.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">&#128196;</div>
        <p>No MT103 files found in Swift_MT/</p>
      </div>`;
  } else {
    inList.innerHTML = inputs.map(row => `
      <div class="file-row">
        <div class="file-icon mt">MT</div>
        <div class="file-body">
          <div class="file-name">${row.input}</div>
          <div class="file-meta">${row.output ? 'Output: ' + row.output : 'Awaiting transformation'}</div>
        </div>
        <span class="status-chip ${row.transformed ? 'chip-done' : 'chip-pending'}">
          <span class="chip-dot"></span>
          ${row.transformed ? 'Done' : 'Pending'}
        </span>
        <button class="btn btn-ghost" onclick="transformOne('${row.input}')">
          &#9654; Run
        </button>
      </div>`).join('');
  }

  // Output list
  const outList = document.getElementById('output-list');
  if (outputs.length === 0) {
    outList.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">&#128196;</div>
        <p>No pacs.008 files yet in Swift_MX/</p>
      </div>`;
  } else {
    outList.innerHTML = outputs.map(name => `
      <div class="file-row">
        <div class="file-icon mx">MX</div>
        <div class="file-body">
          <div class="file-name">${name}</div>
          <div class="file-meta">ISO 20022 &nbsp;&bull;&nbsp; pacs.008.001.09 &nbsp;&bull;&nbsp; UTF-8 XML</div>
        </div>
        <span class="status-chip chip-done">
          <span class="chip-dot"></span>
          Validated
        </span>
      </div>`).join('');
  }
}

// ─── API ──────────────────────────────────────────────────────────────────────
async function loadStatus() {
  try {
    const res  = await fetch('/api/files');
    const data = await res.json();
    render(data);
  } catch (e) {
    logMsg('Failed to load status: ' + e, 'err');
  }
}

async function transformOne(filename) {
  logMsg(`Transforming ${filename} &hellip;`, 'info');
  try {
    const res    = await fetch('/transform/' + encodeURIComponent(filename), { method: 'POST' });
    const result = await res.json();
    if (result.status === 'ok') {
      logMsg(`&#10003; ${result.input} &rarr; ${result.output} &nbsp; (${result.amount} &nbsp; ${result.valueDate})`, 'ok');
      showToast('Transformed: ' + result.output, 'ok');
    } else {
      logMsg(`&#10007; ${result.input}: ${result.error}`, 'err');
      showToast('Error: ' + result.error, 'err');
    }
  } catch (e) {
    logMsg('Request failed: ' + e, 'err');
  }
  await loadStatus();
}

async function transformAll() {
  const btn = document.getElementById('transformAllBtn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>&nbsp; Processing&hellip;';
  logMsg('Running Transform All &hellip;', 'info');
  try {
    const res     = await fetch('/transform-all', { method: 'POST' });
    const results = await res.json();
    let ok = 0, err = 0;
    for (const r of results) {
      if (r.status === 'ok') {
        logMsg(`&#10003; ${r.input} &rarr; ${r.output} &nbsp;(${r.amount} &nbsp; ${r.valueDate})`, 'ok');
        ok++;
      } else {
        logMsg(`&#10007; ${r.input}: ${r.error}`, 'err');
        err++;
      }
    }
    if (results.length === 0) logMsg('No files to transform.', 'info');
    const msg = `Completed: ${ok} transformed, ${err} error(s)`;
    showToast(msg, err === 0 ? 'ok' : 'err');
    logMsg(msg, err === 0 ? 'ok' : 'err');
  } catch (e) {
    logMsg('Request failed: ' + e, 'err');
  } finally {
    btn.disabled = false;
    btn.innerHTML = 'Transform All';
  }
  await loadStatus();
}

// ─── Boot ─────────────────────────────────────────────────────────────────────
loadStatus();
setInterval(loadStatus, 15000);
</script>
</body>
</html>
"""


# ─────────────────────────────────────────────────────────────────────────────
# HTTP request handler
# ─────────────────────────────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):

    # ── send helpers ──────────────────────────────────────────────────────────

    def _send_html(self, body: str, code: int = 200):
        data = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type',   'text/html; charset=utf-8')
        self.send_header('Content-Length', len(data))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, payload, code: int = 200):
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type',   'application/json; charset=utf-8')
        self.send_header('Content-Length', len(data))
        self.end_headers()
        self.wfile.write(data)

    # ── GET ───────────────────────────────────────────────────────────────────

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == '/':
            self._send_html(HTML)
        elif path == '/api/files':
            self._send_json(_get_status())
        else:
            self._send_html('<h1>404</h1>', 404)

    # ── POST ──────────────────────────────────────────────────────────────────

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path

        if path == '/transform-all':
            results = _transform_all()
            self._send_json(results)

        elif path.startswith('/transform/'):
            raw_name = path[len('/transform/'):]
            filename = urllib.parse.unquote(raw_name)
            result   = _transform_one(filename)
            self._send_json(result)

        else:
            self._send_html('<h1>404</h1>', 404)

    # ── suppress access log spam ──────────────────────────────────────────────

    def log_message(self, fmt, *args):
        print(f'  {self.command} {self.path}  [{args[1]}]')


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    # Ensure output directory exists
    MX_DIR.mkdir(parents=True, exist_ok=True)

    # Start background watcher
    t = threading.Thread(target=_watcher, daemon=True)
    t.start()

    # Start HTTP server
    server = HTTPServer(('0.0.0.0', PORT), Handler)
    print(f'''
+----------------------------------------------------------+
|  Swift MT103 -> ISO 20022 pacs.008.001.09 Transformer   |
+----------------------------------------------------------+
|  Dashboard  ->  http://localhost:{PORT}                    |
|  Input dir  ->  {str(MT_DIR):<42}|
|  Output dir ->  {str(MX_DIR):<42}|
|  Watcher    ->  auto-transforms new files every 10 s     |
|  Press Ctrl+C to stop                                    |
+----------------------------------------------------------+
''')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nShutting down.')
        server.shutdown()
