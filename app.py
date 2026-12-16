from flask import Flask, request, render_template_string, jsonify, redirect, url_for
import re, os, time, urllib.parse
import requests as http
import pandas as pd
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

ISSUE_TYPES = [
   "No Issues",
    "Over Grading",
    "Under Grading",
    "Critical Error",
    "Method Feedback",
    "Episode Metadata",
    "Training Feedback",
    "Unusable Data",
    "Invalidte",
    "Pending Review",
    "Review Completed"
]

PACIFIC     = ZoneInfo("America/Los_Angeles")
UPLOAD_DIR  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit_csv_uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

AUDIT_COLS = ['id', 'user_name', 'dataset_name', 'sop_name', 'episode_tags']


# ────────────────────────────────────────────────────────────────────────
# Shared CSS — used by both pages. Plain string, no Jinja syntax inside,
# so it's safe to splice into each page's <style> block with a simple
# Python string concatenation (avoids fighting Jinja's {{ }} with .format).
# ────────────────────────────────────────────────────────────────────────
BASE_CSS = """
    :root {
      --bg:       #0d1117;
      --surface:  #161b22;
      --surface2: #21262d;
      --border:   #30363d;
      --accent:   #58a6ff;
      --green:    #3fb950;
      --red:      #f85149;
      --warn:     #d29922;
      --text:     #e6edf3;
      --muted:    #8b949e;
      --radius:   7px;
    }

    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      background: var(--bg);
      color: var(--text);
      font-family: 'DM Sans', sans-serif;
      font-size: 14px;
      min-height: 100vh;
      padding: 32px 20px 60px;
    }

    .container { max-width: 980px; margin: 0 auto; }

    /* ── Header ── */
    header {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 28px;
      padding-bottom: 20px;
      border-bottom: 1px solid var(--border);
    }
    .logo {
      width: 34px; height: 34px;
      background: var(--accent);
      border-radius: 8px;
      display: flex; align-items: center; justify-content: center;
      font-family: 'JetBrains Mono', monospace;
      font-weight: 700; font-size: 15px;
      color: var(--bg); flex-shrink: 0;
    }
    header h1 {
      font-family: 'JetBrains Mono', monospace;
      font-size: 17px; font-weight: 600;
      letter-spacing: -0.3px;
    }
    .badge {
      margin-left: auto;
      font-family: 'JetBrains Mono', monospace;
      font-size: 10px;
      background: var(--surface2);
      border: 1px solid var(--border);
      padding: 3px 9px;
      border-radius: 99px;
      color: var(--muted);
      letter-spacing: 0.05em;
      text-transform: uppercase;
    }

    /* ── Card Sections ── */
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      margin-bottom: 14px;
      overflow: hidden;
    }
    .card-header {
      padding: 10px 16px;
      background: var(--surface2);
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .card-title {
      font-family: 'JetBrains Mono', monospace;
      font-size: 10px; font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.1em;
      color: var(--muted);
    }
    .card-body { padding: 16px; }

    /* ── Form Elements ── */
    .fields-grid {
      display: grid;
      grid-template-columns: 1fr 1fr 1fr;
      gap: 12px;
    }
    .field label {
      display: block;
      font-size: 10px; font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.07em;
      color: var(--muted);
      margin-bottom: 6px;
    }
    input[type=text], input[type=number], input:not([type]), select, textarea {
      width: 100%;
      background: var(--bg);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 8px 11px;
      border-radius: var(--radius);
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      outline: none;
      transition: border-color 0.15s, box-shadow 0.15s;
      appearance: none;
    }
    input[type=text]:focus, input[type=number]:focus, input:not([type]):focus, select:focus, textarea:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(88,166,255,0.12);
    }
    input[disabled] {
      opacity: 0.4; cursor: default;
    }
    select {
      background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M0 0l5 5 5-5' stroke='%238b949e' stroke-width='1.5' fill='none' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
      background-repeat: no-repeat;
      background-position: right 10px center;
      padding-right: 28px;
      cursor: pointer;
    }
    select option { background: var(--surface2); color: var(--text); }
    textarea {
      resize: vertical;
      min-height: 200px;
      line-height: 1.65;
    }

    /* ── Paste textarea + read-only entry-number gutter ── */
    .paste-wrap {
      display: flex;
      align-items: stretch;
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      overflow: hidden;
    }
    .paste-wrap:focus-within {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(88,166,255,0.12);
    }
    .paste-gutter {
      flex: 0 0 36px;
      padding: 8px 6px 8px 0;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      line-height: 1.65;
      color: var(--muted);
      text-align: right;
      white-space: pre-wrap;
      overflow: hidden;
      user-select: none;
      background: var(--surface2);
      border-right: 1px solid var(--border);
    }
    .paste-gutter .wrap-mark {
      color: var(--accent);
      opacity: 0.5;
    }
    .paste-wrap textarea {
      flex: 1;
      min-width: 0;
      border: none;
      border-radius: 0;
      white-space: pre-wrap;
      word-break: break-all;
      overflow-wrap: anywhere;
      overflow-x: hidden;
      overflow-y: hidden;
      resize: none;
    }
    .paste-wrap textarea:focus {
      box-shadow: none;
    }
    .paste-legend {
      display: flex;
      gap: 16px;
      margin-top: 6px;
      font-size: 10px;
      color: var(--muted);
    }
    .paste-legend .wrap-mark {
      color: var(--accent);
      opacity: 0.5;
      font-family: 'JetBrains Mono', monospace;
    }

    /* ── Buttons ── */
    .btn {
      display: inline-flex; align-items: center; gap: 6px;
      padding: 8px 16px; border-radius: var(--radius);
      font-size: 13px; font-weight: 500;
      cursor: pointer; border: none;
      transition: all 0.15s;
      font-family: 'DM Sans', sans-serif;
      white-space: nowrap;
      text-decoration: none;
    }
    .btn-primary { background: var(--accent); color: var(--bg); }
    .btn-primary:hover { filter: brightness(1.1); }
    .btn-outline {
      background: transparent; color: var(--text);
      border: 1px solid var(--border);
    }
    .btn-outline:hover { border-color: var(--accent); color: var(--accent); }
    .btn-airtable {
      background: #1d6f42; color: #fff;
      border: 1px solid #28a05e;
    }
    .btn-airtable:hover { filter: brightness(1.15); }
    .btn-airtable:disabled { opacity: 0.5; cursor: not-allowed; filter: none; }
    .btn-ghost {
      background: transparent; color: var(--muted);
      border: 1px dashed var(--border);
      font-size: 12px; padding: 6px 12px;
    }
    .btn-ghost:hover { border-color: var(--accent); color: var(--accent); }
    .btn-remove {
      background: transparent; color: var(--muted);
      border: 1px solid transparent;
      padding: 5px 8px; font-size: 13px;
      line-height: 1;
    }
    .btn-remove:hover { color: var(--red); border-color: rgba(248,81,73,0.4); background: rgba(248,81,73,0.08); border-radius: var(--radius); }
    .btn-reset {
      background: transparent; color: var(--muted);
      border: 1px solid var(--border);
    }
    .btn-reset:hover { border-color: var(--red); color: var(--red); }

    /* ── File picker (Load Day's Data) ──
       The native <input type=file> button can't be restyled directly, so
       it's visually hidden (but still keyboard/screen-reader reachable)
       and a normal .btn label triggers it instead via its `for` target. */
    .file-input-hidden {
      position: absolute;
      width: 1px; height: 1px;
      padding: 0; margin: -1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      white-space: nowrap;
      border: 0;
    }
    .file-picker-btn { margin: 0; }

    /* ── Tabs (issue-format tabs, DS-per-operator tabs, DS-per-sample tabs) ── */
    .tab-bar {
      display: flex; gap: 2px; flex-wrap: wrap;
      background: var(--bg);
      padding: 4px;
      border-radius: 8px;
      width: fit-content;
      border: 1px solid var(--border);
      margin-bottom: 16px;
    }
    .tab-btn {
      padding: 5px 14px;
      border-radius: 5px;
      font-size: 12px; font-weight: 500;
      cursor: pointer; color: var(--muted);
      border: none; background: transparent;
      font-family: 'DM Sans', sans-serif;
      transition: all 0.15s;
      white-space: nowrap;
    }
    .tab-btn.active {
      background: var(--surface);
      color: var(--text);
      box-shadow: 0 1px 4px rgba(0,0,0,0.4);
    }
    .tab-panel { display: none; }
    .tab-panel.active { display: block; }

    /* ── Dataset Rows ── */
    .dataset-row {
      display: grid;
      grid-template-columns: 2fr 2fr auto;
      gap: 8px; margin-bottom: 8px;
      align-items: center;
    }
    .dataset-default-label {
      padding: 8px 11px;
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px; color: var(--muted);
    }

    /* ── Episode Rows (Manual Entry) ── */
    .ep-header {
      display: grid;
      grid-template-columns: 26px 3fr 2fr 2fr 36px;
      gap: 8px; padding: 0 2px;
      margin-bottom: 7px;
    }
    .col-label {
      font-size: 10px; font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.07em;
      color: var(--muted);
    }
    .ep-row {
      display: grid;
      grid-template-columns: 26px 3fr 2fr 2fr 36px;
      gap: 8px; margin-bottom: 8px;
      align-items: center;
    }
    .row-num {
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      color: var(--muted);
      text-align: right;
      user-select: none;
    }

    /* ── Issue Chips (paste mode reference) ── */
    .chips-label {
      font-size: 10px; font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.07em;
      color: var(--muted);
      display: block;
      margin-bottom: 7px;
      margin-top: 14px;
    }
    .chips-row {
      display: flex; flex-wrap: wrap; gap: 6px;
    }
    .chip {
      padding: 4px 10px;
      border-radius: 99px;
      font-size: 11px;
      font-family: 'JetBrains Mono', monospace;
      border: 1px solid var(--border);
      background: var(--surface2);
      color: var(--muted);
      cursor: pointer;
      transition: all 0.15s;
      user-select: none;
    }
    .chip:hover { border-color: var(--accent); color: var(--accent); background: rgba(88,166,255,0.08); }
    .chip.copied { border-color: var(--green); color: var(--green); background: rgba(63,185,80,0.08); }

    /* ── Format hint ── */
    .hint-block {
      background: rgba(88,166,255,0.06);
      border: 1px solid rgba(88,166,255,0.2);
      border-radius: var(--radius);
      padding: 10px 14px;
      margin-bottom: 12px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px; color: var(--muted);
      line-height: 1.8;
    }
    .hint-block strong { color: var(--accent); font-weight: 600; }

    /* ── Generate Row ── */
    .generate-bar {
      display: flex; align-items: center; gap: 14px;
      margin-top: 6px; padding-top: 6px;
      flex-wrap: wrap;
    }
    .ep-count {
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px; color: var(--green);
      display: flex; align-items: center; gap: 7px;
    }
    .ep-count::before {
      content: '';
      width: 7px; height: 7px;
      background: var(--green);
      border-radius: 50%;
      display: inline-block;
    }

    /* ── Output Section ── */
    .divider { height: 1px; background: var(--border); margin: 20px 0; }

    /* Fixed-height, independently scrollable table viewport — long tables
       stay contained instead of pushing the rest of the page down. */
    .results-scroll {
      overflow-x: auto;
      overflow-y: auto;
      max-height: 420px;
      border-radius: var(--radius);
    }
    table {
      border-collapse: collapse;
      width: 100%;
      font-size: 11px;
      font-family: 'JetBrains Mono', monospace;
    }
    th {
      background: var(--surface2);
      padding: 7px 12px;
      border: 1px solid var(--border);
      text-align: left;
      color: var(--muted);
      font-size: 9px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      white-space: nowrap;
      font-weight: 600;
      position: sticky;
      top: 0;
      z-index: 1;
    }
    td {
      padding: 6px 12px;
      border: 1px solid var(--border);
      color: var(--text);
    }
    tbody tr:hover td { background: rgba(255,255,255,0.03); }
    td a { color: var(--accent); text-decoration: none; }
    td a:hover { text-decoration: underline; }

    .upload-status {
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px; margin-top: 10px;
      min-height: 18px;
      line-height: 1.6;
    }
    .mono-pre {
      background: var(--bg);
      padding: 16px;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      white-space: pre-wrap;
      word-break: break-all;
      font-size: 11px;
      font-family: 'JetBrains Mono', monospace;
      line-height: 1.8;
      color: var(--muted);
      max-height: 320px;
      overflow-y: auto;
    }

    /* ── Alerts ── */
    .alert {
      border-radius: var(--radius);
      padding: 10px 14px;
      margin-bottom: 12px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      line-height: 1.6;
    }
    .alert-warn    { background: rgba(210,153,34,0.1); border: 1px solid rgba(210,153,34,0.4); color: var(--warn); }
    .alert-error   { background: rgba(248,81,73,0.1);  border: 1px solid rgba(248,81,73,0.4);  color: var(--red); }
    .alert-success { background: rgba(63,185,80,0.1);  border: 1px solid rgba(63,185,80,0.4);  color: var(--green); }

    /* ── Collapsible disclosure blocks (operator tables, sample tables) ── */
    .op-details {
      border: 1px solid var(--border);
      border-radius: var(--radius);
      margin-bottom: 8px;
      overflow: hidden;
    }
    .op-details summary {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px 12px;
      cursor: pointer;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      color: var(--text);
      background: var(--surface2);
      list-style: none;
      transition: background 0.15s, color 0.15s;
    }
    .op-details summary::-webkit-details-marker { display: none; }
    /* Expand/collapse chevron — rotates to point down once opened, so it's
       clear at a glance both that a row expands and whether it's expanded. */
    .op-details summary::before {
      content: '▸';
      display: inline-block;
      flex-shrink: 0;
      font-size: 10px;
      color: var(--muted);
      transition: transform 0.15s, color 0.15s;
    }
    /* Highlighted header while expanded, so it's unambiguous which row's
       data is currently showing below it. */
    .op-details[open] > summary {
      background: rgba(88,166,255,0.12);
      color: var(--accent);
      border-bottom: 1px solid var(--border);
    }
    .op-details[open] > summary::before {
      content: '▾';
      color: var(--accent);
    }
    .op-details .op-details-body { padding: 10px 12px; }

    /* Caps the whole stack of per-operator collapsibles (All Operators
       overview) at a fixed height, independently scrollable, so dozens of
       operators don't push the rest of the page down even while collapsed. */
    .op-list-scroll {
      max-height: 520px;
      overflow-y: auto;
      padding-right: 4px;
    }

    .small-note {
      font-size: 11px;
      color: var(--muted);
      font-family: 'JetBrains Mono', monospace;
      margin-top: 6px;
      line-height: 1.6;
    }

    .page-nav { margin-bottom: 16px; }

    /* ── DS checkboxes (Sample Episodes) ── */
    .ds-checks {
      display: flex; flex-wrap: wrap; gap: 8px;
    }
    .ds-check {
      display: flex; align-items: center; gap: 7px;
      padding: 6px 12px;
      border-radius: 99px;
      border: 1px solid var(--border);
      background: var(--surface2);
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      color: var(--muted);
      cursor: pointer;
      user-select: none;
      transition: all 0.15s;
    }
    .ds-check:hover { border-color: var(--accent); }
    .ds-check input[type=checkbox] {
      width: auto; margin: 0;
      accent-color: var(--accent);
      cursor: pointer;
    }
    .ds-check:has(input:checked) {
      border-color: var(--accent);
      color: var(--text);
      background: rgba(88,166,255,0.1);
    }

    /* ── Responsive ── */
    @media (max-width: 700px) {
      .fields-grid { grid-template-columns: 1fr; }
      .ep-header, .ep-row { grid-template-columns: 22px 1fr 1fr auto; }
      .ep-header .col-label:nth-child(3), .ep-row .ep-notes { display: none; }
    }
"""

