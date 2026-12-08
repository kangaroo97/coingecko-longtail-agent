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
  "cohortExplorer", "verifyRowHTML"]
  .map((n) => extractFn(SRC, n)).join("\n");
const load = new Function(CONSTS + "\n" + FNS +
  "\nreturn { esc, resolutionState, verifyRowHTML };");
const { resolutionState, verifyRowHTML } = load();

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

console.log("\n" + pass + " passed, " + fail + " failed");
process.exit(fail ? 1 : 0);
