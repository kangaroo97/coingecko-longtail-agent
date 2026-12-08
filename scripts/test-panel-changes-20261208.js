#!/usr/bin/env node
/* Panel changes test, 8 Dec 2026 (no dependencies).
   Verifies the Dec 8 panel revisions on the panel branch:
   1. resolutionState "overdue" follows the tracker rule (earliest-fetch
      date + 24h grace), not the resolution point.
   2. Pre-click, a row shows the NEUTRAL explanation variant; the 200
      variant appears only after a successful fetch (here: the row HTML
      contains EXPLAIN_NEUTRAL and not EXPLAIN_200).
   3. The resolved block shows the new schema (outcome_by_decision +
      base_rate) and contains no "Correct"/"incorrect".
   4. The block-time checklist row uses the amber "warn" state (mark "!",
      class ck-warn) when the block time does not precede the point.
   Functions are extracted from docs/app.js, so the test runs shipped code.
   Run: node scripts/test-panel-changes-20261208.js (from the repo root). */
"use strict";
const fs = require("fs");
const path = require("path");

const SRC = fs.readFileSync(path.join(__dirname, "..", "docs", "app.js"), "utf8");
const CSS = fs.readFileSync(path.join(__dirname, "..", "docs", "style.css"), "utf8");
const HTML = fs.readFileSync(path.join(__dirname, "..", "docs", "index.html"), "utf8");

function extractFn(src, name) {
  const start = src.indexOf("function " + name + "(");
  if (start < 0) throw new Error("function " + name + " not found in docs/app.js");
  let i = src.indexOf("{", start), depth = 0;
  for (; i < src.length; i++) {
    if (src[i] === "{") depth++;
    else if (src[i] === "}") { depth--; if (depth === 0) return src.slice(start, i + 1); }
  }
  throw new Error("unbalanced braces in " + name);
}
function extractConst(src, name) {
  const re = new RegExp("var " + name + " = (\"(?:[^\"\\\\]|\\\\.)*\");");
  const m = re.exec(src);
  if (!m) throw new Error("const " + name + " not found in docs/app.js");
  return "var " + name + " = " + m[1] + ";";
}

const CONSTS = ["EXPLAIN_200", "EXPLAIN_404", "EXPLAIN_NEUTRAL",
  "HONEST_46_200", "HONEST_46_404", "HONEST_715",
  "LICENSE_SENTENCE", "WHY_NOT_RECOMPUTABLE", "WHAT_PANEL_PROVES",
  "RPC_UNREACHABLE", "STORED_COPY_LABEL", "AFTER_RESOLUTION",
  "DUPLICATE_READ_NOTE", "DUPLICATE_EXPLAIN",
  "MISMATCH_RECOMPUTE_NOTE", "MISMATCH_CROSSCHECK_NOTE"]
  .map((n) => extractConst(SRC, n)).join("\n");
const FNS = ["esc", "resolutionState", "hasReceipt", "cohortSig",
  "cohortExplorer", "verifyRowHTML", "receiptNoteText"]
  .map((n) => extractFn(SRC, n)).join("\n");
const load = new Function(CONSTS + "\n" + FNS +
  "\nreturn { esc, resolutionState, verifyRowHTML, receiptNoteText };");
const { resolutionState, verifyRowHTML, receiptNoteText } = load();

// Fake DOM element for setStep (extracted separately below).
function makeLi() {
  const ck = { textContent: "" };
  return {
    className: "", _ck: ck, _note: null,
    querySelector: function (sel) {
      if (sel === ".ck") return ck;
      if (sel === ".ck-note") return this._note;
      return null;
    },
    appendChild: function (n) { this._note = n; },
  };
}

let pass = 0, fail = 0;
function check(name, cond, detail) {
  if (cond) { pass++; console.log("PASS: " + name); }
  else { fail++; console.log("FAIL: " + name + (detail ? " — " + detail : "")); }
}