HEAD = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Episode TSV Generator</title>
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;600;700&family=DM+Sans:wght@300;400;500;600&display=swap" rel="stylesheet">
  <style>
""" + BASE_CSS + """
  </style>
</head>
<body>
<div class="container">

  <header>
    <div class="logo">T</div>
    <h1>TSV Generator</h1>
    <span class="badge">Episode Data</span>
  </header>
"""

# JS shared by both pages (copying <pre> blocks to clipboard, and the
# generic per-DS tab switcher used on page 2 for operator/sample tables).
SHARED_JS = """
  function copyPre(id, btn) {
    navigator.clipboard.writeText(document.getElementById(id).innerText).then(() => {
      const orig = btn.textContent;
      btn.textContent = '✓ Copied';
      setTimeout(() => { btn.textContent = orig; }, 1600);
    });
  }

  /* ── Generic per-DS tab switcher (operator's full data, sample results) ── */
  function switchDsTab(group, key, btn) {
    const bar = btn.closest('.tab-bar');
    bar.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    document.querySelectorAll('.dstab-' + group).forEach(p => p.classList.remove('active'));
    const panel = document.getElementById('dstab-' + group + '-' + key);
    if (panel) panel.classList.add('active');
  }
"""


# ────────────────────────────────────────────────────────────────────────
# PAGE 1 — Date & SQL Query, Load Day's Data, All Operators Overview.
# ────────────────────────────────────────────────────────────────────────
PAGE1_HTML = HEAD + """
  <form method="POST" id="main-form" enctype="multipart/form-data">

    <!-- ── 1 · Date & SQL Query ── -->
    <div class="card">
      <div class="card-header">
        <span class="card-title">1 &middot; Date &amp; SQL Query</span>
      </div>
      <div class="card-body">
        <div class="fields-grid">
          <div class="field">
            <label>Month</label>
            <input type="number" name="month" min="1" max="12" value="{{ month }}" />
          </div>
          <div class="field">
            <label>Day</label>
            <input type="number" name="day" min="1" max="31" value="{{ day }}" />
          </div>
          <div class="field">
            <label>Year</label>
            <input type="number" name="year" min="2000" max="2100" value="{{ year }}" />
          </div>
        </div>
        <div style="margin-top:12px;">
          <button type="submit" name="action" value="update_query" class="btn btn-outline">Generate Query</button>
          <span class="small-note" style="display:inline; margin-left:8px;">Press Enter or click here after changing the date — the query below only updates then.</span>
        </div>

        {% if query_error %}
        <div class="alert alert-error" style="margin-top:12px">⚠ {{ query_error }}</div>
        {% elif query_text %}
        <div class="small-note">Run this against the database/UI, save the export as a CSV, then load it below.</div>
        <div style="display:flex; justify-content:flex-end; margin:10px 0 6px;">
          <button type="button" class="btn btn-outline" onclick="copyPre('query-text', this)">Copy</button>
        </div>
        <pre id="query-text" class="mono-pre">{{ query_text }}</pre>
        {% endif %}
      </div>
    </div>

    <!-- ── 2 · Load Day's Data ── -->
    <div class="card">
      <div class="card-header">
        <span class="card-title">2 &middot; Load Day's Data</span>
      </div>
      <div class="card-body">
        <input type="hidden" name="csv_path" value="{{ csv_path }}" />
        <input type="hidden" name="csv_filename" value="{{ csv_filename }}" />
        <div style="display:flex; gap:10px; align-items:center; flex-wrap:wrap;">
          <label class="btn btn-outline file-picker-btn" for="csv-file-input">Choose CSV File</label>
          <input type="file" name="csv_file" accept=".csv" id="csv-file-input" class="file-input-hidden"
                 onchange="document.getElementById('csv-file-chosen').textContent = this.files.length ? this.files[0].name : 'No file chosen';" />
          <span id="csv-file-chosen" class="small-note" style="margin-top:0">No file chosen</span>
          <button type="submit" name="action" value="upload_csv" class="btn btn-primary">Load CSV</button>
          {% if csv_filename %}
          <span class="small-note" style="margin-top:0">Loaded: <strong style="color:var(--text)">{{ csv_filename }}</strong></span>
          {% endif %}
        </div>
        {% if csv_error %}
        <div class="alert alert-error" style="margin-top:12px">⚠ {{ csv_error }}</div>
        {% endif %}
        {% if upload_message %}
        <div class="alert alert-success" style="margin-top:12px">✓ {{ upload_message }}</div>
        {% endif %}
        {% if load_error %}
        <div class="alert alert-error" style="margin-top:12px">⚠ {{ load_error }}</div>
        {% endif %}
      </div>
    </div>

    {% if all_operators_html %}
    <!-- ── 3 · All Operators Overview ── -->
    <div class="card">
      <div class="card-header">
        <span class="card-title">3 &middot; All Operators — Day Overview</span>
      </div>
      <div class="card-body">
        <div class="results-scroll" style="margin-bottom:12px;">
          <table>
            <tr><th>Operator</th><th>Episodes</th></tr>
            {% for name, cnt in all_operators_html.summary %}
            <tr><td>{{ name }}</td><td>{{ cnt }}</td></tr>
            {% endfor %}
          </table>
        </div>
        <div class="op-list-scroll">
          {% for name, cnt, table_html in all_operators_html.blocks %}
          <details class="op-details">
            <summary>{{ name }} — {{ cnt }} episode{{ 's' if cnt != 1 else '' }}</summary>
            <div class="op-details-body results-scroll">{{ table_html | safe }}</div>
          </details>
          {% endfor %}
        </div>
      </div>
    </div>

    <div class="generate-bar">
      <a class="btn btn-primary" href="{{ url_for('operator_page', month=month, day=day, year=year, csv_path=csv_path, csv_filename=csv_filename) }}">Continue to Operator &amp; Sampling →</a>
    </div>
    {% endif %}

  </form>

