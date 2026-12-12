/* ProofOfNo site — all numbers come from data files, never hardcoded.
   Primary sources:
   - data/cohorts.json (site manifest, generated from the public cohort
     receipts) for the funnel, tracker, ACT history and methodology.
   - ACT per day: 4 Dec from cohort-2026-12-04-counts.json at the repo
     root (counts derived from the 2026-12-04 cohort file, published
     2026-12-07 — the 4 Dec receipt has no counts field, so its bar
     never comes from the receipt); 5-7 Dec from the public receipt
     files (cohort-YYYY-MM-DD-receipt.json, field counts.act).
     A cohort with no receipt yet is shown as pending.
   - data/score-histogram.json for the per-cohort score distribution
     (aggregate bands only; no per-token scores anywhere).
   Fallback: data/manifest.json is a fallback copy of the chart and
   tracker numbers, identical to the primary sources. When a fetch
   from raw.githubusercontent.com fails, the manifest value is used
   for that date and the source line under the chart says so.
   This preview shows NO per-token decision rows: the per-token file
   is not loaded, not referenced, and must be excluded from the push. */
(function () {
  "use strict";
  var REPO_RAW = "https://raw.githubusercontent.com/kangaroo97/coingecko-longtail-agent/main/";
  var SKILL = "Model skill: not demonstrated (BSS +0.002; 95% CI includes zero)";

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function el(id) { return document.getElementById(id); }
  function showDataUnavailable(id) {
    var n = el(id);
    if (n) n.innerHTML = '<div class="empty-state">Data not available — the site data file could not be loaded. ' +
      'The last known state is not shown here rather than guessed.</div>';
  }
  function fetchJSON(url) {
    return fetch(url, { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    });
  }
  /* Read an ACT count out of a counts object, tolerating the shapes
     the counts file may use (counts.act / act / funnel.act). */
  function readAct(obj) {
    if (!obj || typeof obj !== "object") return null;
    var c = obj.counts || obj.funnel || obj;
    if (c && typeof c.act === "number") return c.act;
    if (typeof obj.act === "number") return obj.act;
    return null;
  }

  /* "2026-11-15 to 2026-11-17" -> "15–17 Nov 2026" (same-month ranges
     only; anything else is returned unchanged). */
  function shortDateRange(range) {
    var parts = String(range || "").split(" to ");
    if (parts.length !== 2) return String(range || "");
    var a = parts[0].split("-"), b = parts[1].split("-");
    var months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    if (a.length === 3 && b.length === 3 && a[0] === b[0] && a[1] === b[1]) {
      return parseInt(a[2], 10) + "–" + parseInt(b[2], 10) + " " + months[parseInt(a[1], 10) - 1] + " " + a[0];
    }
    return String(range);
  }

  function latestCohort(manifest) {
    return manifest.cohorts[manifest.cohorts.length - 1];
  }

  /* --- Hero funnel ---------------------------------------------------- */
  function renderHero(manifest) {
    var c = latestCohort(manifest);
    var k = c.counts;
    el("funnel-date").textContent = c.cohort_date;
    el("funnel-universe").textContent = k.universe_band;
    el("funnel-native").textContent = k.native;
    el("funnel-scored").textContent = k.scored + " of " + k.native + " total";
    el("funnel-act").textContent = k.act;
    el("refused-n").textContent = k.refused_total;
    el("abstain-n").textContent = k.abstain;
    /* §17.1 funnel sentence, filled from the latest cohort's counts
       (never hardcoded); hidden until the numbers are in. */
    var fs = el("funnel-sentence");
    if (fs) {
      fs.textContent = "Of " + k.universe_band + " tokens called \"Solana ecosystem\", " +
        k.native + " are native Solana. On " + c.cohort_date + ", " + k.scored +
        " could be scored and " + k.act + " are candidates for review.";
      fs.classList.remove("hidden");
    }
    var fl = el("funnel-loading");
    if (fl) fl.classList.add("hidden");
    el("hero-regime").textContent =
      "ACT counts follow the day's regime, not token selection: " +
      "the same frozen model scored " + k.scored + " of " + k.native +
      " tokens on " + c.cohort_date + " and marked " + k.act +
      " as candidates for review.";
  }

  /* --- ACT per day chart ---------------------------------------------- */
  function renderChart(manifest, acts) {
    var wrap = el("act-chart");
    var max = 1;
    manifest.cohorts.forEach(function (c) {
      var a = acts[c.cohort_date];
      if (typeof a === "number" && a > max) max = a;
    });
    var html = "";
    manifest.cohorts.forEach(function (c) {
      var act = acts[c.cohort_date];
      if (typeof act !== "number") {
        html += '<div class="chart-row"><span class="date">' + esc(c.cohort_date) + '</span>' +
          '<span class="bar-wrap"><span class="bar pending" style="width:100%"></span>' +
          '<span class="val pending">pending — no receipt yet</span></span></div>';
        return;
      }
      var pct = act === 0 ? 2 : Math.max(2, Math.round((act / 60) * 100));
      html += '<div class="chart-row"><span class="date">' + esc(c.cohort_date) + '</span>' +
        '<span class="bar-wrap"><span class="bar' + (act === 0 ? " zero" : "") + '" style="width:' + pct + '%"></span>' +
        '<span class="val">' + act + ' ACT</span></span></div>';
    });
    (manifest.cohort_dates_pending || []).forEach(function (d) {
      var act = acts[d];
      if (typeof act === "number") {
        var pct = Math.max(2, Math.round((act / 60) * 100));
        html += '<div class="chart-row"><span class="date">' + esc(d) + '</span>' +
          '<span class="bar-wrap"><span class="bar" style="width:' + pct + '%"></span>' +
          '<span class="val">' + act + ' ACT</span></span></div>';
      } else {
        html += '<div class="chart-row"><span class="date">' + esc(d) + '</span>' +
          '<span class="bar-wrap"><span class="bar pending" style="width:100%"></span>' +
          '<span class="val pending">pending — no receipt yet</span></span></div>';
      }
    });
    wrap.innerHTML = html;
    el("act-chart-note").textContent =
      "ACT counts follow the SOL regime, not token selection.";
  }

  /* ACT counts per date.
     4 Dec: repo-root counts file (the 4 Dec receipt has no counts
     field). 5-7 Dec: public receipts, counts.act. 8-15 Dec: pending
     unless a receipt appears. Any date whose remote fetch fails falls
     back to the local fallback copy (data/manifest.json), which holds
     numbers identical to the primary sources. Returns
     { acts: {date: n}, sources: {date: "counts-file"|"receipt"|"fallback"} }. */
  function fetchActCounts(manifest, fallback) {
    var dates = manifest.cohorts.map(function (c) { return c.cohort_date; })
      .concat(manifest.cohort_dates_pending || []);
    return Promise.all(dates.map(function (d) {
      var url = d === "2026-12-04"
        ? REPO_RAW + "cohort-2026-12-04-counts.json"
        : REPO_RAW + "cohort-" + d + "-receipt.json";
      return fetchJSON(url).then(function (r) {
        var act = readAct(r);
        return act == null ? null : [d, act, d === "2026-12-04" ? "counts-file" : "receipt"];
      }).catch(function () { return null; });
    })).then(function (pairs) {
      var acts = {}, sources = {};
      pairs.forEach(function (p) { if (p) { acts[p[0]] = p[1]; sources[p[0]] = p[2]; } });
      if (fallback && fallback.act_counts) {
        Object.keys(fallback.act_counts).forEach(function (d) {
          if (acts[d] == null) { acts[d] = fallback.act_counts[d]; sources[d] = "fallback"; }
        });
      }
      return { acts: acts, sources: sources };
    });
  }

  /* Chart source line, generated from the fetched sources (never a
     hard-coded date range): consecutive dates with the same source are
     grouped, e.g. "4 Dec — counts file; 5–8 Dec — public cohort
     receipts". A date whose remote fetch failed uses the fallback copy
     in data/manifest.json and is grouped under that source. Only
     2026-12-04 ever uses the counts file (see fetchActCounts), so its
     label names that file. */
  function renderChartSource(result) {
    var sources = result.sources || {};
    var dates = Object.keys(sources).sort();
    function nextDay(d) {
      var t = new Date(d + "T00:00:00Z").getTime() + 86400000;
      return new Date(t).toISOString().slice(0, 10);
    }
    var months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    function fmtDate(d) {
      var q = d.split("-");
      return parseInt(q[2], 10) + " " + months[parseInt(q[1], 10) - 1];
    }
    function fmtRange(start, end) {
      if (start === end) return fmtDate(start);
      var a = fmtDate(start).split(" "), b = fmtDate(end).split(" ");
      return a[1] === b[1] ? a[0] + "–" + b[0] + " " + b[1] : fmtDate(start) + " – " + fmtDate(end);
    }
    var groups = [];
    dates.forEach(function (d) {
      var last = groups[groups.length - 1];
      if (last && last.source === sources[d] && nextDay(last.end) === d) {
        last.end = d;
      } else {
        groups.push({ source: sources[d], start: d, end: d });
      }
    });
    var labels = {
      "counts-file": "cohort-2026-12-04-counts.json at the repo root (Dec 4 counts derived from the 2026-12-04 cohort file, published 2026-12-07). (the cohort file itself was removed from the public tree on 9 December 2026; earlier versions remain in the repository's git history)",
      "receipt": "public cohort receipts (counts.act).",
      "fallback": "fallback copy in data/manifest.json (numbers identical to the primary sources)."
    };
    var parts = groups.map(function (g) {
      return fmtRange(g.start, g.end) + " — " + (labels[g.source] || labels["fallback"]);
    });
    var usedFallback = dates.some(function (d) { return sources[d] === "fallback"; });
    el("act-chart-source").textContent =
      "Sources: " + parts.join(" ") +
      (usedFallback ? " At least one bar below uses the fallback copy in data/manifest.json because its remote source could not be fetched." : " No bar below uses the fallback copy.");
  }

  /* --- Score distribution (aggregate bands only) ----------------------
     Four small side-by-side histograms (one per cohort), scrolling
     horizontally on narrow screens instead of one long stacked list.
     Band labels use the 2-decimal formatter: "0.5–0.55" / "0.55–0.6"
     at every width. (Root cause of the wide-screen bug, found
     2026-12-07: the pushed app.js at 7bc2eaa already contains this
     formatter — git log shows no pushed version ever used 1 decimal,
     and the live served app.js carries it too — so the 1280px
     screenshot showing "0.5-0.6" / "0.6-0.6" predates the fix; it
     cannot have come from the pushed code. The formatter is kept
     here unchanged and the render is checked at 390/768/1024/1280.)
     The 0.55 ACT threshold is drawn as a dashed line between the
     0.50–0.55 band and the 0.55–0.60 band of every cohort. Bars use
     inline display:block: style.css .hbar sets height/background but
     no display, and .hbar-wrap is not flex (unlike the ACT chart's
     .bar-wrap), so the bare <span> stayed inline and width/height
     were ignored — the bars were invisible until this fix. The same
     fix is applied to the ACT-history bars, which share the class. */
  function renderScoreHistogram(data) {
    var wrap = el("score-hist");
    var html = '<div class="score-hist-wrap">';
    data.cohorts.forEach(function (c) {
      var maxN = 1;
      c.bands.forEach(function (b) { if (b.n > maxN) maxN = b.n; });
      html += '<div class="score-cohort" style="flex:1 0 248px;min-width:248px;margin-top:0">';
      html += '<h4>' + esc(c.cohort_date) + ' — ' + c.n_scored + ' scored</h4>';
      html += c.bands.map(function (b) {
        var fmt = function (v) { if (v >= 1) return "1.0"; return String(parseFloat(v.toFixed(2))); };
        var label = fmt(b.band_low) + "–" + fmt(b.band_high);
        var pct = b.n === 0 ? 2 : Math.max(2, Math.round((b.n / maxN) * 100));
        var row = '<div class="hist-row"><span class="band">' + label + '</span>' +
          '<span class="hbar-wrap"><span class="hbar" style="display:block;width:' + pct + '%"></span></span>' +
          '<span class="n">' + b.n + '</span></div>';
        /* ACT threshold sits between the 0.50–0.55 band and the
           0.55–0.60 band: scores at or above it are candidates. */
        if (b.band_high === 0.55) {
          row += '<div style="border-top:2px dashed var(--accent);margin:3px 0;font-size:12px;color:var(--accent)">ACT threshold 0.55 — at or above this line, a candidate for review</div>';
        }
        return row;
      }).join("");
      html += "</div>";
    });
    html += "</div>";
    wrap.innerHTML = html;
  }

  /* --- Cohort tracker --------------------------------------------------- */
  /* Tracker status from data, never a hard-coded "waiting".
     todayUTC is the current UTC date ("YYYY-MM-DD"); the caller may pass
     it explicitly (the tests do) instead of the real date.
     - c.resolution present -> "resolved" (neutral, never green) with the
       aggregate counts and the outcome label.
     - otherwise, if today is past the earliest-fetch date + 24 hours
       (today >= earliest_fetch_date + 1 day) and no aggregate is
       published -> "Resolution overdue" (amber).
     - otherwise -> "waiting for resolution" (neutral).
     A cohort entry without a memo (no tx_signature and no canonical_tx)
     never crashes the tracker: it shows "No memo yet". */
  function trackerStatus(c, todayUTC) {
    if (c.resolution) return "resolved";
    var fetchDate = (c.resolution_earliest_fetch_utc || "").slice(0, 10);
    if (!fetchDate) return "waiting";
    var graceEnd = new Date(Date.parse(fetchDate + "T00:00:00Z") + 86400000);
    if (todayUTC >= graceEnd.toISOString().slice(0, 10)) return "overdue";
    return "waiting";
  }
  function renderTracker(manifest, todayUTC) {
    var today = todayUTC || new Date().toISOString().slice(0, 10);
    var html = "";
    var resolvedCount = 0;
    manifest.cohorts.forEach(function (c) {
      var k = c.counts || {};
      /* Main MEMO row: the canonical transaction. Dec 7 recorded the
         same root hash twice; the receipt's top-level tx_signature is
         the retry (the duplicate), so it must never be the main row.
         When canonical_tx exists, the main row uses it and the
         duplicate is shown once, below, as a secondary row. */
      var tx;
      if (c.canonical_tx) {
        tx = '<div class="txline"><span class="tag">memo</span> <span class="tag canonical">canonical</span> ' +
          '<a href="' + esc(c.canonical_tx.explorer_url) + '" target="_blank" rel="noopener">' +
          esc(c.canonical_tx.signature.slice(0, 12)) + '…</a> · slot ' + c.canonical_tx.slot +
          ' · block ' + esc(c.canonical_tx.block_time_utc) + '</div>';
        if (c.duplicate_tx) {
          tx += '<div class="txline"><span class="tag duplicate">duplicate (same root hash)</span> ' +
            '<a href="' + esc(c.duplicate_tx.explorer_url) + '" target="_blank" rel="noopener">' +
            esc(c.duplicate_tx.signature.slice(0, 12)) + '…</a> · slot ' + c.duplicate_tx.slot +
            ' · block ' + esc(c.duplicate_tx.block_time_utc) + '</div>';
        }
        tx += '<div class="small muted">' + esc(c.canonical_rule) + '</div>';
      } else if (c.tx_signature) {
        tx = '<div class="txline"><span class="tag">memo</span> ' +
          '<a href="' + esc(c.explorer_url) + '" target="_blank" rel="noopener">' +
          esc(c.tx_signature.slice(0, 12)) + '…</a> · slot ' + c.slot +
          ' · block ' + esc(c.block_time_utc) + '</div>';
      } else {
        tx = '<div class="small muted">No memo yet — cohort not recorded.</div>';
      }
      if (c.root_hash_sha256) {
        tx += '<div class="small muted mono">root ' + esc(c.root_hash_sha256.slice(0, 16)) + '…</div>';
      }
      var status = trackerStatus(c, today);
      var statusHtml;
      var countsCell = k.scored != null
        ? k.scored + ' scored of ' + k.native + ' · ' + k.act + ' ACT · ' + k.abstain + ' abstain · ' + k.refused_total + ' refused'
        : 'Counts not published yet.';
      if (status === "resolved") {
        resolvedCount += 1;
        var r = c.resolution;
        var resLine = r.resolved + ' resolved · ' + r.pending + ' pending';
        if (r.outcome_by_decision) {
          var obd = r.outcome_by_decision;
          resLine += ' · ACT ' + obd.ACT.outcome_up + ' up / ' + obd.ACT.outcome_not_up + ' not up' +
            ' · ABSTAIN ' + obd.ABSTAIN.outcome_up + ' up / ' + obd.ABSTAIN.outcome_not_up + ' not up';
        }
        if (r.base_rate != null) {
          resLine += ' · base rate ' + (r.base_rate * 100).toFixed(1) + '%';
        }
        statusHtml = '<span class="status resolved">resolved</span><br><span class="small">' + esc(resLine) + '</span>' +
          (r.outcome ? '<br><span class="small muted">' + esc(r.outcome) + '</span>' : '');
      } else if (status === "overdue") {
        statusHtml = '<span class="status overdue">Resolution overdue</span>';
      } else {
        statusHtml = '<span class="status waiting">waiting for resolution</span>';
      }
      var point = (c.resolution_point_utc || "").slice(0, 10);
      var fetchFrom = (c.resolution_earliest_fetch_utc || "").slice(0, 10);
      html += '<tr><td data-label="Cohort">' + esc(c.cohort_date) + '</td>' +
        '<td data-label="Counts">' + countsCell + '</td>' +
        '<td data-label="Resolution point">' + esc(point || '—') +
        (fetchFrom ? '<br><span class="small muted">results from ' + esc(fetchFrom) + '</span>' : '') + '</td>' +
        '<td data-label="Status">' + statusHtml + '</td>' +
        '<td data-label="On-chain record">' + tx + '</td></tr>';
    });
    (manifest.cohort_dates_pending || []).forEach(function (d) {
      html += '<tr><td data-label="Cohort">' + esc(d) + '</td>' +
        '<td data-label="Counts">—</td>' +
        '<td data-label="Resolution point">—</td>' +
        '<td data-label="Status"><span class="status pending">pending — no receipt published yet</span></td>' +
        '<td data-label="On-chain record">—</td></tr>';
    });
    el("tracker-body").innerHTML = html;
    /* Lede from data: the 24-hour grace is stated, and the resolved
       count replaces "nothing has resolved yet" once a cohort resolves. */
    var lede = el("tracker-lede");
    if (lede) {
      var total = manifest.cohorts.length;
      lede.textContent = "Every daily cohort, waiting or resolved, with its on-chain record. Resolved and waiting are shown separately — " +
        (resolvedCount === 0 ? "nothing has resolved yet" : resolvedCount + " of " + total + " cohorts resolved") +
        ", and a missed resolution is shown as overdue only after a 24-hour grace past the earliest fetch date, never silently left as “waiting”.";
    }
  }

  /* --- ACT history (aggregates only) ------------------------------------ */
  function renderActHistory(manifest) {
    var h = manifest.act_history;
    el("act-kpi-hit").textContent = h.hit_rate_pct + "%";
    el("act-kpi-base").textContent = h.base_rate_pct_low + "–" + h.base_rate_pct_high + "%";
    el("act-kpi-median").textContent = h.median_rel_ret_pct + "%";
    el("act-kpi-mean").textContent = "+" + h.mean_rel_ret_pct + "%";
    /* The episode note in the data file is Indonesian ("satu episode
       pasar, 99 dari 123 ACT jatuh 15-17 Nov berturut-turut"); the
       site is English-first, so the note is composed here in English
       from the structured fields (episode_n, n_act, episode_dates).
       The locked verbatim Indonesian sentence in index.html is
       untouched. */
    var episode = "One market episode: " + h.episode_n + " of " + h.n_act +
      " ACTs occurred on " + shortDateRange(h.episode_dates) + ", three days in a row";
    el("act-history-note").innerHTML =
      "Mean is secondary: it is driven by an extreme tail (best +" + h.best_rel_ret_pct +
      "%) while " + h.share_below_sol_pct + "% of ACTs finished below SOL over 7 days " +
      "(worst " + h.worst_rel_ret_pct + "%). " + episode + ".";
    var maxN = 1;
    h.histogram.forEach(function (b) { if (b.n > maxN) maxN = b.n; });
    el("act-hist").innerHTML = h.histogram.map(function (b) {
      var label = b.band_high_pct == null
        ? "+" + b.band_low_pct + "% or more"
        : b.band_low_pct + "% to " + b.band_high_pct + "%";
      var cls = b.band_high_pct != null && b.band_high_pct <= 0 ? " loss" : "";
      var pct = Math.max(2, Math.round((b.n / maxN) * 100));
      return '<div class="hist-row"><span class="band">' + label + '</span>' +
        '<span class="hbar-wrap"><span class="hbar' + cls + '" style="display:block;width:' + pct + '%"></span></span>' +
        '<span class="n">' + b.n + '</span></div>';
    }).join("");
  }

  /* --- Calibration + methodology ---------------------------------------- */
  function renderMethodology(manifest) {
    var em = manifest.endpoint_map;
    el("endpoint-headline").textContent = em.headline;
    function group(title, items) {
      return '<div class="endpoint-group"><h4>' + title + '</h4><ul>' +
        items.map(function (e) { return "<li><code>" + esc(e) + "</code></li>"; }).join("") + "</ul></div>";
    }
    el("endpoint-groups").innerHTML =
      group("Feeds model v1 (1)", em.feeds_model) +
      group("Gates and rules (2)", em.gates_and_rules) +
      group("Context (8)", em.context);
    el("skill-two-numbers").innerHTML =
      "<p><strong>" + esc(manifest.skill_detail.test_set_brier_skill.label) + ": " +
      esc(manifest.skill_detail.test_set_brier_skill.value) + "</strong> — " +
      esc(manifest.skill_detail.test_set_brier_skill.detail) + "</p>" +
      "<p><strong>" + esc(manifest.skill_detail.demeaned_skill.label) + ": " +
      esc(manifest.skill_detail.demeaned_skill.value) + "</strong> — " +
      esc(manifest.skill_detail.demeaned_skill.detail) + "</p>" +
      "<p class=\"small muted\">Two different skill numbers on purpose: the first scores " +
      "the model against the base rate on the test set; the second scores it against " +
      "per-date demeaned outcomes (token-picking skill). Neither shows an edge.</p>";
    el("calibration-rows").innerHTML = manifest.calibration.map(function (b) {
      function fmt(v, suffix) {
        return v == null ? "—" : (Math.round(v * 10000) / 100) + (suffix || "");
      }
      return '<div class="cal-row"><span class="bucket">' + esc(b.bucket) + '</span><dl>' +
        "<div><dt>n</dt><dd>" + b.n + "</dd></div>" +
        "<div><dt>Mean predicted</dt><dd>" + fmt(b.mean_pred) + "</dd></div>" +
        "<div><dt>Observed</dt><dd>" + fmt(b.observed) + "</dd></div>" +
        "<div><dt>95% CI</dt><dd>" + (b.ci95_low == null ? "—" : "[" + fmt(b.ci95_low) + ", " + fmt(b.ci95_high) + "]") + "</dd></div>" +
        "</dl></div>";
    }).join("");
    el("market-context").innerHTML =
      "<p>" + esc(manifest.market_context.note) + "</p>" +
      "<p>" + esc(manifest.market_context.snapshot_2026_12_04) + " " +
      esc(manifest.market_context.snapshot_2026_12_07) + "</p>" +
      "<p class=\"small muted\">" + esc(manifest.market_context.attribution) +
      " · " + esc(manifest.frozen_universe_note) + "</p>";
  }

  /* --- Verify it yourself panel (SITE-PLAN §3) -------------------------
     One panel, two states decided by data:
     - RECOMPUTED (hash matches): only when the Dec 4 file is fetched
       from the main-branch raw URL and its SHA-256 equals the memo
       root AND the memo root equals the receipt and cohorts.json
       roots. Green.
     - RECORDED ON-CHAIN (block time checked): every other verified
       row. Memo found on devnet, root read, block time checked
       against the resolution point, aggregate receipt counts shown.
       Neutral, never green.
     - MISMATCH: amber, never green, both full hashes shown, the
       option (c) record below it.
     Fetch rule: the predictions file is fetched ONLY when
     file_ever_published === true (true only for 2026-12-04; a
     missing flag counts as false). Main-branch raw URL with a
     cache-bust parameter (?v=<timestamp>) + cache: 'no-store'.
     NEVER a SHA-pinned URL.
     One getTransaction per click, one automatic retry, then stop
     (the Dec 7 duplicate fallback is the one approved exception:
     if the canonical RPC fails, the duplicate may be read, labelled).
     No auto-verify on page load. The per-token decisions file is
     never loaded or referenced anywhere in this panel. */
  var RPC_URL = "https://api.devnet.solana.com";
  var PREDICTIONS_URL = REPO_RAW + "predictions-2026-12-04.json";

  /* Verbatim panel texts (SITE-PLAN §3 step 7; PANEL-FALLBACK-PLAN
     §3.2, §3.3, §4.1). Do not reword. */
  var EXPLAIN_200 = "What this panel checks: the root hash in the Solana memo, and whether it matches the root recomputed from the published file (4 December cohort only). The memo's block time precedes resolution, so the fingerprint of the decisions was committed before the outcomes were known.";
  var EXPLAIN_404 = "What this panel checks: the root hash in the Solana memo, and that its block time precedes resolution. The 4 December file was removed from the public tree (earlier versions remain in the repository's git history), so the root cannot be recomputed. The fingerprint of the decisions was committed before the outcomes were known.";
  var EXPLAIN_NEUTRAL = "What this panel checks: the root hash in the Solana memo, and that its block time precedes resolution. The fingerprint of the decisions was committed before the outcomes were known.";
  var HONEST_46_200 = "For the 4-6 December cohorts, the on-chain root commits to the complete cohort file, which contained per-token feature values. The 5-6 December files were never published. What is published here for 5-6 December are the aggregate counts in the public receipts. The root for 5-6 December cannot be recomputed from anything published here.";
  var HONEST_46_404 = "For the 4-6 December cohorts, the on-chain root commits to the complete cohort file, which contained per-token feature values. The 4 December file was removed from the public tree (earlier versions remain in the repository's git history); the 5-6 December files were never published. What is published here are the aggregate counts in the public receipts. The root therefore cannot be recomputed from anything published here.";
  var HONEST_715 = "For this cohort, the complete file was never published. The on-chain root commits to it. What is published here are the aggregate counts in the public receipts. The root cannot be recomputed from anything published here.";
  var LICENSE_SENTENCE = "Under CoinGecko's licence we cannot publish per-token feature values, so your browser cannot recompute this root from raw inputs. What you can check: the memo exists on Solana devnet, which root it commits to, and that its block time precedes resolution. What you cannot check: that the unpublished inputs produce these scores.";
  var WHY_NOT_RECOMPUTABLE = "The root is the SHA-256 of the complete cohort file, which contains per-token feature values we cannot publish. What is published here are only the aggregate counts in the public receipts, so the root cannot be recomputed from anything published here. Do not expect any published hash to match the root.";
  var WHAT_PANEL_PROVES = "This panel proves the memo exists, which root it commits to, and that it was recorded before resolution. It does not prove that the unpublished inputs produce these scores, or that the model has any skill. Model skill: not demonstrated (BSS +0.002; 95% CI includes zero).";
  var RPC_UNREACHABLE = "The devnet RPC could not be reached from your browser";
  var STORED_COPY_LABEL = "stored copy, not a live RPC call";
  var AFTER_RESOLUTION = "memo recorded after resolution point — this cohort's commitment does not precede its outcome";
  var DUPLICATE_READ_NOTE = "memo read from duplicate transaction (same root hash)";
  var DUPLICATE_EXPLAIN = "The first send attempt failed with a connection error before returning a signature, so the job retried. The first transaction had in fact already finalized. Both memos carry the same root hash; this is one cohort, not two.";
  /* Mismatch explanations are neutral by rule (SITE-PLAN §3 step 5c);
     the spec fixes no verbatim text for them, so these are plain
     statements of what differs, with no cause claimed. */
  var MISMATCH_RECOMPUTE_NOTE = "The hash recomputed in your browser does not match the root hash in the memo. Both hashes are shown in full. This does not by itself prove the file was changed: a stale cached copy or a wrong file can produce the same result. The on-chain record below is shown as recorded, without a recompute claim.";
  var MISMATCH_CROSSCHECK_NOTE = "The root hash in the memo does not match the root hash in the public receipt / cohorts.json. The hashes are shown in full. The on-chain record below is shown as recorded.";

  function cacheBust(url) {
    return url + (url.indexOf("?") === -1 ? "?v=" : "&v=") + Date.now() + "-" + Math.floor(Math.random() * 1e9);
  }

  /* SHA-256 over the fetched text minus exactly one trailing newline
     (CANONICAL-JSON.md). Hash over text, never re-serialize JSON. */
  function sha256Hex(text) {
    var stripped = text.charAt(text.length - 1) === "\n" ? text.slice(0, -1) : text;
    return crypto.subtle.digest("SHA-256", new TextEncoder().encode(stripped)).then(function (buf) {
      return Array.prototype.map.call(new Uint8Array(buf), function (b) {
        return ("0" + b.toString(16)).slice(-2);
      }).join("");
    });
  }

  /* Extract the memo text and its root hash from a getTransaction
     result. Two proven shapes:
     - live RPC with encoding jsonParsed: parsed instructions, program
       'spl-memo', ix.parsed (proven by the 8 Dec cross-origin spike);
     - stored raw copies (encoding json): meta.logMessages,
       'Program log: Memo (len N): "..."'.
     Accepts both the JSON-RPC envelope {result: ...} and a bare
     result object (the stored copies are bare). Returns
     {memo, root} or null. */
  function memoFromTx(tx) {
    var r = (tx && tx.result) || tx;
    if (!r) return null;
    var memo = "";
    var ixs = r.transaction && r.transaction.message && r.transaction.message.instructions;
    if (ixs) {
      for (var i = 0; i < ixs.length; i++) {
        if (ixs[i].program === "spl-memo" && typeof ixs[i].parsed === "string") memo = ixs[i].parsed;
      }
    }
    if (!memo && r.meta && r.meta.logMessages) {
      for (var j = 0; j < r.meta.logMessages.length; j++) {
        var m = /Memo \(len \d+\): "([^"]*)"/.exec(r.meta.logMessages[j] || "");
        if (m) memo = m[1];
      }
    }
    if (!memo) return null;
    var root = /sha256:([0-9a-f]{64})/.exec(memo);
    return { memo: memo, root: root ? root[1] : null };
  }

  function txBlockTimeISO(tx) {
    var r = (tx && tx.result) || tx;
    if (!r || typeof r.blockTime !== "number") return null;
    return new Date(r.blockTime * 1000).toISOString();
  }

  function txSlot(tx) {
    var r = (tx && tx.result) || tx;
    return r && typeof r.slot === "number" ? r.slot : null;
  }

  function rpcGetTransaction(sig) {
    return fetch(RPC_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "getTransaction",
        params: [sig, { commitment: "finalized", maxSupportedTransactionVersion: 0, encoding: "jsonParsed" }] })
    }).then(function (resp) {
      if (!resp.ok) throw new Error("HTTP " + resp.status);
      return resp.json();
    }).then(function (d) {
      if (d.error) throw new Error("RPC error " + (d.error.code || "") + ": " + (d.error.message || JSON.stringify(d.error)));
      if (!d.result) throw new Error("RPC returned no result (retention)");
      return d.result;
    });
  }

  /* One automatic retry, then stop. Returns {tx} or {error}. */
  function rpcWithRetry(sig, log) {
    return rpcGetTransaction(sig).then(function (tx) {
      log.push("RPC getTransaction " + sig.slice(0, 12) + "… attempt 1: ok, slot " + txSlot(tx));
      return { tx: tx };
    }).catch(function (e1) {
      log.push("RPC getTransaction " + sig.slice(0, 12) + "… attempt 1: " + (e1 && e1.message || e1));
      return rpcGetTransaction(sig).then(function (tx) {
        log.push("RPC getTransaction " + sig.slice(0, 12) + "… attempt 2: ok, slot " + txSlot(tx));
        return { tx: tx };
      }).catch(function (e2) {
        log.push("RPC getTransaction " + sig.slice(0, 12) + "… attempt 2: " + (e2 && e2.message || e2));
        return { error: String(e2 && e2.message || e2) };
      });
    });
  }

  /* Fetch the Dec 4 predictions file. Returns {status, text} on an
     HTTP response, or {networkError} on a network failure. The caller
     owns the retry policy (404 -> one fresh retry; network error ->
     degrade, no retry). */
  function fetchPredictionsFile(log) {
    var url = cacheBust(PREDICTIONS_URL);
    log.push("GET " + url);
    return fetch(url, { cache: "no-store" }).then(function (resp) {
      log.push("GET " + url + " -> HTTP " + resp.status);
      if (resp.status === 200) return resp.text().then(function (t) { return { status: 200, text: t }; });
      return { status: resp.status, text: null };
    }).catch(function (e) {
      log.push("GET " + url + " -> network error: " + (e && e.message || e));
      return { networkError: String(e && e.message || e) };
    });
  }

  /* Fetch a cohort's public receipt for the cross-check. Best effort:
     any failure returns null and the cross-check compares the memo
     root with cohorts.json only (noted in the result). */
  function fetchReceipt(date, log) {
    var url = cacheBust(REPO_RAW + "cohort-" + date + "-receipt.json");
    log.push("GET " + url);
    return fetch(url, { cache: "no-store" }).then(function (resp) {
      log.push("GET " + url + " -> HTTP " + resp.status);
      if (!resp.ok) return null;
      return resp.json();
    }).catch(function (e) {
      log.push("GET " + url + " -> network error: " + (e && e.message || e));
      return null;
    });
  }

  /* Stored raw getTransaction copies in receipts/. The filenames are
     irregular (Dec 4 uses the tx-01- legacy name, Dec 7 the canonical
     name); the same candidate list is tried for every cohort, first
     200 wins. Dec 8 has no stored copy in the public repo, so the
     fallback is honestly absent for that cohort. */
  function storedCopyCandidates(date) {
    return [
      REPO_RAW + "receipts/cohort-" + date + "-tx-getTransaction.json",
      REPO_RAW + "receipts/cohort-" + date + "-canonical-tx-getTransaction.json",
      REPO_RAW + "receipts/tx-01-cohort-" + date + "-getTransaction.json"
    ];
  }
  function fetchStoredCopy(date, log) {
    var cands = storedCopyCandidates(date);
    var next = 0;
    /* State (a) "absent" only when EVERY candidate returns HTTP 404.
       Any other failure (timeout, 5xx, CORS, network error) is state
       (b) "unreachable": the copy may exist, it just could not be
       fetched right now. */
    var sawNon404 = false;
    function attempt() {
      if (next >= cands.length) return Promise.resolve({ error: sawNon404 ? "unreachable" : "absent" });
      var url = cacheBust(cands[next]);
      next += 1;
      log.push("GET " + url + " (stored copy)");
      return fetch(url, { cache: "no-store" }).then(function (resp) {
        log.push("GET " + url + " -> HTTP " + resp.status);
        if (!resp.ok) { if (resp.status !== 404) sawNon404 = true; return attempt(); }
        return resp.json().then(function (d) { return { tx: d, url: url }; });
      }).catch(function (e) {
        log.push("GET " + url + " -> network error: " + (e && e.message || e));
        sawNon404 = true;
        return attempt();
      });
    }
    return attempt();
  }

  /* The signature the panel verifies against. TRAP (7 Dec receipt):
     the top-level tx_signature is the DUPLICATE (slot 530299377).
     The panel must verify against the canonical transaction. */
  function cohortSig(c) {
    return c.canonical_tx ? c.canonical_tx.signature : c.tx_signature;
  }
  function cohortExplorer(c) {
    return c.canonical_tx ? c.canonical_tx.explorer_url : c.explorer_url;
  }
  function hasReceipt(c) {
    return !!(c.tx_signature && c.root_hash_sha256);
  }
  /* Receipt note: the old sentence is only for the case where the memo
     was read but the receipt could not be fetched. When the memo was
     not read, no cross-check was performed at all. */
  function receiptNoteText(receipt, memoRoot) {
    if (receipt) return null;
    return memoRoot
      ? "Public receipt could not be fetched in this session; the cross-check compared the memo root with cohorts.json only."
      : "No cross-check was performed because the memo could not be read.";
  }
  /* Resolution state from data only (SITE-PLAN §3: the resolution
     POINT passing while status is still waiting shows "Resolution
     overdue", never a silent "waiting"). */
  /* "Resolution overdue" follows the tracker rule: it shows only once
     today (UTC) is past the earliest-fetch date + 24 hours and no
     aggregate is published. Before that, "waiting". */
  function resolutionState(c, todayUTC) {
    if (c.resolution) return "resolved";
    if (c.status === "resolved") return "resolved";
    var fetchDate = (c.resolution_earliest_fetch_utc || "").slice(0, 10);
    if (!fetchDate) return "waiting";
    var today = todayUTC || new Date().toISOString().slice(0, 10);
    var graceEnd = new Date(Date.parse(fetchDate + "T00:00:00Z") + 86400000);
    if (today >= graceEnd.toISOString().slice(0, 10)) return "overdue";
    return "waiting";
  }

  function verifyRowHTML(c) {
    var k = c.counts || {};
    var state = resolutionState(c);
    var statusHtml;
    if (state === "resolved") statusHtml = '<span class="verify-status recorded">Resolved</span>';
    else if (state === "overdue") statusHtml = '<span class="verify-status overdue">Resolution overdue</span>';
    else statusHtml = '<span class="verify-status waiting">Waiting for resolution</span>';
    var countsLine = k.scored != null
      ? esc(k.scored) + " scored of " + esc(k.native) + " · " + esc(k.act) + " ACT · " + esc(k.abstain) + " abstain · " + esc(k.refused_total) + " refused"
      : "Counts not published yet.";
    var resLine = '<p class="small muted">Resolution point ' + esc((c.resolution_point_utc || "").slice(0, 10)) +
      " · results from " + esc((c.resolution_earliest_fetch_utc || "").slice(0, 10)) + "</p>";
    var resBlock = "";
    if (c.resolution) {
      var r = c.resolution;
      resBlock = '<div class="verify-resolution"><p><strong>Resolution:</strong> ' + esc(r.resolved) + " resolved, " + esc(r.pending) + " pending" +
        (r.resolved_at_utc ? " · " + esc(r.resolved_at_utc.slice(0, 10)) : "") + "</p>" +
        "<p>" + esc(r.outcome || "") + "</p>" +
        (r.outcome_by_decision
          ? "<p>ACT: " + esc(r.outcome_by_decision.ACT.outcome_up) + " up · " + esc(r.outcome_by_decision.ACT.outcome_not_up) + " not up; ABSTAIN: " + esc(r.outcome_by_decision.ABSTAIN.outcome_up) + " up · " + esc(r.outcome_by_decision.ABSTAIN.outcome_not_up) + " not up</p>" : "") +
        (r.base_rate != null ? "<p>Base rate: " + (r.base_rate * 100).toFixed(1) + "% of resolved tokens outperformed SOL.</p>" : "") +
        (r.skill_label ? '<p class="small muted">' + esc(r.skill_label) + "</p>" : "") + "</div>";
    }
    var txBlock = "";
    if (c.canonical_tx) {
      txBlock = '<div class="verify-txs"><p class="small muted">Root hash (same for both): <span class="mono">' + esc(c.root_hash_sha256) + "</span></p>" +
        '<div class="txline"><span class="tag canonical">canonical</span> ' +
        '<a href="' + esc(c.canonical_tx.explorer_url) + '" target="_blank" rel="noopener">' + esc(c.canonical_tx.signature.slice(0, 12)) + "…</a> · slot " + c.canonical_tx.slot + " · block " + esc(c.canonical_tx.block_time_utc) + "</div>" +
        (c.duplicate_tx
          ? '<div class="txline"><span class="tag duplicate">duplicate (same root hash)</span> ' +
            '<a href="' + esc(c.duplicate_tx.explorer_url) + '" target="_blank" rel="noopener">' + esc(c.duplicate_tx.signature.slice(0, 12)) + "…</a> · slot " + c.duplicate_tx.slot + " · block " + esc(c.duplicate_tx.block_time_utc) + "</div>"
          : "") +
        '<p class="small muted">' + esc(c.canonical_rule || "canonical transaction = the earliest finalized transaction carrying this root hash") + "</p>" +
        "<p class=\"small\">" + esc(DUPLICATE_EXPLAIN) + "</p></div>";
    }
    /* Sentence selection is by DATA (the file_ever_published flag),
       never by date: the 4-6 Dec variants display only on the row
       whose flag is true; every other row shows the 7-15 Dec sentence.
       Before Verify runs, the flagged row shows the neutral variant
       (the fetch has not finished). */
    var everPublished = c.file_ever_published === true;
    var honest = everPublished ? HONEST_46_200 : HONEST_715;
    var btnHtml;
    if (!hasReceipt(c)) {
      btnHtml = '<button type="button" class="verify-btn" disabled>No memo yet — cohort not recorded</button>';
    } else {
      btnHtml = '<button type="button" class="verify-btn" data-date="' + esc(c.cohort_date) + '">Verify</button>';
    }
    return '<div class="card verify-row" id="verify-' + esc(c.cohort_date) + '">' +
      "<h3>" + esc(c.cohort_date) + " " + statusHtml + "</h3>" +
      '<p class="small">' + countsLine + "</p>" + resLine + resBlock + txBlock +
      '<p class="verify-explain">' + esc(EXPLAIN_NEUTRAL) + "</p>" +
      '<p class="verify-honest">' + esc(honest) + "</p>" +
      btnHtml +
      '<div class="verify-result" aria-live="polite"></div>' +
      "</div>";
  }

  function renderVerifyPanel(manifest) {
    var wrap = el("verify-panel");
    if (!wrap) return;
    var rows = manifest.cohorts.slice().reverse(); // latest first
    var html = "";
    rows.forEach(function (c) { html += verifyRowHTML(c); });
    (manifest.cohort_dates_pending || []).forEach(function (d) {
      html += '<div class="card verify-row" id="verify-' + esc(d) + '">' +
        "<h3>" + esc(d) + "</h3>" +
        '<p class="small muted">No receipt published yet — this cohort has not been recorded on-chain.</p>' +
        '<button type="button" class="verify-btn" disabled>No memo yet — cohort not recorded</button>' +
        '<div class="verify-result"></div></div>';
    });
    wrap.innerHTML = html;
    rows.forEach(function (c) {
      if (!hasReceipt(c)) return;
      var btn = document.querySelector('#verify-' + c.cohort_date + ' .verify-btn');
      if (btn) btn.addEventListener("click", function () { verifyCohort(c); });
    });
  }

  async function verifyCohort(c) {
    var row = document.getElementById("verify-" + c.cohort_date);
    if (!row) return;
    var btn = row.querySelector(".verify-btn");
    var result = row.querySelector(".verify-result");
    var explainEl = row.querySelector(".verify-explain");
    var honestEl = row.querySelector(".verify-honest");
    var log = [];
    var everPublished = c.file_ever_published === true;
    var k = c.counts || {};
    var countsLine = k.scored != null
      ? esc(k.scored) + " scored · " + esc(k.act) + " ACT · " + esc(k.abstain) + " abstain · " + esc(k.refused_total) + " refused (of " + esc(k.native) + " native)"
      : "Counts not published yet.";
    btn.disabled = true;
    btn.classList.add("busy");
    btn.textContent = "Verifying…";
    result.innerHTML =
      '<ul class="verify-checklist">' +
      '<li data-step="memo"><span class="ck">…</span> Memo found</li>' +
      '<li data-step="root"><span class="ck">…</span> Root read</li>' +
      '<li data-step="block"><span class="ck">…</span> Block time vs resolution</li>' +
      '</ul><div class="verify-outcome"></div>' +
      '<details class="verify-log"><summary>Fetch log</summary><pre class="verify-log-pre"></pre></details>';
    function renderLog() {
      var pre = row.querySelector(".verify-log-pre");
      if (pre) pre.textContent = log.join("\n");
    }
    function setStep(step, state, note) {
      var li = row.querySelector('[data-step="' + step + '"]');
      if (!li) return;
      var mark = state === "done" ? "✓" : state === "warn" ? "!" : state === "fail" ? "✗" : state === "na" ? "–" : "…";
      li.querySelector(".ck").textContent = mark;
      li.className = "ck-" + state;
      if (note) {
        var n = li.querySelector(".ck-note");
        if (!n) { n = document.createElement("span"); n.className = "ck-note small muted"; li.appendChild(n); }
        n.textContent = " — " + note;
      }
    }
    function hashLine(label, hash) {
      return '<p class="small"><strong>' + label + ':</strong> ' + (hash ? '<span class="mono">' + esc(hash) + "</span>" : '<span class="muted">not available</span>') + "</p>";
    }

    /* A. Predictions file — ONLY when the flag says the file was ever
       published. A single 404 does not prove removal: retry once with
       a fresh cache-bust; only a second consecutive 404 shows the
       404 variant. A network error degrades with no retry. */
    var fetchOutcome = "not-fetched"; // 'fetched' | '404-twice' | 'network' | 'uncertain'
    var recomputedHash = null;
    if (everPublished) {
      if (!window.crypto || !crypto.subtle) {
        log.push("SubtleCrypto unavailable in this browser context; recompute skipped.");
        fetchOutcome = "uncertain";
      } else {
        var f1 = await fetchPredictionsFile(log); renderLog();
        if (f1.networkError) {
          fetchOutcome = "network";
        } else if (f1.status === 404) {
          var f2 = await fetchPredictionsFile(log); renderLog();
          if (f2.networkError) fetchOutcome = "network";
          else if (f2.status === 404) fetchOutcome = "404-twice";
          else if (f2.status === 200) { recomputedHash = await sha256Hex(f2.text); fetchOutcome = "fetched"; log.push("recomputed SHA-256: " + recomputedHash); }
          else fetchOutcome = "network";
        } else if (f1.status === 200) {
          recomputedHash = await sha256Hex(f1.text); fetchOutcome = "fetched"; log.push("recomputed SHA-256: " + recomputedHash);
        } else {
          fetchOutcome = "network";
        }
      }
      renderLog();
    }

    /* B. RPC memo (canonical signature; the Dec 7 duplicate is the
       one approved fallback). One automatic retry, then stop. */
    var memoRoot = null, memoText = null, blockISO = null, slot = null, memoSource = null;
    var r = await rpcWithRetry(cohortSig(c), log); renderLog();
    var tx = r.tx || null;
    if (tx) memoSource = "rpc";
    if (!tx && c.duplicate_tx) {
      var rd = await rpcWithRetry(c.duplicate_tx.signature, log); renderLog();
      if (rd.tx) { tx = rd.tx; memoSource = "duplicate"; log.push(DUPLICATE_READ_NOTE); }
    }
    if (tx) {
      var m = memoFromTx(tx);
      memoText = m ? m.memo : null;
      memoRoot = m ? m.root : null;
      blockISO = txBlockTimeISO(tx);
      slot = txSlot(tx);
      setStep("memo", memoText ? "done" : "fail", memoSource === "duplicate" ? DUPLICATE_READ_NOTE : null);
      setStep("root", memoRoot ? "done" : "fail");
    } else {
      setStep("memo", "fail");
      setStep("root", "fail");
    }
    /* Stored-copy fallback when live RPC failed after its retry.
       storedFail records why no copy was retrieved, for the NOT CHECKED
       reason below. Default "absent" when the fallback did not run. */
    var storedFail = "absent";
    if (!tx) {
      var stored = await fetchStoredCopy(c.cohort_date, log); renderLog();
      if (stored && stored.error) storedFail = stored.error;
      if (stored && stored.tx) {
        var sm = memoFromTx(stored.tx);
        if (sm && sm.root) {
          memoText = sm.memo; memoRoot = sm.root;
          blockISO = txBlockTimeISO(stored.tx);
          slot = txSlot(stored.tx);
          memoSource = "stored";
          log.push("memo read from stored copy: " + stored.url);
          setStep("memo", "done", STORED_COPY_LABEL);
          setStep("root", "done");
        }
      }
    }

    /* C. Receipt fetch for the cross-check (best effort). */
    var receipt = await fetchReceipt(c.cohort_date, log); renderLog();
    var receiptRoot = receipt && receipt.root_hash_sha256 ? receipt.root_hash_sha256 : null;
    var receiptNote = receiptNoteText(receipt, memoRoot);
    var manifestRoot = c.root_hash_sha256 || null;

    /* D. Recompute mismatch: one fresh retry before concluding. A
       retry that fails (network) or 404s leaves the first differing
       hash unconfirmed, so no mismatch is concluded. */
    var mismatchKind = null; // 'recompute' | 'crosscheck'
    if (recomputedHash && memoRoot && recomputedHash !== memoRoot) {
      var f3 = await fetchPredictionsFile(log); renderLog();
      if (f3.status === 200) {
        recomputedHash = await sha256Hex(f3.text);
        log.push("recomputed SHA-256 (retry): " + recomputedHash);
        if (recomputedHash !== memoRoot) mismatchKind = "recompute";
      } else if (f3.status === 404) {
        recomputedHash = null; fetchOutcome = "uncertain";
        log.push("retry fetch returned 404 after a 200: recompute unavailable, no mismatch concluded.");
      } else {
        recomputedHash = null; fetchOutcome = "uncertain";
        log.push("retry fetch failed: recompute mismatch unconfirmed, no mismatch concluded.");
      }
      renderLog();
    }

    /* E. Cross-check (all rows, including the recompute path): the
       memo root must equal the receipt root AND the cohorts.json
       root. Any difference is a mismatch, never a recompute. */
    var crossDiffs = [];
    if (memoRoot) {
      if (receiptRoot && receiptRoot !== memoRoot) crossDiffs.push({ source: "public receipt", root: receiptRoot });
      if (manifestRoot && manifestRoot !== memoRoot) crossDiffs.push({ source: "cohorts.json", root: manifestRoot });
    }
    if (crossDiffs.length) mismatchKind = "crosscheck";

    /* F. Block time vs resolution point. */
    var pointISO = c.resolution_point_utc || null;
    var precedes = blockISO && pointISO ? (Date.parse(blockISO) < Date.parse(pointISO)) : null;
    var afterResolution = precedes === false;
    var blockNote = null;
    if (blockISO && pointISO) {
      var days = (Date.parse(pointISO) - Date.parse(blockISO)) / 86400000;
      blockNote = precedes
        ? "Block time " + blockISO.slice(0, 19) + "Z precedes the resolution point " + pointISO.slice(0, 19) + "Z by " + days.toFixed(1) + " days."
        : AFTER_RESOLUTION + " (block " + blockISO.slice(0, 19) + "Z, resolution point " + pointISO.slice(0, 19) + "Z).";
      setStep("block", precedes ? "done" : "warn", blockNote);
    } else {
      setStep("block", "na");
    }

    /* G. Explanation + honest-sentence variants, chosen from the
       fetch outcome (never from the date). In the after-resolution
       case the precedence-claiming texts must not be shown. */
    if (afterResolution) {
      explainEl.textContent = AFTER_RESOLUTION;
      honestEl.textContent = HONEST_715;
    } else if (everPublished) {
      if (fetchOutcome === "fetched") { explainEl.textContent = EXPLAIN_200; honestEl.textContent = HONEST_46_200; }
      else if (fetchOutcome === "404-twice") { explainEl.textContent = EXPLAIN_404; honestEl.textContent = HONEST_46_404; }
      else { explainEl.textContent = EXPLAIN_NEUTRAL; honestEl.textContent = HONEST_46_200; }
    }

    /* H. Render the result. */
    var out = "";
    function explorerLine() {
      /* The Python check needs the complete cohort file. The link
         appears only when that file was actually fetched in this
         session (everPublished cohorts whose file is gone from the
         public tree return 404, and the check cannot run). */
      var py = (everPublished && fetchOutcome === "fetched") ? ' · Python check: <a href="https://github.com/kangaroo97/coingecko-longtail-agent/blob/main/verify_predictions.py" target="_blank" rel="noopener">verify_predictions.py</a>' : '';
      return '<p class="small">Explorer: <a href="' + esc(cohortExplorer(c)) + '" target="_blank" rel="noopener">open the memo transaction</a>' + py + '</p>';
    }
    function recordedHTML() {
      var h = '<div class="verify-recorded">';
      h += '<p class="verify-status recorded"><strong>RECORDED ON-CHAIN (block time checked)</strong></p>';
      if (memoText) h += '<p class="small muted">Memo: <span class="mono">' + esc(memoText) + "</span></p>";
      h += hashLine("Root in the memo", memoRoot);
      h += hashLine("Root in the public receipt", receiptRoot);
      h += hashLine("Root in cohorts.json", manifestRoot);
      if (receiptNote) h += '<p class="small muted">' + esc(receiptNote) + "</p>";
      if (memoSource === "stored") h += '<p class="small"><strong>' + esc(STORED_COPY_LABEL) + '</strong> — the memo text above comes from a stored copy of the raw transaction in the public repo, not from a live RPC call.</p>';
      if (memoSource === "duplicate") h += '<p class="small">' + esc(DUPLICATE_READ_NOTE) + '.</p>';
      if (blockISO) h += '<p class="small">Memo block time ' + esc(blockISO.slice(0, 19)) + "Z · slot " + esc(slot) + " · resolution point " + esc((pointISO || "").slice(0, 19)) + "Z.</p>";
      if (blockNote) h += '<p class="small">' + esc(blockNote) + "</p>";
      h += '<p class="small">' + countsLine + "</p>";
      h += explorerLine();
      /* The licence sentence and the two §3.3 items state the root
         cannot be recomputed and that the block time precedes
         resolution; in the after-resolution case those claims are
         false, so they are not shown there. */
      if (!afterResolution) {
        h += "<p>" + esc(LICENSE_SENTENCE) + "</p>";
        h += "<p>" + esc(WHY_NOT_RECOMPUTABLE) + "</p>";
        h += "<p>" + esc(WHAT_PANEL_PROVES) + "</p>";
      }
      h += "</div>";
      return h;
    }
    if (!memoRoot) {
      /* RPC failed after its retry and no stored copy exists: nothing
         was checked live. No (c) state, no green, no mismatch. */
      out += '<p class="verify-status notchecked"><strong>NOT CHECKED</strong></p>';
      out += "<p>" + esc(RPC_UNREACHABLE) + ".</p>";
      out += '<p class="small">' + (storedFail === "unreachable"
        ? "The memo could not be read from Solana devnet in this session (one automatic retry, then stopped). A stored copy could not be fetched right now (network or host unreachable). Try again in a moment. What is on record:"
        : "The memo could not be read from Solana devnet in this session (one automatic retry, then stopped). No stored copy of this transaction is in the public repo, so there is nothing to check against. What is on record:") + '</p>';
      if (recomputedHash) out += hashLine("Recomputed root (from the published file)", recomputedHash);
      out += hashLine("Root in the public receipt", receiptRoot);
      out += hashLine("Root in cohorts.json", manifestRoot);
      out += explorerLine();
      if (receiptNote) out += '<p class="small muted">' + esc(receiptNote) + "</p>";
    } else if (mismatchKind) {
      out += '<p class="verify-status mismatch"><strong>MISMATCH</strong></p>';
      if (mismatchKind === "recompute") {
        out += "<p>" + esc(MISMATCH_RECOMPUTE_NOTE) + "</p>";
        out += hashLine("Recomputed hash", recomputedHash);
        out += hashLine("Root in the memo", memoRoot);
      } else {
        out += "<p>" + esc(MISMATCH_CROSSCHECK_NOTE) + "</p>";
        out += hashLine("Root in the memo", memoRoot);
        out += hashLine("Root in the public receipt", receiptRoot);
        out += hashLine("Root in cohorts.json", manifestRoot);
      }
      out += recordedHTML();
    } else if (recomputedHash && recomputedHash === memoRoot) {
      /* RECOMPUTED requires both: the recomputed hash equals the memo
         root AND the cross-check passed (mismatchKind is null here).
         The licence sentence and the §3.3 items are not shown in
         this state: they state the root cannot be recomputed, which
         is false for this row while the file is published. */
      out += '<p class="verify-status recomputed"><strong>RECOMPUTED (hash matches)</strong></p>';
      if (memoText) out += '<p class="small muted">Memo: <span class="mono">' + esc(memoText) + "</span></p>";
      out += hashLine("Recomputed hash", recomputedHash);
      out += hashLine("Root in the memo", memoRoot);
      out += hashLine("Root in the public receipt", receiptRoot);
      out += hashLine("Root in cohorts.json", manifestRoot);
      if (blockNote) out += '<p class="small">' + esc(blockNote) + "</p>";
      out += '<p class="small">' + countsLine + "</p>";
      out += explorerLine();
    } else {
      out += recordedHTML();
    }
    var outcomeEl = row.querySelector(".verify-outcome");
    if (outcomeEl) outcomeEl.innerHTML = out;
    renderLog();
    btn.disabled = false;
    btn.classList.remove("busy");
    btn.textContent = "Verify";
    /* Test hook: the harness reads this to know the flow finished. */
    row.setAttribute("data-verify-state",
      !memoRoot ? "not-checked" : mismatchKind ? "mismatch" : (recomputedHash && recomputedHash === memoRoot) ? "recomputed" : "recorded");
  }

  /* --- Boot --------------------------------------------------------------- */
  fetchJSON("data/manifest.json").catch(function () { return null; }).then(function (fallback) {
    return fetchJSON("data/cohorts.json").then(function (manifest) {
      document.querySelectorAll(".skill-label").forEach(function (n) { n.textContent = manifest.skill_label; });
      el("snapshot-label").textContent = manifest.snapshot_label;
      renderHero(manifest);
      renderTracker(manifest);
      renderVerifyPanel(manifest);
      renderActHistory(manifest);
      renderMethodology(manifest);
      renderChart(manifest, (fallback && fallback.act_counts) || {});
      return fetchActCounts(manifest, fallback).then(function (result) {
        renderChart(manifest, result.acts);
        renderChartSource(result);
      });
    });
  }).catch(function () {
    ["funnel-block", "verify-block", "act-chart-block", "score-hist-block", "tracker-block", "act-history-block", "methodology-block", "market-context"]
      .forEach(showDataUnavailable);
  });

  fetchJSON("data/score-histogram.json").then(function (d) {
    renderScoreHistogram(d);
  }).catch(function () { showDataUnavailable("score-hist-block"); });
})();