function cohort(overrides) {
  const base = {
    cohort_date: "2026-12-04",
    counts: { scored: 105, native: 190, act: 0, abstain: 105, refused_total: 85 },
    status: "waiting",
    resolution_point_utc: "2026-12-11T00:00:00Z",
    resolution_earliest_fetch_utc: "2026-12-12T00:00:00Z",
    root_hash_sha256: "6d5a6df079bb78f70186906ae6b594f002032b8c6c7c2a82b781aa60b5406608",
    tx_signature: "4Bss7igwKXaf2S3Sfrnt8KgrFANJYwZqLivtm7RdWrTi9HXxDucgc283yB2gsPzpHc5MPD86pk8ZmHKPyUtRUUyq",
    explorer_url: "https://explorer.solana.com/tx/4Bss7igwKXaf2S3Sfrnt8KgrFANJYwZqLivtm7RdWrTi9HXxDucgc283yB2gsPzpHc5MPD86pk8ZmHKPyUtRUUyq?cluster=devnet",
    slot: 529580698,
    block_time_utc: "2026-12-05T01:36:23Z",
    file_ever_published: true,
  };
  return Object.assign({}, base, overrides);
}

// 1. resolutionState follows the tracker rule (earliest-fetch + 24h).
check("1a overdue: on earliest-fetch date -> waiting (grace)",
  resolutionState(cohort(), "2026-12-12") === "waiting");
check("1b overdue: earliest-fetch + 1 day, no resolution -> overdue",
  resolutionState(cohort(), "2026-12-13") === "overdue");
check("1c overdue: resolution present -> resolved (never overdue)",
  resolutionState(cohort({ resolution: { resolved: 105, pending: 0 } }), "2026-12-20") === "resolved");
check("1d overdue: point passed but inside grace -> waiting (not point-based)",
  resolutionState(cohort(), "2026-12-11") === "waiting");

// 2. Pre-click row HTML: neutral explanation, no 200 variant.
const rowHtml = verifyRowHTML(cohort());
const EXPLAIN_200 = /whether it matches the root recomputed from the published file/;
const EXPLAIN_NEUTRAL = /the root hash in the Solana memo, and that its block time precedes resolution/;
check("2a pre-click: explanation is the neutral variant",
  EXPLAIN_NEUTRAL.test(rowHtml));
check("2b pre-click: no 200 variant text before a fetch",
  !EXPLAIN_200.test(rowHtml));
check("2c pre-click: honest sentence makes no claim about the 4 Dec file",
  rowHtml.includes("The 5-6 December files were never published") &&
  !rowHtml.includes("was removed from the public tree"));

// 3. Resolved block: new schema, no Correct/incorrect.
const withRes = cohort({ resolution: {
  resolved: 105, pending: 0, resolved_at_utc: "2026-12-12T01:30:00Z",
  skill_label: "skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)",
  outcome: "7-day token return relative to SOL, gross",
  outcome_by_decision: {
    ACT: { outcome_up: 0, outcome_not_up: 0 },
    ABSTAIN: { outcome_up: 60, outcome_not_up: 45 },
  },
  base_rate: 0.5714285714285714,
} });
const resHtml = verifyRowHTML(withRes);
check("3a resolved block: ACT/ABSTAIN outcome breakdown shown",
  resHtml.includes("ACT: 0 up") && resHtml.includes("ABSTAIN: 60 up") &&
  resHtml.includes("45 not up"));
check("3b resolved block: base rate shown",
  resHtml.includes("Base rate: 57.1%"));
check("3c resolved block: no Correct/incorrect anywhere",
  !/correct/i.test(resHtml));

// 4. Amber block-time row: setStep "warn" state (mark "!", class ck-warn).
const setStepSrc = extractFn(SRC, "setStep");
const fakeRow = { _li: makeLi(), querySelector: function () { return this._li; } };
const fakeDocument = { createElement: function () { return { className: "", textContent: "" }; } };
const setStep = new Function("row", "document", setStepSrc + "\nreturn setStep;")(fakeRow, fakeDocument);
setStep("block", "warn", "block after point");
check("4a setStep warn: mark is ! and class is ck-warn (amber)",
  fakeRow._li._ck.textContent === "!" && fakeRow._li.className === "ck-warn");