</div><!-- /container -->

<script>
""" + SHARED_JS + """
</script>
</body>
</html>
"""


# ────────────────────────────────────────────────────────────────────────
# PAGE 2 — Select Operator, Sample Episodes, Datasets, Episodes, Generate.
# ────────────────────────────────────────────────────────────────────────
PAGE2_HTML = HEAD + """
  <div class="page-nav">
    <a class="btn btn-outline" href="{{ url_for('index', month=month, day=day, year=year, csv_path=csv_path, csv_filename=csv_filename) }}">← Back to Load Data</a>
  </div>

  {% if not csv_path %}
  <div class="alert alert-error">⚠ {{ load_error or "No CSV loaded yet — go back and load the day's data first." }}</div>
  {% else %}

  <form method="POST" id="main-form" enctype="multipart/form-data" onsubmit="prepareSubmit()">
    <input type="hidden" name="month" value="{{ month }}" />
    <input type="hidden" name="day" value="{{ day }}" />
    <input type="hidden" name="year" value="{{ year }}" />
    <input type="hidden" name="csv_path" value="{{ csv_path }}" />
    <input type="hidden" name="csv_filename" value="{{ csv_filename }}" />

    {% if load_error %}
    <div class="alert alert-error">⚠ {{ load_error }}</div>
    {% endif %}

    {% if operators %}
    <!-- ── 4 · Select Operator ── -->
    <div class="card">
      <div class="card-header">
        <span class="card-title">4 &middot; Select Operator</span>
      </div>
      <div class="card-body">
        <div class="field" style="max-width:340px;">
          <label>Operator</label>
          <select name="operator_name" onchange="this.form.requestSubmit()">
            <option value="">— choose —</option>
            {% for op in operators %}
            <option value="{{ op }}" {{ 'selected' if op == operator_name else '' }}>{{ op }}</option>
            {% endfor %}
          </select>
        </div>
        <input type="hidden" name="operator" value="{{ operator_name }}" />

        {% if operator_ds_tabs %}
        <div class="divider"></div>
        <details class="op-details" open style="margin-bottom:16px;">
          <summary>{{ operator_name }} — all data for {{ month }}/{{ day }}/{{ year }} ({{ operator_total }} episodes)</summary>
          <div class="op-details-body">
            <div class="card-title" style="margin-bottom:10px;">Episode counts by dataset</div>
            <div class="results-scroll" style="margin-bottom:16px;">{{ operator_dataset_counts_html | safe }}</div>
            <div class="tab-bar">
              {% for t in operator_ds_tabs %}
              <button type="button" class="tab-btn {{ 'active' if loop.first else '' }}" onclick="switchDsTab('operator', '{{ t.key }}', this)">{{ t.label }} ({{ t.count }})</button>
              {% endfor %}
            </div>
            {% for t in operator_ds_tabs %}
            <div class="tab-panel dstab-operator {{ 'active' if loop.first else '' }}" id="dstab-operator-{{ t.key }}">
              <details class="op-details" open>
                <summary>{{ t.label }} — {{ t.count }} episode{{ 's' if t.count != 1 else '' }} (click to collapse)</summary>
                <div class="op-details-body results-scroll">{{ t.table_html | safe }}</div>
              </details>
            </div>
            {% endfor %}
          </div>
        </details>
        {% endif %}
      </div>
    </div>
    {% endif %}

    {% if operator_name and operator_ds_tabs %}
    <!-- ── 5 · Sample Episodes ── -->
    <div class="card">
      <div class="card-header">
        <span class="card-title">5 &middot; Sample Episodes</span>
      </div>
      <div class="card-body">
        <div class="field" style="margin-bottom:14px;">
          <label>Datasets to sample from</label>
          <div class="ds-checks">
            {% for t in operator_ds_tabs %}
            <label class="ds-check">
              <input type="checkbox" name="ds_selected" value="{{ t.key }}" {{ 'checked' if t.key in selected_ds_keys else '' }} />
              <span>{{ t.label }} ({{ t.count }})</span>
            </label>
            {% endfor %}
          </div>
        </div>
        <div class="field" style="max-width:200px;">
          <label>Sample size</label>
          <input type="number" name="sample_size" min="1" value="{{ sample_size }}" />
        </div>
        <div style="margin-top:12px;">
          <button type="submit" name="action" value="generate_sample" class="btn btn-primary">Generate Sample</button>
        </div>

        {% if sample_error %}
        <div class="alert alert-error" style="margin-top:12px">⚠ {{ sample_error }}</div>
        {% endif %}

        {% if sample_ds_tabs %}
        <div class="divider"></div>
        <div class="card-title" style="margin-bottom:10px;">{{ sample_summary }}</div>
        <div class="tab-bar">
          {% for t in sample_ds_tabs %}
          <button type="button" class="tab-btn {{ 'active' if loop.first else '' }}" onclick="switchDsTab('sample', '{{ t.key }}', this)">{{ t.label }} ({{ t.count }})</button>
          {% endfor %}
        </div>
        {% for t in sample_ds_tabs %}
        <div class="tab-panel dstab-sample {{ 'active' if loop.first else '' }}" id="dstab-sample-{{ t.key }}">
          <details class="op-details" open>
            <summary>{{ t.label }} — {{ t.count }} episode{{ 's' if t.count != 1 else '' }} (click to collapse)</summary>
            <div class="op-details-body results-scroll">{{ t.table_html | safe }}</div>
          </details>
        </div>
        {% endfor %}
        <div style="display:flex; gap:10px; align-items:center; flex-wrap:wrap; margin-top:12px;">
          <button type="button" class="btn btn-outline" onclick="openSampleLinks()">Open All Sample Links</button>
          <span class="small-note" style="margin-top:0">Sample IDs were sent to the Paste Links box below.</span>
        </div>
        {% endif %}
      </div>
    </div>
    {% endif %}

    <!-- ── 6 · Datasets ── -->
    <div class="card">
      <div class="card-header">
        <span class="card-title">6 &middot; Datasets</span>
        <button type="button" class="btn btn-ghost" onclick="addDatasetRow()">+ Add Dataset</button>
      </div>
      <div class="card-body">
        <input type="hidden" name="dataset_dsnum_0" value="{{ dataset_ds_numbers[0] if dataset_ds_numbers and dataset_ds_numbers[0] is not none else '' }}" />
        <div class="dataset-row">
          <div class="field" style="margin:0">
            <label>Default Dataset Name</label>
            <input name="dataset_name_0" value="{{ dataset_entries[0][0] if dataset_entries else '' }}" placeholder="e.g. robotics_batch_01" />
          </div>
          <div class="dataset-default-label" style="margin-top:17px">Starts at row 1 (default)</div>
          <span></span>
        </div>
        {% if dataset_row_errors.get(0) %}
        <div class="alert alert-warn" style="margin-top:-4px;">
          ⚠ {{ dataset_row_errors[0] }} Add the record in Airtable, then:
          <button type="submit" name="retry_row" value="0" class="btn btn-outline" style="margin-left:8px;">Retry</button>
        </div>
        {% endif %}
        <div id="dataset-rows">
          {% for i in range(1, dataset_entries|length) %}
          <input type="hidden" name="dataset_dsnum_{{ i }}" value="{{ dataset_ds_numbers[i] if i < dataset_ds_numbers|length and dataset_ds_numbers[i] is not none else '' }}" />
          <div class="dataset-row" id="drow-{{ i }}">
            <input name="dataset_name_{{ i }}" value="{{ dataset_entries[i][0] }}" placeholder="Dataset name" />
            <input name="dataset_start_{{ i }}" value="{{ dataset_entries[i][1] }}" placeholder="Start index or episode ID" />
            <button type="button" class="btn btn-remove" onclick="removeDatasetRow({{ i }})" title="Remove">✕</button>
          </div>
          {% if dataset_row_errors.get(i) %}
          <div class="alert alert-warn" style="margin-top:-4px;">
            ⚠ {{ dataset_row_errors[i] }} Add the record in Airtable, then:
            <button type="submit" name="retry_row" value="{{ i }}" class="btn btn-outline" style="margin-left:8px;">Retry</button>
          </div>
          {% endif %}
          {% endfor %}
        </div>
      </div>
    </div>

    <!-- ── 7 · Episodes ── -->
    <div class="card">
      <div class="card-header">
        <span class="card-title">7 &middot; Episodes</span>
      </div>
      <div class="card-body">

        <div class="tab-bar">
          <button type="button" class="tab-btn active" onclick="switchTab('paste', this)">Paste Links</button>
          <button type="button" class="tab-btn" onclick="switchTab('manual', this)">Manual Entry</button>
        </div>

        <!-- Paste Tab -->
        <div id="tab-paste" class="tab-panel active">
          <div class="hint-block">
            <strong>Format:</strong> &nbsp;Episode ID &nbsp;→ &nbsp;Issue Type (optional) &nbsp;→ &nbsp;Comment (optional), one per line block
          </div>
          <div class="paste-wrap">
            <div class="paste-gutter" id="raw-gutter" aria-hidden="true"></div>
            <textarea name="raw" id="raw-input" placeholder="55266322&#10;Issue Type&#10;Comment&#10;&#10;55266322">{{ raw or '' }}</textarea>
          </div>
          <div class="paste-legend" aria-hidden="true">
            <span><span class="wrap-mark">↳</span> wrapped (same line, just spilling over)</span>
            <span>blank gutter cell = an actual new line</span>
          </div>

          <span class="chips-label">Issue Types — click to copy into textarea</span>
          <div class="chips-row">
            {% for issue in issue_types %}
            <span class="chip" onclick="copyChip(this, '{{ issue }}')">{{ issue }}</span>
            {% endfor %}
          </div>
        </div>

        <!-- Manual Entry Tab -->
        <div id="tab-manual" class="tab-panel">
          <div class="ep-header">
            <span></span>
            <span class="col-label">Episode ID</span>
            <span class="col-label">Issue Type</span>
            <span class="col-label ep-notes">Notes</span>
            <span></span>
          </div>
          <div id="episode-rows"></div>
          <button type="button" class="btn btn-ghost" style="margin-top:4px" onclick="addEpisodeRow()">+ Add Episode</button>
          <p style="font-size:11px; color:var(--muted); margin-top:10px; font-family:'JetBrains Mono',monospace;">
            Rows convert to raw format on submit. Switch to Paste tab to review.
          </p>
        </div>

      </div>
    </div>

    <!-- ── 8 · Generate ── -->
    <div class="generate-bar">
      <button type="submit" name="action" value="generate_tsv" class="btn btn-primary">Generate TSV</button>
      <button type="button" class="btn btn-reset" onclick="resetAll()">Reset</button>
      {% if tsv %}
      <span class="ep-count">{{ count }} episode{{ 's' if count != 1 else '' }} generated</span>
      {% endif %}
    </div>
    {% if generate_error %}
    <div class="alert alert-error" style="margin-top:12px">⚠ {{ generate_error }}</div>
    {% endif %}

  </form>

  <!-- ── Output ── -->
  <div id="output-section">
  {% if unmatched_datasets %}
  <div class="alert alert-warn" style="margin-top:14px;">
    ⚠ Dataset boundary episode ID(s) not found — assignments skipped for: <strong>{{ unmatched_datasets | join(', ') }}</strong>. Check that the episode ID matches exactly what appears in your URLs.
  </div>
  {% endif %}

  {% if tsv %}
  <div class="divider"></div>

  <div class="card">
    <div class="card-header">
      <span class="card-title">Preview &mdash; {{ count }} episode{{ 's' if count != 1 else '' }}</span>
    </div>
    <div class="card-body">
      <details class="op-details" open>
        <summary>{{ count }} episode{{ 's' if count != 1 else '' }} (click to collapse)</summary>
        <div class="op-details-body results-scroll">
          {{ table | safe }}
        </div>
      </details>
    </div>
  </div>

  <div class="card">
    <div class="card-header">
      <span class="card-title">TSV Output</span>
      <div style="display:flex;gap:8px;align-items:center">
        <button type="button" class="btn btn-outline" onclick="copyPre('tsv-text', this)">Copy</button>
        <button type="button" class="btn btn-airtable" id="upload-btn" onclick="uploadToAirtable()">Upload to Airtable</button>
      </div>
    </div>
    <div class="card-body">
      <pre id="tsv-text" class="mono-pre">{{ tsv }}</pre>
      <div class="upload-status" id="upload-status"></div>
    </div>
  </div>
  {% endif %}
  </div>

  {% endif %}

