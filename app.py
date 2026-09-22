from flask import Flask, request, render_template_string, jsonify
import re, os, time, urllib.parse
import requests as http
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

ISSUE_TYPES = [
    "No Issues",
    "Grading",
    "SOP Compliance",
    "Method Feedback",
    "Episode Metadata",
    "Training Feedback",
    "Unusable Data",
]

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Episode TSV Generator</title>
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;600;700&family=DM+Sans:wght@300;400;500;600&display=swap" rel="stylesheet">
  <style>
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
    input[type=text], input:not([type]), select, textarea {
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
    input[type=text]:focus, input:not([type]):focus, select:focus, textarea:focus {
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
    /* Marks a visual row that's a soft-wrap continuation (long line spilling
       over), NOT a real newline — kept visually distinct from the blank
       gutter cells used for actual newlines (2nd/3rd line of an entry, or
       the blank separator between entries). */
    .paste-gutter .wrap-mark {
      color: var(--accent);
      opacity: 0.5;
    }
    .paste-wrap textarea {
      flex: 1;
      min-width: 0;
      border: none;
      border-radius: 0;
      white-space: pre-wrap;   /* soft-wrap like VS Code: stays one logical line, wraps visually */
      word-break: break-all;   /* long unbroken URLs wrap instead of forcing horizontal scroll */
      overflow-wrap: anywhere;
      overflow-x: hidden;
      overflow-y: hidden;      /* height auto-grows to content, so no internal scrollbar needed */
      resize: none;            /* auto-grow replaces the manual drag-handle */
    }
    .paste-wrap textarea:focus {
      box-shadow: none; /* the wrapper shows the focus ring instead */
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

    /* ── Tabs ── */
    .tab-bar {
      display: flex; gap: 2px;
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

    .results-scroll { overflow-x: auto; }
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
    pre#tsv-text {      background: var(--bg);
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

    /* ── Responsive ── */
    @media (max-width: 700px) {
      .fields-grid { grid-template-columns: 1fr; }
      .ep-header, .ep-row { grid-template-columns: 22px 1fr 1fr auto; }
      .ep-header .col-label:nth-child(3), .ep-row .ep-notes { display: none; }
    }
  </style>
</head>
<body>
<div class="container">

  <header>
    <div class="logo">T</div>
    <h1>TSV Generator</h1>
    <span class="badge">Episode Data</span>
  </header>

  <form method="POST" id="main-form" onsubmit="prepareSubmit()">

    <!-- ── Metadata ── -->
    <div class="card">
      <div class="card-header">
        <span class="card-title">Metadata</span>
      </div>
      <div class="card-body">
        <div class="fields-grid">
          <div class="field">
            <label>Operator</label>
            <input name="operator" value="{{ operator or '' }}" placeholder="Operator name" />
          </div>
          <div class="field">
            <label>Creator</label>
            <input name="creator" value="{{ creator or 'Auditor' }}" placeholder="Creator name" />
          </div>
          <div class="field">
            <label>Date</label>
            <input name="created" value="{{ created or '' }}" placeholder="e.g. 4/17/2026" />
          </div>
        </div>
      </div>
    </div>

    <!-- ── Datasets ── -->
    <div class="card">
      <div class="card-header">
        <span class="card-title">Datasets</span>
        <button type="button" class="btn btn-ghost" onclick="addDatasetRow()">+ Add Dataset</button>
      </div>
      <div class="card-body">
        <div class="dataset-row">
          <div class="field" style="margin:0">
            <label>Default Dataset Name</label>
            <input name="dataset_name_0" value="{{ dataset_entries[0][0] if dataset_entries else '' }}" placeholder="e.g. robotics_batch_01" />
          </div>
          <div class="dataset-default-label" style="margin-top:17px">Starts at row 1 (default)</div>
          <span></span>
        </div>
        <div id="dataset-rows">
          {% for i in range(1, dataset_entries|length) %}
          <div class="dataset-row" id="drow-{{ i }}">
            <input name="dataset_name_{{ i }}" value="{{ dataset_entries[i][0] }}" placeholder="Dataset name" />
            <input name="dataset_start_{{ i }}" value="{{ dataset_entries[i][1] }}" placeholder="Start index or episode ID" />
            <button type="button" class="btn btn-remove" onclick="removeDatasetRow({{ i }})" title="Remove">✕</button>
          </div>
          {% endfor %}
        </div>
      </div>
    </div>

    <!-- ── Episodes ── -->
    <div class="card">
      <div class="card-header">
        <span class="card-title">Episodes</span>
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

    <!-- ── Generate ── -->
    <div class="generate-bar">
      <button type="submit" class="btn btn-primary">Generate TSV</button>
      <button type="button" class="btn btn-reset" onclick="resetAll()">Reset</button>
      {% if tsv %}
      <span class="ep-count">{{ count }} episode{{ 's' if count != 1 else '' }} generated</span>
      {% endif %}
    </div>

  </form>

  <!-- ── Output ── -->
  <div id="output-section">
  {% if unmatched_datasets %}
  <div style="background:rgba(210,153,34,0.1);border:1px solid rgba(210,153,34,0.4);border-radius:8px;padding:12px 16px;margin-top:14px;font-family:'JetBrains Mono',monospace;font-size:12px;color:#d29922;">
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
      <div class="results-scroll">
        {{ table | safe }}
      </div>
    </div>
  </div>

  <div class="card">
    <div class="card-header">
      <span class="card-title">TSV Output</span>
      <div style="display:flex;gap:8px;align-items:center">
        <button type="button" class="btn btn-outline" onclick="copyTSV(this)">Copy</button>
        <button type="button" class="btn btn-airtable" id="upload-btn" onclick="uploadToAirtable()">Upload to Airtable</button>
      </div>
    </div>
    <div class="card-body">
      <pre id="tsv-text">{{ tsv }}</pre>
      <div class="upload-status" id="upload-status"></div>
    </div>
  </div>
  {% endif %}
  </div>

</div><!-- /container -->

<script>
  const ISSUE_TYPES = {{ issue_types | tojson }};
  let dsRowCount  = {{ dataset_entries|length if dataset_entries else 1 }};
  let epRowCount  = 0;
  let activeTab   = 'paste';

  /* ── Tabs ── */
  function switchTab(tab, btn) {
    activeTab = tab;
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById('tab-' + tab).classList.add('active');
  }

  /* ── Dataset Rows ── */
  function addDatasetRow() {
    dsRowCount++;
    const n   = dsRowCount;
    const wrap = document.getElementById('dataset-rows');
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
  /* Sequentially number manual-entry rows in the UI only — purely for
     auditors to see progress; never sent in the raw text or to Airtable
     as anything other than plain episode IDs. */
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

  /* ── Read-only entry-number gutter for the paste textarea ──
     Purely visual: never touches the textarea's actual value. Entries
     are separated by a blank line, so a new block starts either at the
     very first line or right after a blank line. Each line in the
     textarea gets a matching gutter row (blank if it isn't a block's
     first line) so the two stay pixel-aligned.

     The textarea now soft-wraps (like VS Code): a long logical line can
     span several visual rows. So a single line-number label needs to be
     followed by blank filler rows for each extra wrapped row, or the
     gutter drifts out of alignment with the text next to it. We estimate
     how many visual rows a line takes by measuring the monospace
     character width against the textarea's current content width (chars
     wrap at any character, matching word-break: break-all). */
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
    // Auto-grow the textarea to fit its content, so every line is visible
    // without an internal scrollbar or manually dragging the resize handle.
    ta.style.height = 'auto';
    ta.style.height = ta.scrollHeight + 'px';
    const perRow = charsPerGutterRow(ta);
    let n = 0;
    let atBlockStart = true;
    const gutterRows = [];
    ta.value.split('\\n').forEach(line => {
      const wraps = Math.max(1, Math.ceil(line.length / perRow));
      // First visual row = a real newline (an actual line in the entry).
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
      // Extra visual rows beyond the first = soft-wrap only, not a real
      // newline — mark them so they read differently from a blank real line.
      for (let i = 1; i < wraps; i++) gutterRows.push('<span class="wrap-mark">↳</span>');
    });
    gutter.innerHTML = gutterRows.join('\\n');
    gutter.scrollTop = ta.scrollTop;
  }

  /* Recompute on resize too, since the wrap width — and therefore how
     many visual rows each line takes — changes with the textarea's width. */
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

  /* ── Copy TSV output ── */
  function copyTSV(btn) {
    navigator.clipboard.writeText(document.getElementById('tsv-text').innerText).then(() => {
      const orig = btn.textContent;
      btn.textContent = '✓ Copied';
      setTimeout(() => { btn.textContent = orig; }, 1600);
    });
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

  /* ── Reset all fields ── */
  function resetAll() {
    // Metadata
    document.querySelector('[name=operator]').value  = '';
    document.querySelector('[name=creator]').value   = 'Auditor';
    document.querySelector('[name=created]').value   = '';

    // Datasets — clear back to one empty default row
    document.querySelector('[name=dataset_name_0]').value = '';
    document.getElementById('dataset-rows').innerHTML = '';
    dsRowCount = 1;

    // Paste tab — clear textarea
    document.getElementById('raw-input').value = '';

    // Manual tab — clear rows and start fresh
    document.getElementById('episode-rows').innerHTML = '';
    epRowCount = 0;
    addEpisodeRow();

    // Hide output section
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
      // Focus the URL field of the newly added row
      const rows = document.querySelectorAll('#episode-rows .ep-row');
      const lastRow = rows[rows.length - 1];
      if (lastRow) lastRow.querySelector('.ep-epid').focus();
    }
  });

  /* ── Keep the entry-number gutter in sync with the paste textarea ── */
  const rawInputEl = document.getElementById('raw-input');
  rawInputEl.addEventListener('input',  updatePasteGutter);
  rawInputEl.addEventListener('scroll', updatePasteGutter);

  /* Init one blank episode row */
  addEpisodeRow();
  /* Draw the gutter for any pre-filled paste content (e.g. after a form re-render) */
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

def build_tsv(operator, rows, creator, created):
    lines = []
    for r in rows:
        lines.append("\t".join([
            r["episode_id"], r["issue_type"], r["notes"],
            creator, operator, r["dataset"], PRIMARY_SITE, r["url"]  # ← r["url"] constructed from episode ID
        ]))
    return "\n".join(lines)

def build_table(operator, rows, creator, created):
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
    entries = []
    # Collect all dataset_name_* keys regardless of gaps in numbering
    keys = sorted([k for k in form.keys() if k.startswith("dataset_name_")],
                  key=lambda k: int(k.split("_")[-1]))
    for key in keys:
        i = key.split("_")[-1]
        name  = form.get(f"dataset_name_{i}", "").strip()
        start = form.get(f"dataset_start_{i}", "").strip()
        if name:
            entries.append((name, start))
    return entries

@app.route("/", methods=["GET", "POST"])
def index():
    tsv = table = raw = count = None
    operator            = ""
    creator             = "Auditor"
    created             = ""
    dataset_entries     = [("", "")]
    unmatched_datasets  = []

    if request.method == "POST":
        raw      = request.form["raw"]
        operator = request.form.get("operator", "").title()
        creator  = request.form.get("creator", "Auditor")
        created  = request.form.get("created", "")

        dataset_entries = parse_dataset_entries(request.form)

        rows  = parse(raw)
        rows, unmatched_datasets = assign_datasets(rows, dataset_entries)
        tsv   = build_tsv(operator, rows, creator, created)
        table = build_table(operator, rows, creator, created)
        count = len(rows)

    return render_template_string(HTML, tsv=tsv, table=table, raw=raw,
                                  count=count, operator=operator,
                                  creator=creator, created=created,
                                  dataset_entries=dataset_entries,
                                  issue_types=ISSUE_TYPES,
                                  unmatched_datasets=unmatched_datasets)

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
    operator        = request.form.get("operator", "").title()
    creator         = request.form.get("creator", "Auditor")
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