check("4b block call uses warn (not fail) when the block does not precede",
  SRC.includes('setStep("block", precedes ? "done" : "warn", blockNote)'));
check("4c CSS: .ck-warn is amber",
  /\.verify-checklist li\.ck-warn \.ck \{ color: var\(--amber\); \}/.test(CSS));

// 5. No "correct" left in the panel code (docs/app.js).
check("5 no correct/incorrect in docs/app.js",
  !/resolved_correct|resolved_incorrect|\bcorrect\b/i.test(SRC));

// 6. Disabled ("No memo yet") button: neutral gray, readable contrast.
check("6a disabled button: neutral gray rule (not accent, not busy)",
  CSS.includes(".verify-btn:disabled:not(.busy) { background: var(--surface-2); color: var(--muted); border-color: var(--border); opacity: 1; cursor: not-allowed; }"));
check("6b disabled button: hover does not recolour it",
  CSS.includes(".verify-btn:not(:disabled):hover"));
function lum(hexs) {
  const ch = [0, 2, 4].map((i) => parseInt(hexs.substr(i, 2), 16) / 255);
  const lin = ch.map((c) => (c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4)));
  return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
}
const cr = (lum("9aa5b8") + 0.05) / (lum("1a2030") + 0.05);
check("6c disabled button contrast: muted #9aa5b8 on surface-2 #1a2030 >= 4.5 (WCAG AA)",
  cr >= 4.5, "ratio " + cr.toFixed(2) + ":1");

// 7. Verify button: focus/active keep the normal fill (only the outline may show).
check("7a focus keeps the normal background/color",
  CSS.includes(".verify-btn:focus-visible { background: var(--accent-dim); color: #fff; }"));
check("7b active keeps the normal background/color",
  CSS.includes(".verify-btn:active { background: var(--accent-dim); color: #fff; }"));

// 8. verify_predictions.py link only on the Dec 4 card (option A).
check("8 explorerLine: Python check link only when everPublished",
  SRC.includes("var py = everPublished ? ' · Python check:"));

// 9. English strings on the English page; Indonesian only via the toggle.
check("9a RPC message is English",
  SRC.includes('var RPC_UNREACHABLE = "The devnet RPC could not be reached from your browser";'));
check("9b stored-copy label is English",
  SRC.includes('var STORED_COPY_LABEL = "stored copy, not a live RPC call";'));
check("9c no Indonesian UI string left in app.js",
  !/tidak dapat dijangkau|salinan tersimpan/.test(SRC));
check("9d Indonesian versions are in the toggle glossary (index.html)",
  HTML.includes("The devnet RPC could not be reached from your browser = RPC devnet tidak dapat dijangkau dari browser Anda") &&
  HTML.includes("stored copy, not a live RPC call = salinan tersimpan, bukan RPC langsung"));

// 11. Verify hover only on devices that can hover (touch screens keep the normal fill).
check("11a hover rule is inside @media (hover: hover)",
  CSS.includes("@media (hover: hover) {\n  .verify-btn:not(:disabled):hover { background: var(--accent); color: #0b0e13; }\n}"));