</div><!-- /container -->

<script>
  const ISSUE_TYPES   = {{ issue_types | tojson }};
  const SAMPLE_LINKS  = {{ sample_links | tojson }};
  const SAMPLE_IDS    = {{ sample_ids | tojson }};
  let dsRowCount  = {{ dataset_entries|length if dataset_entries else 1 }};
  let epRowCount  = 0;
  let activeTab   = 'paste';

""" + SHARED_JS + """

  /* ── Paste/Manual tabs (Episodes card) ── */
  function switchTab(tab, btn) {
    activeTab = tab;
    document.querySelectorAll('#tab-paste, #tab-manual').forEach(p => p.classList.remove('active'));
    btn.closest('.tab-bar').querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById('tab-' + tab).classList.add('active');
  }

  /* ── Dataset Rows ── */
  function addDatasetRow() {
    dsRowCount++;
    const n   = dsRowCount;
    const wrap = document.getElementById('dataset-rows');
    const hidden = document.createElement('input');
    hidden.type = 'hidden';
    hidden.name = `dataset_dsnum_${n}`;
    hidden.value = '';  // manually-added rows have no known DS number to retry
    wrap.appendChild(hidden);
    const div  = document.createElement('div');
    div.className = 'dataset-row';
    div.id = 'drow-' + n;
    div.innerHTML = `
      <input name="dataset_name_${n}" placeholder="Dataset name" />
      <input name="dataset_start_${n}" placeholder="Start index or episode ID" />
      <button type="button" class="btn btn-remove" onclick="removeDatasetRow(${n})" title="Remove">✕</button>
    `;
    wrap.appendChild(div);
  }
  function removeDatasetRow(i) {
    const el = document.getElementById('drow-' + i);
    if (el) el.remove();
    const hidden = document.querySelector(`input[name="dataset_dsnum_${i}"]`);
    if (hidden) hidden.remove();
  }

  /* ── Episode Rows ── */
  function buildSelectOpts(selected) {
    return ISSUE_TYPES.map(t =>
      `<option value="${t}"${t === selected ? ' selected' : ''}>${t}</option>`
    ).join('');
  }
  function addEpisodeRow(epid = '', issue = 'No Issues', notes = '') {
    epRowCount++;
    const id  = 'erow-' + epRowCount;
    const div = document.createElement('div');
    div.className = 'ep-row';
    div.id = id;
    div.innerHTML = `
      <span class="row-num"></span>
      <input type="text" class="ep-epid"  placeholder="Episode ID" value="${epid}" />
      <select class="ep-issue">${buildSelectOpts(issue)}</select>
      <input type="text" class="ep-notes" placeholder="Notes (optional)" value="${notes}" />
      <button type="button" class="btn btn-remove" onclick="removeEpRow('${id}')" title="Remove">✕</button>
    `;
    document.getElementById('episode-rows').appendChild(div);
    renumberManualRows();
  }
  function removeEpRow(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
    renumberManualRows();
  }
  function renumberManualRows() {
    document.querySelectorAll('#episode-rows .ep-row').forEach((row, i) => {
      const badge = row.querySelector('.row-num');
      if (badge) badge.textContent = (i + 1) + '.';
    });
  }

  /* ── Convert manual rows → raw text before submit ── */
  function prepareSubmit() {
    if (activeTab !== 'manual') return;
    const rows  = document.querySelectorAll('#episode-rows .ep-row');
    const lines = [];
    rows.forEach(row => {
      const epid  = row.querySelector('.ep-epid').value.trim();
      const issue = row.querySelector('.ep-issue').value;
      const notes = row.querySelector('.ep-notes').value.trim();
      if (!epid) return;
      lines.push(epid);
      lines.push(issue);
      if (notes) lines.push(notes);
    });
    document.getElementById('raw-input').value = lines.join('\\n');
  }

  /* ── Read-only entry-number gutter for the paste textarea ── */
  function charsPerGutterRow(ta) {
    const cs = getComputedStyle(ta);
    const canvas = charsPerGutterRow._canvas || (charsPerGutterRow._canvas = document.createElement('canvas'));
    const ctx = canvas.getContext('2d');
    ctx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    const charWidth = ctx.measureText('M').width || 7;
    const contentWidth = ta.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    return Math.max(1, Math.floor(contentWidth / charWidth));
  }

  function updatePasteGutter() {
    const ta     = document.getElementById('raw-input');
    const gutter = document.getElementById('raw-gutter');
    ta.style.height = 'auto';
    ta.style.height = ta.scrollHeight + 'px';
    const perRow = charsPerGutterRow(ta);
    let n = 0;
    let atBlockStart = true;
    const gutterRows = [];
    ta.value.split('\\n').forEach(line => {
      const wraps = Math.max(1, Math.ceil(line.length / perRow));
      if (line.trim() === '') {
        atBlockStart = true;
        gutterRows.push('');
      } else if (atBlockStart) {
        n++;
        atBlockStart = false;
        gutterRows.push(n + '.');
      } else {
        gutterRows.push('');
      }
      for (let i = 1; i < wraps; i++) gutterRows.push('<span class="wrap-mark">↳</span>');
    });
    gutter.innerHTML = gutterRows.join('\\n');
    gutter.scrollTop = ta.scrollTop;
  }
  window.addEventListener('resize', updatePasteGutter);

  /* ── Copy chip text to clipboard ── */
  function copyChip(el, text) {
    navigator.clipboard.writeText(text).then(() => {
      el.classList.add('copied');
      const orig = el.textContent;
      el.textContent = '✓ ' + orig;
      setTimeout(() => { el.classList.remove('copied'); el.textContent = orig; }, 1400);
    });
  }

  /* ── Open every sample episode link ──
     Opens each link as a new tab in the current browser window — no
     intermediary popup window needed. */
  function openSampleLinks() {
    SAMPLE_LINKS.forEach(url => window.open(url, '_blank'));
  }

  /* ── Upload to Airtable ── */
  async function uploadToAirtable() {
    const btn    = document.getElementById('upload-btn');
    const status = document.getElementById('upload-status');
    btn.disabled    = true;
    btn.textContent = 'Uploading…';
    status.innerHTML = '';

    const formData = new FormData(document.getElementById('main-form'));

    try {
      const resp = await fetch('/upload', { method: 'POST', body: formData });
      const data = await resp.json();

      if (data.error) {
        status.innerHTML = `<span style="color:var(--red)">✕ ${data.error}</span>`;
      } else {
        const n = data.created;
        let msg = `<span style="color:var(--green)">✓ ${n} record${n !== 1 ? 's' : ''} uploaded to Airtable</span>`;
        if (data.warning) {
          msg += `<br><span style="color:var(--warn)">⚠ ${data.warning}</span>`;
        }
        status.innerHTML = msg;
      }
    } catch (e) {
      status.innerHTML = `<span style="color:var(--red)">✕ Request failed: ${e.message}</span>`;
    }

    btn.disabled    = false;
    btn.textContent = 'Upload to Airtable';
  }

  /* ── Reset all fields ──
     Only clears the manual TSV-editing fields (datasets, episodes).
     It intentionally leaves the loaded CSV, selected operator, and sample
     config alone — that represents progress that's expensive to redo. */
  function resetAll() {
    document.querySelector('[name=dataset_name_0]').value = '';
    document.getElementById('dataset-rows').innerHTML = '';
    dsRowCount = 1;

    document.getElementById('raw-input').value = '';

    document.getElementById('episode-rows').innerHTML = '';
    epRowCount = 0;
    addEpisodeRow();

    updatePasteGutter();

    document.getElementById('output-section').innerHTML = '';
  }

  /* ── Enter key adds a new row in manual entry mode ── */
  document.getElementById('main-form').addEventListener('keydown', function(e) {
    if (e.key !== 'Enter') return;
    if (activeTab !== 'manual') return;
    const tag = e.target.tagName.toLowerCase();
    if (tag === 'input' && e.target.closest('#episode-rows')) {
      e.preventDefault();
      addEpisodeRow();
      const rows = document.querySelectorAll('#episode-rows .ep-row');
      const lastRow = rows[rows.length - 1];
      if (lastRow) lastRow.querySelector('.ep-epid').focus();
    }
  });

  const rawInputEl = document.getElementById('raw-input');
  rawInputEl.addEventListener('input',  updatePasteGutter);
  rawInputEl.addEventListener('scroll', updatePasteGutter);

  /* Manual Entry starts pre-filled with the sample's IDs too (one row per
     ID, same as the Paste Links box) whenever a sample was just generated;
     otherwise it starts with a single blank row as before. */
  if (SAMPLE_IDS.length) {
    SAMPLE_IDS.forEach(id => addEpisodeRow(id));
  } else {
    addEpisodeRow();
  }
  updatePasteGutter();
