#!/usr/bin/env node
/* Tracker status test (no dependencies).
   Verifies the three-state rule + lede + 24-hour grace from the final
   tracker plan (2026-12-08): waiting / Resolution overdue / resolved.
   The functions are extracted from docs/app.js by brace matching, so the
   test always runs the shipped code.
   Run: node scripts/test-tracker-status.js (from the repo root). */
"use strict";
const fs = require("fs");
const path = require("path");

const SRC = fs.readFileSync(path.join(__dirname, "..", "docs", "app.js"), "utf8");

function extract(src, name) {
  const start = src.indexOf("function " + name + "(");
  if (start < 0) throw new Error("function " + name + " not found in docs/app.js");
  let i = src.indexOf("{", start);
  let depth = 0;
  for (; i < src.length; i++) {
    if (src[i] === "{") depth++;
    else if (src[i] === "}") {
      depth--;
      if (depth === 0) return src.slice(start, i + 1);
    }
  }
  throw new Error("unbalanced braces in " + name);
}

// Minimal DOM stub: one persistent element object per id.
const elements = {};
function makeEl(id) {
  return {
    id, innerHTML: "", textContent: "",
    setAttribute() {}, querySelector() { return null; },
    querySelectorAll() { return []; }, addEventListener() {},
  };
}
const stubDocument = {
  getElementById: (id) => (elements[id] = elements[id] || makeEl(id)),
  querySelector: () => null,
  querySelectorAll: () => [],
  createElement: () => makeEl(""),
};

const fns = ["esc", "el", "trackerStatus", "renderTracker"]
  .map((n) => extract(SRC, n)).join("\n");
const load = new Function("document", fns + "\nreturn { esc, el, trackerStatus, renderTracker };");
const { renderTracker } = load(stubDocument);

function cohort(overrides) {
  const base = {
    cohort_date: "2026-12-04",
    counts: { scored: 105, native: 190, act: 0, abstain: 105, refused_total: 85 },
    resolution_point_utc: "2026-12-11T00:00:00Z",
    resolution_earliest_fetch_utc: "2026-12-12T00:00:00Z",
    root_hash_sha256: "6d5a6df079bb78f70186906ae6b594f002032b8c6c7c2a82b781aa60b5406608",
    tx_signature: "4Bss7igwKXaf2S3Sfrnt8KgrFANJYwZqLivtm7RdWrTi9HXxDucgc283yB2gsPzpHc5MPD86pk8ZmHKPyUtRUUyq",
    explorer_url: "https://explorer.solana.com/tx/4Bss7igwKXaf2S3Sfrnt8KgrFANJYwZqLivtm7RdWrTi9HXxDucgc283yB2gsPzpHc5MPD86pk8ZmHKPyUtRUUyq?cluster=devnet",
    slot: 529580698,
    block_time_utc: "2026-12-05T01:36:23Z",
  };
  return Object.assign({}, base, overrides);
}
function render(manifest, today) {
  elements["tracker-body"] = makeEl("tracker-body");
  elements["tracker-lede"] = makeEl("tracker-lede");
  renderTracker(manifest, today);
  return { body: elements["tracker-body"].innerHTML, lede: elements["tracker-lede"].textContent };
}

let pass = 0, fail = 0;
function check(name, cond, detail) {
  if (cond) { pass++; console.log("PASS: " + name); }
  else { fail++; console.log("FAIL: " + name + (detail ? " — " + detail : "")); }
}

// 1. Before the earliest-fetch date, no aggregate -> waiting.
let r = render({ cohorts: [cohort()], cohort_dates_pending: [] }, "2026-12-11");
check("1 before results-from date, no agg -> waiting for resolution",
  r.body.includes("waiting for resolution") && !r.body.includes("Resolution overdue"));

// 2. ON the earliest-fetch date, no aggregate -> still waiting (24h grace).
r = render({ cohorts: [cohort()], cohort_dates_pending: [] }, "2026-12-12");
check("2 on results-from date, no agg -> waiting (grace, not overdue)",
  r.body.includes("waiting for resolution") && !r.body.includes("Resolution overdue"));

// 3. Earliest-fetch date + 1 day, no aggregate -> Resolution overdue (grace boundary).
r = render({ cohorts: [cohort()], cohort_dates_pending: [] }, "2026-12-13");
check("3 results-from + 1 day, no agg -> Resolution overdue",
  r.body.includes("Resolution overdue") && !r.body.includes("waiting for resolution"));

// 4. Earliest-fetch date + 2 days, no aggregate -> still Resolution overdue.
r = render({ cohorts: [cohort()], cohort_dates_pending: [] }, "2026-12-14");
check("4 results-from + 2 days, no agg -> Resolution overdue",
  r.body.includes("Resolution overdue"));

// 5. Aggregate present -> resolved with counts, outcome label, correct/incorrect.
const withRes = cohort({ resolution: {
  resolved: 105, pending: 0, resolved_at_utc: "2026-12-12T01:30:00Z",
  skill_label: "skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)",
  outcome: "7-day token return relative to SOL, gross",
  resolved_correct: 60, resolved_incorrect: 45,
} });
r = render({ cohorts: [withRes], cohort_dates_pending: [] }, "2026-12-13");
check("5 aggregate present -> resolved with counts + outcome + correct/incorrect",
  r.body.includes("resolved") && r.body.includes("105 resolved") && r.body.includes("0 pending") &&
  r.body.includes("60 correct") && r.body.includes("45 incorrect") &&
  r.body.includes("7-day token return relative to SOL, gross") &&
  !r.body.includes("Resolution overdue"));

// 6. Lede: none resolved -> "nothing has resolved yet" + grace stated;
//    one resolved -> "N of M cohorts resolved" + grace stated.
r = render({ cohorts: [cohort(), cohort({ cohort_date: "2026-12-05" })], cohort_dates_pending: [] }, "2026-12-11");
check("6a lede, none resolved -> nothing has resolved yet + 24-hour grace",
  r.lede.includes("nothing has resolved yet") && r.lede.includes("24-hour grace"));
r = render({ cohorts: [withRes, cohort({ cohort_date: "2026-12-05" })], cohort_dates_pending: [] }, "2026-12-13");
check("6b lede, one resolved -> 1 of 2 cohorts resolved + 24-hour grace",
  r.lede.includes("1 of 2 cohorts resolved") && r.lede.includes("24-hour grace"));

// 7. Aggregate WITHOUT correct/incorrect -> resolved, no correct/incorrect line.
const noCorrect = cohort({ resolution: {
  resolved: 105, pending: 0, resolved_at_utc: "2026-12-12T01:30:00Z",
  skill_label: "skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)",
  outcome: "7-day token return relative to SOL, gross",
} });
r = render({ cohorts: [noCorrect], cohort_dates_pending: [] }, "2026-12-13");
check("7 aggregate without correct/incorrect -> resolved, no correct/incorrect line",
  r.body.includes("resolved") && r.body.includes("105 resolved") &&
  !r.body.includes("correct") && !r.body.includes("incorrect"));

// 8. Guard: a cohort entry without a memo (no tx_signature, no root,
//    no resolution dates) must not crash the tracker.
let threw = false;
try {
  r = render({ cohorts: [{ cohort_date: "2026-12-09", counts: {} }], cohort_dates_pending: [] }, "2026-12-13");
} catch (e) { threw = true; }
check("8 entry without memo -> no crash, shows No memo yet",
  !threw && r.body.includes("No memo yet"));

console.log("\n" + pass + " passed, " + fail + " failed");
process.exit(fail ? 1 : 0);