check("11b no bare :hover rule left outside the media query",
  !/(^|\n)\.verify-btn:not\(:disabled\):hover \{/.test(CSS));

// 12. Receipt note: old sentence only when the memo was read.
check("12a receipt note (memo read, receipt missing) -> old sentence",
  receiptNoteText(null, "6d5a6df0") === "Public receipt could not be fetched in this session; the cross-check compared the memo root with cohorts.json only.");
check("12b receipt note (memo not read) -> no cross-check sentence",
  receiptNoteText(null, null) === "No cross-check was performed because the memo could not be read.");
check("12c receipt note (receipt present) -> null",
  receiptNoteText({ root_hash_sha256: "x" }, "6d5a6df0") === null);

// 13. Header language summary: label, text, styling.
check("13a header toggle label is the summary label",
  HTML.includes("<summary>Ringkasan dalam Bahasa Indonesia</summary>"));
const headerSummary = (HTML.match(/<summary>Ringkasan dalam Bahasa Indonesia<\/summary>\s*<p class="locked">([\s\S]*?)<\/p>/) || [])[1] || "";
check("13b summary text contains hash", headerSummary.includes("hash"));
check("13c summary text contains tanpa pernah berdagang", headerSummary.includes("tanpa pernah berdagang"));
check("13d summary text does not contain setiap keputusan", !headerSummary.includes("setiap keputusan"));
check("13e the other two toggles keep the Bahasa Indonesia label",
  (HTML.match(/<summary>Bahasa Indonesia<\/summary>/g) || []).length === 2);
check("13f CSS: .id-toggle spacing", CSS.includes(".id-toggle { margin: 16px 0; }"));
check("13g CSS: summary height follows content, text vertically centred",
  CSS.includes("display: inline-flex; align-items: center; min-height: 36px;"));
check("13h CSS: expanded paragraph clearly separated",
  CSS.includes(".id-toggle p.locked { margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--border); }"));

// 10. Stored-copy failure classification (async; uses the shipped code
// with a mocked fetch). State (a) "absent" only when EVERY candidate
// returns HTTP 404; any other failure is state (b) "unreachable".
const REPO_RAW_SRC = extractConst(SRC, "REPO_RAW");
const COPY_FNS = ["storedCopyCandidates", "cacheBust", "fetchStoredCopy"]
  .map((n) => extractFn(SRC, n)).join("\n");
function mockFetch(behaviours) {
  let i = 0;
  return function (url) {
    const b = behaviours[Math.min(i, behaviours.length - 1)];
    i++;
    if (b.reject) return Promise.reject(new Error(b.reject));
    return Promise.resolve({
      ok: b.status >= 200 && b.status < 300,
      status: b.status,
      json: function () { return Promise.resolve({ result: { slot: 1 } }); }
    });
  };
}
async function runCopy(behaviours) {
  const loadCopy = new Function("fetch", REPO_RAW_SRC + "\n" + COPY_FNS +
    "\nreturn fetchStoredCopy('2026-12-08', []);");
  return await loadCopy(mockFetch(behaviours));
}
(async function main() {
  const r10a = await runCopy([{ status: 404 }, { status: 404 }, { status: 404 }]);
  check("10a stored copy: all 404 -> error absent (state a)",
    r10a && r10a.error === "absent", JSON.stringify(r10a));
  const r10b = await runCopy([{ status: 404 }, { reject: "timeout" }, { status: 404 }]);
  check("10b stored copy: 404 + timeout + 404 -> error unreachable (state b)",
    r10b && r10b.error === "unreachable", JSON.stringify(r10b));
  const r10c = await runCopy([{ status: 500 }, { status: 500 }, { status: 503 }]);
  check("10c stored copy: 5xx -> error unreachable (state b)",
    r10c && r10c.error === "unreachable", JSON.stringify(r10c));
  const r10d = await runCopy([{ status: 200 }, { status: 404 }, { status: 404 }]);
  check("10d stored copy: first 200 -> returns tx (success path intact)",
    r10d && !!r10d.tx && !!r10d.url, JSON.stringify(r10d && Object.keys(r10d)));
  check("10e NOT CHECKED reason (a): all-404 text present",
    SRC.includes("No stored copy of this transaction is in the public repo, so there is nothing to check against."));
  check("10f NOT CHECKED reason (b): unreachable text present",
    SRC.includes("A stored copy could not be fetched right now (network or host unreachable). Try again in a moment."));
  check("10g NOT CHECKED reason: chosen from storedFail",
    SRC.includes('storedFail === "unreachable"'));

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