</script>
</body>
</html>
"""

PRIMARY_SITE          = "Redwood City Office"
EPISODE_URL_TEMPLATE  = "https://data-manager.cloud.dynarobotics.ai/episodes/{}"
LIST_PREFIX_RE        = re.compile(r'^\d+\.\s*')   # e.g. "1. " — cosmetic list numbering, stripped before parsing
EPID_RE               = re.compile(r'^\d+$')
EP_URL_RE             = re.compile(r'/episodes/(\d+)')


def build_episode_url(episode_id):
    """Construct the full episode URL from a bare episode ID."""
    return EPISODE_URL_TEMPLATE.format(episode_id)


def resolve_episode_id(line):
    """Identify a 'header' line: a bare episode ID (the expected input),
    or — for backward compatibility — a pasted episode URL from which the
    ID can still be extracted. A leading UI list number (e.g. "1. ") is
    stripped first since it's purely cosmetic and never part of the ID.
    Returns None if the line is neither."""
    line = LIST_PREFIX_RE.sub('', line, count=1)
    if EPID_RE.match(line):
        return line
    m = EP_URL_RE.search(line)
    return m.group(1) if m else None


def parse(raw):
    lines = [l.strip() for l in raw.strip().splitlines() if l.strip()]
    groups = []
    for line in lines:
        epid = resolve_episode_id(line)
        if epid:
            groups.append((epid, []))
        else:
            if groups:
                groups[-1][1].append(line)

    rows = []
    for epid, extras in groups:
        issue = extras[0] if len(extras) > 0 else "No Issues"
        note  = extras[1] if len(extras) > 1 else ""
        rows.append({
            "episode_id": epid,
            "issue_type": issue,
            "notes":      note,
            "url":        build_episode_url(epid)   # ← URL constructed from episode ID
        })

    return rows


def assign_datasets(rows, dataset_entries):
    if not dataset_entries:
        for row in rows:
            row["dataset"] = ""
        return rows, []

    # Build sorted list of (start_index, dataset_name)
    assignments = [(0, dataset_entries[0][0])]  # default starts at row 0
    unmatched   = []

    for name, start in dataset_entries[1:]:
        if not name or not start:
            continue
        start   = start.strip()
        matched = False
        for i, row in enumerate(rows):
            if row["episode_id"] == start:
                assignments.append((i, name))
                matched = True
                break
        if not matched:
            unmatched.append(f"{name} (episode ID: {start})")

    # Sort by start index
    assignments.sort(key=lambda x: x[0])

    # Assign to each row by finding the last assignment <= row index
    for i, row in enumerate(rows):
        current = assignments[0][1]
        for start_idx, name in assignments:
            if i >= start_idx:
                current = name
            else:
                break
        row["dataset"] = current

    return rows, unmatched


def build_tsv(operator, rows, creator):
    lines = []
    for r in rows:
        lines.append("\t".join([
            r["episode_id"], r["issue_type"], r["notes"],
            creator, operator, r["dataset"], PRIMARY_SITE, r["url"]  # ← r["url"] constructed from episode ID
        ]))
    return "\n".join(lines)


def build_table(operator, rows, creator):
    headers = ["Episode ID","Issue Type","Notes","Creator","Operator","Dataset","Primary Site","Video Link"]
    th = "".join(f"<th>{h}</th>" for h in headers)
    trs = ""
    for r in rows:
        cols = [
            r["episode_id"],
            r["issue_type"],
            r["notes"],
            creator,
            operator,
            r["dataset"],
            PRIMARY_SITE,
            f'<a href="{r["url"]}" target="_blank">{r["url"]}</a>'  # ← URL constructed from episode ID, used for both href and display
        ]
        trs += "<tr>" + "".join(f"<td>{c}</td>" for c in cols) + "</tr>"
    return f"<table><tr>{th}</tr>{trs}</table>"


def parse_dataset_entries(form):
    """Collect all dataset_name_*/dataset_start_* pairs, preserving their
    index positions exactly as submitted (no filtering by content) — a
    row's index has to line up 1:1 with its dataset_dsnum_i hidden field
    (see parse_dataset_ds_numbers) so Section 6's per-row Retry button
    still points at the right DS number. A row that's blank in both
    fields just renders as an empty row; assign_datasets already skips
    any boundary entry missing a name or a start index."""
    entries = []
    keys = sorted([k for k in form.keys() if k.startswith("dataset_name_")],
                  key=lambda k: int(k.split("_")[-1]))
    for key in keys:
        i = key.split("_")[-1]
        name  = form.get(f"dataset_name_{i}", "").strip()
        start = form.get(f"dataset_start_{i}", "").strip()
        entries.append((name, start))
    return entries


def parse_dataset_ds_numbers(form):
    """Parallel array to parse_dataset_entries's output: each row's
    associated DS number (int), if known, else None. Carried across
    requests via hidden dataset_dsnum_i fields so a row can be Retried
    after its Airtable record gets added, without needing to regenerate
    the whole sample. Walks the exact same dataset_name_* keys, in the
    same order, as parse_dataset_entries — not a plain range(count) —
    so a removed middle row can't shift a later row's DS number out of
    alignment with its name/start pair."""
    result = []
    keys = sorted([k for k in form.keys() if k.startswith("dataset_name_")],
                  key=lambda k: int(k.split("_")[-1]))
    for key in keys:
        i = key.split("_")[-1]
        raw_val = form.get(f"dataset_dsnum_{i}", "").strip()
        try:
            result.append(int(raw_val))
        except ValueError:
            result.append(None)
    return result


# ────────────────────────────────────────────────────────────────────────
# Audit wizard — ported from audit_tool_notebook.py.
# users.yml / audit-priority roster is no longer used; sample size is a
# plain form input every time. Everything here is recomputed fresh from
# the on-disk CSV on every request (no server-side dataframe cache).
# ────────────────────────────────────────────────────────────────────────

def get_day_bounds(month, day, year):
    """
    Given a month, day, year, returns the UTC start/end boundary strings
    spanning the full local Pacific day: from 0:00 on the given date up to
    (but not including) 0:00 the following date. Automatically accounts for
    PST/PDT depending on the date.
    """
    start_local = datetime(year, month, day, 0, 0, tzinfo=PACIFIC)
    end_local = start_local + timedelta(days=1)  # 0:00 the following day

    start_dt_utc = start_local.astimezone(ZoneInfo("UTC"))
    end_dt_utc = end_local.astimezone(ZoneInfo("UTC"))

    start_utc = start_dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    end_utc = end_dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    return start_utc, end_utc


def build_day_query(start, end):
    grade_exclusions = [
        "episode_grade != ''",
        "episode_grade != 'Invalid'",
        "episode_grade != 'invalid'",
        "episode_grade != '0'",
        "episode_grade != 'test_episode_grade'",
    ]

    task_type_exclusions = [
        "task_type != 'replay'",
        "task_type != 'replay_control'",
    ]

    where_clauses = [
        f"start_time >= '{start}' AND start_time < '{end}'",
        "(" + " AND ".join(grade_exclusions) + ")",
        "CAST(episode_tags AS TEXT) NOT LIKE '%black_frames%'",
        "(" + " AND ".join(task_type_exclusions) + ")",
    ]

    where_sql = "\nAND ".join(where_clauses)

    return f"SELECT id FROM episodes\nWHERE {where_sql};"


def extract_ds_number(dataset_name):
    """Returns the leading DS number as an int, 'nan' if dataset_name is NaN, else None."""
    if pd.isna(dataset_name):
        return 'nan'  # sentinel value instead of None
    match = re.match(r"DS(\d+)", str(dataset_name))
    return int(match.group(1)) if match else None


def _ds_sort_key(v):
    """Sort order for DS tabs: numeric DS numbers ascending, then unrecognized
    dataset-name formats, then rows with no dataset name at all ('nan') last."""
    if v == 'nan':
        return (2, 0)
    if v is None:
        return (1, 0)
    return (0, v)


def _ds_label(v):
    if v == 'nan':
        return 'No Dataset (NaN)'
    if v is None:
        return 'Other / Unrecognized'
    return f'DS{v}'


NAN_DATASET_AIRTABLE_ID = 2  # Airtable's fixed placeholder record for episodes with no dataset_name at all


def _ds_number_for_airtable_lookup(dsnum):
    """Which Airtable Record ID to query for a given ds_number group: the
    DS number itself for a normal numeric DS, NAN_DATASET_AIRTABLE_ID for
    the NaN bucket (episodes with no dataset_name), or None for an
    unrecognized dataset_name format, which has nothing sensible to look
    up."""
    if isinstance(dsnum, int):
        return dsnum
    if dsnum == 'nan':
        return NAN_DATASET_AIRTABLE_ID
    return None


def _ds_key_to_value(key):
    """Inverse of the key building in build_ds_tabs — turns a submitted
    checkbox value ('9870', 'nan', 'other') back into the ds_number value
    used to filter the dataframe (int, 'nan', or None)."""
    if key == 'nan':
        return 'nan'
    if key == 'other':
        return None
    try:
        return int(key)
    except (TypeError, ValueError):
        return None


def build_ds_tabs(df, drop_cols=('user_name',)):
    """Group an operator- or sample-scoped dataframe into one tab per DS
    number, so the auditor can switch between DS9870 / DS9929 / etc. instead
    of scrolling one giant combined table. Computes 'ds_number' via
    extract_ds_number if the caller hasn't already added it."""
    d = df.copy()
    if 'ds_number' not in d.columns:
        d['ds_number'] = d['dataset_name'].apply(extract_ds_number)

    tabs = []
    for ds_num in sorted(d['ds_number'].unique(), key=_ds_sort_key):
        group = d[d['ds_number'] == ds_num]
        cols_to_drop = [c for c in list(drop_cols) + ['ds_number'] if c in group.columns]
        display_cols = group.drop(columns=cols_to_drop).reset_index(drop=True)
        key = 'nan' if ds_num == 'nan' else ('other' if ds_num is None else str(ds_num))
        tabs.append({
            'key': key,
            'label': _ds_label(ds_num),
            'count': len(group),
            'table_html': df_to_html_table(display_cols),
        })
    return tabs


def load_all_results(csv_path):
    """Load + lightly filter the day's CSV (mirrors notebook step 5, minus
    the users.yml roster join, which is no longer used). Returns
    (dataframe, error_message)."""
    if not csv_path or not os.path.exists(csv_path):
        return None, "No CSV loaded yet for this day."
    try:
        day_df = pd.read_csv(csv_path)
    except Exception as e:
        return None, f"Failed to load day file: {e}"

    missing = [c for c in AUDIT_COLS if c not in day_df.columns]
    if missing:
        return None, f"CSV is missing expected column(s): {', '.join(missing)}"

    day_df = day_df.copy()
    if 'start_time' in day_df.columns:
        try:
            day_df['start_time'] = pd.to_datetime(day_df['start_time'], utc=True)
        except Exception:
            pass  # not required downstream — just best-effort, as in the notebook

    all_results = day_df[AUDIT_COLS]
    all_results = all_results[all_results['user_name'].notna()]
    return all_results, None


def df_to_html_table(df, columns=None):
    cols = columns or list(df.columns)
    th = "".join(f"<th>{c}</th>" for c in cols)
    trs = ""
    for _, row in df.iterrows():
        cells = []
        for c in cols:
            val = row[c]
            val = "" if pd.isna(val) else val
            cells.append(f"<td>{val}</td>")
        trs += "<tr>" + "".join(cells) + "</tr>"
    return f"<table><tr>{th}</tr>{trs}</table>"


def _current_date_params():
    """Default month/day/year (today, Pacific) — shared by both pages."""
    now_pacific = datetime.now(PACIFIC)
    return str(now_pacific.month), str(now_pacific.day), str(now_pacific.year)


def _param(name, default=""):
    """Read a field from POST form data, or GET query args, matching
    whichever the current request actually used."""
    if request.method == "POST":
        return request.form.get(name, default)
    return request.args.get(name, default)


def fetch_dataset_names_by_ds_number(ds_numbers):
    """Look up each DS number's proper dataset name from Airtable, to
    auto-fill Section 6's dataset name fields after sampling.

    Airtable's REST API can only fetch a single record directly by its own
    opaque record ID (the recXXXXXXXXXXXXXXX string) — it has no endpoint
    for fetching-by-arbitrary-field. The comma-formatted number seen in the
    Airtable UI ("9,906") is that field's display formatting, not the real
    record ID, so instead this queries the datasets table's list endpoint
    with a filterByFormula matching the "Record ID" field (configurable)
    against each DS number, and reads the "Dataset ID" field (configurable)
    off whatever record matches.

    Returns (result, error): result is {ds_number: dataset_name} for
    whichever DS numbers matched a record; error is None on a clean
    request (even if some/all DS numbers simply had no matching record —
    that's reported separately, per-DS, by the caller) or a diagnostic
    string if the request itself failed (bad token, wrong field name,
    table not found, etc.), so a genuine misconfiguration doesn't look
    identical to "these DS numbers just aren't in Airtable yet." """
    token   = os.environ.get("AIRTABLE_TOKEN", "")
    base_id = os.environ.get("AIRTABLE_BASE_ID", "")
    table   = os.environ.get("AIRTABLE_DATASETS_TABLE", "")
    recordid_field  = os.environ.get("AIRTABLE_DATASETS_RECORDID_FIELD", "Record ID")
    datasetid_field = os.environ.get("AIRTABLE_DATASETS_DATASETID_FIELD", "Dataset ID")

    if not ds_numbers:
        return {}, None

    missing_config = [name for name, val in [
        ("AIRTABLE_TOKEN", token), ("AIRTABLE_BASE_ID", base_id), ("AIRTABLE_DATASETS_TABLE", table),
    ] if not val]
    if missing_config:
        return {}, f"Airtable dataset lookup isn't configured — missing {', '.join(missing_config)} in .env."

    headers = {"Authorization": f"Bearer {token}"}
    url = f"https://api.airtable.com/v0/{base_id}/{urllib.parse.quote(table, safe='')}"
    clauses = [f"{{{recordid_field}}}={n}" for n in ds_numbers]
    formula = "OR(" + ", ".join(clauses) + ")" if len(clauses) > 1 else clauses[0]

    result = {}
    offset = None
    try:
        while True:
            params = {"filterByFormula": formula}
            if offset:
                params["offset"] = offset
            resp = http.get(url, headers=headers, params=params, timeout=10)
            if not resp.ok:
                try:
                    err_body = resp.json().get("error", {})
                    detail = err_body.get("message") or err_body.get("type") or resp.text
                except Exception:
                    detail = resp.text
                return result, f"Airtable request failed ({resp.status_code}): {detail}"
            data = resp.json()
            for rec in data.get("records", []):
                fields = rec.get("fields", {})
                rec_id_val = fields.get(recordid_field)
                name = fields.get(datasetid_field)
                if rec_id_val is not None and name:
                    try:
                        result[int(rec_id_val)] = str(name)
                    except (TypeError, ValueError):
                        pass
            offset = data.get("offset")
            if not offset:
                break
    except Exception as e:
        return result, f"Airtable dataset lookup failed: {e}"
    return result, None


# ────────────────────────────────────────────────────────────────────────
# Page 1 — Date & SQL Query / Load Day's Data / All Operators Overview.
# ────────────────────────────────────────────────────────────────────────
@app.route("/", methods=["GET", "POST"])
def index():
    action = request.form.get("action", "")

    default_month, default_day, default_year = _current_date_params()
    month = _param("month") or default_month
    day   = _param("day")   or default_day
    year  = _param("year")  or default_year

    query_text  = None
    query_error = None
    try:
        m, d, y = int(month), int(day), int(year)
        start, end = get_day_bounds(m, d, y)
        query_text = build_day_query(start, end)
    except Exception as e:
        query_error = f"Enter a valid month/day/year to generate the query ({e})"

    csv_path     = _param("csv_path", "")
    csv_filename = _param("csv_filename", "")
    csv_error      = None
    upload_message = None

    if action == "upload_csv":
        f = request.files.get("csv_file")
        if f and f.filename:
            try:
                m, d, y = int(month), int(day), int(year)
                safe_name = f"{y:04d}-{m:02d}-{d:02d}.csv"
                dest = os.path.join(UPLOAD_DIR, safe_name)
                f.save(dest)
                csv_path     = dest
                csv_filename = f.filename
                upload_message = f"Loaded {f.filename} for {m:02d}/{d:02d}/{y:04d}."
            except Exception as e:
                csv_error = f"Upload failed: {e}"
        else:
            csv_error = "Choose a CSV file first."

    all_results, load_error = (None, None)
    if csv_path:
        all_results, load_error = load_all_results(csv_path)

    all_operators_html = None
    if all_results is not None and len(all_results):
        operators = sorted(all_results['user_name'].unique(), key=lambda n: n.split()[0])
        summary_rows = []
        operator_blocks = []
        for op in operators:
            group = all_results[all_results['user_name'] == op].sort_values(['dataset_name', 'id'])
            summary_rows.append((op, len(group)))
            display_cols = group.drop(columns='user_name').reset_index(drop=True)
            operator_blocks.append((op, len(group), df_to_html_table(display_cols)))
        all_operators_html = {"summary": summary_rows, "blocks": operator_blocks}

    return render_template_string(
        PAGE1_HTML,
        month=month, day=day, year=year,
        query_text=query_text, query_error=query_error,
        csv_path=csv_path, csv_filename=csv_filename,
        csv_error=csv_error, upload_message=upload_message, load_error=load_error,
        all_operators_html=all_operators_html,
    )


# ────────────────────────────────────────────────────────────────────────
# Page 2 — Select Operator / Sample Episodes / Datasets / Episodes / Generate.
# ────────────────────────────────────────────────────────────────────────
@app.route("/operator", methods=["GET", "POST"])
def operator_page():
    action = request.form.get("action", "")

    default_month, default_day, default_year = _current_date_params()
    month = _param("month") or default_month
    day   = _param("day")   or default_day
    year  = _param("year")  or default_year
    csv_path     = _param("csv_path", "")
    csv_filename = _param("csv_filename", "")

    all_results, load_error = (None, None)
    if csv_path:
        all_results, load_error = load_all_results(csv_path)
    elif request.method == "GET":
        load_error = "No CSV loaded yet — go back and load the day's data first."

    operators = []
    if all_results is not None and len(all_results):
        operators = sorted(all_results['user_name'].unique(), key=lambda n: n.split()[0])

    # ── 4 · Selected operator's full data, as per-DS tabs ──
    operator_name = _param("operator_name", "")
    operator_ds_tabs = None
    operator_dataset_counts_html = None
    operator_total = 0

    if all_results is not None and operator_name:
        if operator_name in operators:
            op_df = all_results[all_results['user_name'] == operator_name].sort_values(['dataset_name', 'id'])
            operator_total = len(op_df)
            operator_ds_tabs = build_ds_tabs(op_df)

            counts = op_df['dataset_name'].fillna('(NaN)').value_counts().reset_index()
            counts.columns = ['dataset_name', 'episode_count']
            total_row = pd.DataFrame([{'dataset_name': 'TOTAL', 'episode_count': operator_total}])
            counts = pd.concat([counts, total_row], ignore_index=True)
            operator_dataset_counts_html = df_to_html_table(counts)
        else:
            load_error = load_error or f"'{operator_name}' has no episodes in this day's data."

    # ── 5 · Sample episodes, as per-DS tabs ──
    # DS selection is a set of checkboxes drawn from the operator's own
    # DS tabs (step 4) rather than free-typed numbers — each checkbox's
    # value is that tab's key ('9870', '9929', 'nan', or 'other').
    selected_ds_keys = request.form.getlist("ds_selected") if request.method == "POST" else []
    sample_size    = _param("sample_size", "25")
    sample_ds_tabs = None
    sample_summary = None
    sample_error   = None
    sample_ids   = []
    sample_links = []
    sample_ds_groups = []  # [(ds_number, first_episode_id), ...] in sample order — used to auto-fill Section 6's dataset name + start index fields

    if action == "generate_sample":
        if all_results is None or operator_name not in operators:
            sample_error = "Load the day's CSV and select an operator first."
        elif not selected_ds_keys:
            sample_error = "Check at least one dataset above to sample from."
        else:
            key_to_tab = {t['key']: t for t in (operator_ds_tabs or [])}
            ds_list = [_ds_key_to_value(k) for k in selected_ds_keys]
            ds_labels = [key_to_tab[k]['label'] if k in key_to_tab else k for k in selected_ds_keys]

            sample_size_warning = None
            if not sample_error:
                try:
                    sample_n_requested = int(sample_size)
                    if sample_n_requested < 1:
                        raise ValueError
                except ValueError:
                    sample_n_requested = 25
                    sample_size_warning = "Sample size must be a positive number — defaulted to 25."

            if not sample_error:
                operator_data = all_results[all_results['user_name'] == operator_name].copy()
                operator_data['ds_number'] = operator_data['dataset_name'].apply(extract_ds_number)
                filtered = operator_data[operator_data['ds_number'].isin(ds_list)]

                total_rows = len(filtered)
                sample_n = min(sample_n_requested, total_rows)
                sample_df = filtered.sample(n=sample_n, random_state=42) if total_rows > sample_n_requested else filtered
                sample_df = sample_df.copy()
                sample_df['episode_link'] = sample_df['id'].apply(build_episode_url)
                # Sort by the same DS order the tabs use (numeric ascending,
                # then unrecognized formats, then NaN last) rather than by
                # dataset_name text — this keeps the raw/manual episode
                # list grouped in exactly the order the DS tabs are shown,
                # so "the second sampled DS table" below means the same
                # thing as "the second group in the pasted list."
                sample_df['_ds_sort'] = sample_df['ds_number'].apply(_ds_sort_key)
                sample_df = sample_df.sort_values(['_ds_sort', 'id']).drop(columns='_ds_sort')

                sample_ds_tabs = build_ds_tabs(sample_df, drop_cols=('user_name',))
                sample_ids   = sample_df['id'].astype(str).tolist()
                sample_links = sample_df['episode_link'].tolist()
                sample_summary = f"{operator_name} [{sample_n}/{total_rows} episodes] — {', '.join(ds_labels)}"
                sample_error = sample_size_warning  # non-fatal, shown as the same inline note

                seen_ds = set()
                for _, srow in sample_df.iterrows():
                    dsnum = srow['ds_number']
                    if dsnum not in seen_ds:
                        seen_ds.add(dsnum)
                        sample_ds_groups.append((dsnum, str(srow['id'])))

    # ── Episodes textarea — auto-filled with the sample's IDs (blank line
    #    between each, matching the notebook's "\n\n".join(...)) whenever a
    #    sample was just generated; otherwise carries forward whatever the
    #    auditor already had in the box. ──
    raw = request.form.get("raw", "")
    if action == "generate_sample" and sample_ids:
        raw = "\n\n".join(sample_ids)

    # ── 6/7/8 · Datasets, Episodes, Generate (existing TSV/Airtable flow) ──
    creator = "Auditor"  # fixed — no longer a user-editable field
    dataset_entries    = parse_dataset_entries(request.form)
    dataset_ds_numbers = parse_dataset_ds_numbers(request.form)
    if not dataset_entries:
        dataset_entries    = [("", "")]
        dataset_ds_numbers = [None]
    dataset_row_errors = {}  # row index -> message, shown inline in Section 6 with a Retry button
    recordid_field_name = os.environ.get('AIRTABLE_DATASETS_RECORDID_FIELD', 'Record ID')

    # A fresh sample auto-fills Section 6's dataset rows: the first DS is
    # the default (starts at row 1, no boundary needed) and every
    # additional DS gets a row with its Start Index pre-filled to its
    # first sampled episode ID. Each row's Name is looked up from Airtable
    # by DS number where possible; where it isn't (Airtable not configured,
    # the record wasn't found, or the group has no real DS number — an
    # unrecognized dataset_name format, or no dataset at all), the row is
    # left for the auditor to name manually, with an inline error and a
    # Retry button (below) so they can add the missing record in Airtable
    # and re-fetch it without regenerating the whole sample. The NaN
    # bucket (episodes with no dataset_name) looks up Airtable's fixed
    # placeholder record (ID 2) instead of being skipped.
    if action == "generate_sample" and sample_ds_groups:
        lookup_ids_per_row = [_ds_number_for_airtable_lookup(dsnum) for dsnum, _ in sample_ds_groups]
        numeric_ds_numbers = sorted({n for n in lookup_ids_per_row if n is not None})
        ds_name_lookup, lookup_error = fetch_dataset_names_by_ds_number(numeric_ds_numbers)

        new_entries = []
        new_ds_numbers = []
        for i, (dsnum, first_id) in enumerate(sample_ds_groups):
            lookup_id = lookup_ids_per_row[i]
            looked_up_name = ds_name_lookup.get(lookup_id, "") if lookup_id is not None else ""
            new_ds_numbers.append(lookup_id)
            if i == 0:
                # Row 0 (default): prefer a freshly-looked-up name; fall
                # back to whatever the auditor had already typed there.
                prior_default = dataset_entries[0][0] if dataset_entries else ""
                new_entries.append((looked_up_name or prior_default, ""))
            else:
                new_entries.append((looked_up_name, first_id))
        dataset_entries    = new_entries
        dataset_ds_numbers = new_ds_numbers

        for i, dsnum in enumerate(dataset_ds_numbers):
            if dsnum is None or dataset_entries[i][0]:
                continue  # no DS number to look up, or already got a name
            if lookup_error:
                dataset_row_errors[i] = lookup_error
            else:
                dataset_row_errors[i] = f"No Airtable record found with {recordid_field_name} = {dsnum}."

    # Retry: re-fetch Airtable for just the one row's DS number — lets the
    # auditor add the missing record in Airtable and pull it in without
    # touching anything else on the page.
    retry_row_raw = request.form.get("retry_row", "")
    if retry_row_raw:
        try:
            retry_i = int(retry_row_raw)
        except ValueError:
            retry_i = -1
        dsnum = dataset_ds_numbers[retry_i] if 0 <= retry_i < len(dataset_ds_numbers) else None
        if dsnum is None:
            if 0 <= retry_i < len(dataset_entries):
                dataset_row_errors[retry_i] = "This row has no known DS number to look up."
        else:
            result, lookup_error = fetch_dataset_names_by_ds_number([dsnum])
            if lookup_error:
                dataset_row_errors[retry_i] = lookup_error
            elif dsnum in result:
                name, start = dataset_entries[retry_i]
                dataset_entries[retry_i] = (result[dsnum], start)
            else:
                dataset_row_errors[retry_i] = f"No Airtable record found with {recordid_field_name} = {dsnum}."

    # Whether or not anything was just attempted this request, keep the
    # Retry affordance visible on any row that still has a known DS number
    # but no name yet — not just the row(s) touched by this particular
    # submit — so it doesn't disappear the moment the auditor does
    # anything else on the page (like editing a different field).
    for i, (name, start) in enumerate(dataset_entries):
        dsnum = dataset_ds_numbers[i] if i < len(dataset_ds_numbers) else None
        if dsnum is not None and not name and i not in dataset_row_errors:
            dataset_row_errors[i] = f"No Airtable record found with {recordid_field_name} = {dsnum} yet."

    tsv = table = count = None
    unmatched_datasets = []
    generate_error = None

    if action == "generate_tsv":
        if not operator_name:
            generate_error = "Select an operator above before generating a TSV."
        else:
            rows = parse(raw)
            rows, unmatched_datasets = assign_datasets(rows, dataset_entries)
            tsv   = build_tsv(operator_name, rows, creator)
            table = build_table(operator_name, rows, creator)
            count = len(rows)

    return render_template_string(
        PAGE2_HTML,
        month=month, day=day, year=year,
        csv_path=csv_path, csv_filename=csv_filename, load_error=load_error,
        operators=operators, operator_name=operator_name,
        operator_ds_tabs=operator_ds_tabs,
        operator_dataset_counts_html=operator_dataset_counts_html,
        operator_total=operator_total,
        selected_ds_keys=selected_ds_keys, sample_size=sample_size,
        sample_ds_tabs=sample_ds_tabs, sample_summary=sample_summary,
        sample_error=sample_error, sample_links=sample_links, sample_ids=sample_ids,
        tsv=tsv, table=table, raw=raw, count=count,
        creator=creator, dataset_entries=dataset_entries,
        dataset_ds_numbers=dataset_ds_numbers, dataset_row_errors=dataset_row_errors,
        issue_types=ISSUE_TYPES, unmatched_datasets=unmatched_datasets,
        generate_error=generate_error,
    )


@app.route("/upload", methods=["POST"])
def upload():
    token    = os.environ.get("AIRTABLE_TOKEN", "")
    base_id  = os.environ.get("AIRTABLE_BASE_ID", "")
    table    = os.environ.get("AIRTABLE_TABLE_NAME", "")
    ds_table = os.environ.get("AIRTABLE_DATASETS_TABLE", "")
    ds_field = os.environ.get("AIRTABLE_DATASETS_NAME_FIELD", "Name")

    if not all([token, base_id, table]):
        return jsonify({"error": "Airtable credentials missing — check your .env file."}), 400

    raw             = request.form.get("raw", "")
    operator        = request.form.get("operator", "")
    dataset_entries = parse_dataset_entries(request.form)

    rows = parse(raw)
    rows, unmatched_datasets = assign_datasets(rows, dataset_entries)

    if unmatched_datasets:
        return jsonify({"error": f"Dataset boundary episode ID(s) not found in your links — check these: {', '.join(unmatched_datasets)}"}), 400

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    # ── Resolve dataset names → Airtable record IDs (handles pagination) ──
    dataset_id_map = {}
    if ds_table:
        url    = f"https://api.airtable.com/v0/{base_id}/{urllib.parse.quote(ds_table, safe='')}"
        offset = None
        while True:
            params = {"offset": offset} if offset else {}
            resp   = http.get(url, headers=headers, params=params)
            if not resp.ok:
                return jsonify({"error": f"Could not fetch datasets table: {resp.text}"}), 400
            data = resp.json()
            for rec in data.get("records", []):
                name = rec.get("fields", {}).get(ds_field, "")
                if name:
                    dataset_id_map[name] = rec["id"]
            offset = data.get("offset")
            if not offset:
                break

    # ── Resolve operator names → Airtable record IDs ──
    users_id_map = {}
    users_table  = os.environ.get("AIRTABLE_USERS_TABLE", "")
    users_field  = os.environ.get("AIRTABLE_USERS_NAME_FIELD", "Name")
    if users_table:
        url    = f"https://api.airtable.com/v0/{base_id}/{urllib.parse.quote(users_table, safe='')}"
        offset = None
        while True:
            params = {"offset": offset} if offset else {}
            resp   = http.get(url, headers=headers, params=params)
            if not resp.ok:
                return jsonify({"error": f"Could not fetch users table: {resp.text}"}), 400
            data = resp.json()
            for rec in data.get("records", []):
                name = rec.get("fields", {}).get(users_field, "")
                if name:
                    users_id_map[name] = rec["id"]
            offset = data.get("offset")
            if not offset:
                break

    # ── Build Airtable record payloads ──
    # Skip auto-filled fields: Primary Site, User Token, Creator
    unmapped = set()
    records  = []
    for r in rows:
        ep_id = r["episode_id"]
        try:
            ep_id = int(ep_id)
        except (ValueError, TypeError):
            pass
        fields = {
            "Episode ID": ep_id,
            "Issue Type": [r["issue_type"]],
            "Operator":   [users_id_map[operator]] if operator in users_id_map else operator,
        }
        if r["notes"]:
            fields["Additional Notes"] = r["notes"]

        ds_name = r.get("dataset", "")
        if ds_name:
            if ds_name in dataset_id_map:
                fields["Dataset"] = [dataset_id_map[ds_name]]
            else:
                unmapped.add(ds_name)

        records.append({"fields": fields})

    # ── Batch create — Airtable limit is 10 records per request ──
    table_url = f"https://api.airtable.com/v0/{base_id}/{urllib.parse.quote(table, safe='')}"
    created   = 0
    errors    = []

    for i in range(0, len(records), 10):
        batch = records[i:i + 10]
        resp  = http.post(table_url, headers=headers, json={"records": batch})
        if resp.ok:
            created += len(resp.json().get("records", []))
        else:
            errors.append(resp.json().get("error", {}).get("message", resp.text))
        if i + 10 < len(records):
            time.sleep(0.25)  # stay under Airtable's 5 req/s rate limit

    result = {"created": created, "total": len(records)}
    if unmapped:
        result["warning"] = f"Dataset name(s) not found in Airtable — skipped: {', '.join(sorted(unmapped))}"
    if errors:
        result["error"] = errors[0]
    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True)
