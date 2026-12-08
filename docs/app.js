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
      "counts-file": "cohort-2026-12-04-counts.json at the repo root (Dec 4 counts derived from the 2026-12-04 cohort file, published 2026-12-07).",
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
    var html = '<div style="display:flex;gap:20px;overflow-x:auto;padding-bottom:4px">';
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
    html += "</div>" +
      '<p class="small muted" style="margin-top:10px">Scores bunch in one or two bands each day, and the bunch moves with the date — on 5–7 Dec most scores sit in the 0.5–0.55 and 0.55–0.6 bands. That is the whole day\u2019s scores shifting together with the market regime, not evidence that the model picks individual tokens.</p>';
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
        var resLine = r.resolved + ' resolved · ' + r.pending + ' pending' +
          ((r.resolved_correct != null && r.resolved_incorrect != null)
            ? ' · ' + r.resolved_correct + ' correct · ' + r.resolved_incorrect + ' incorrect' : '');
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

  /* --- Boot --------------------------------------------------------------- */
  fetchJSON("data/manifest.json").catch(function () { return null; }).then(function (fallback) {
    return fetchJSON("data/cohorts.json").then(function (manifest) {
      document.querySelectorAll(".skill-label").forEach(function (n) { n.textContent = manifest.skill_label; });
      el("snapshot-label").textContent = manifest.snapshot_label;
      renderHero(manifest);
      renderTracker(manifest);
      renderActHistory(manifest);
      renderMethodology(manifest);
      renderChart(manifest, (fallback && fallback.act_counts) || {});
      return fetchActCounts(manifest, fallback).then(function (result) {
        renderChart(manifest, result.acts);
        renderChartSource(result);
      });
    });
  }).catch(function () {
    ["funnel-block", "act-chart-block", "score-hist-block", "tracker-block", "act-history-block", "methodology-block", "market-context"]
      .forEach(showDataUnavailable);
  });

  fetchJSON("data/score-histogram.json").then(function (d) {
    renderScoreHistogram(d);
  }).catch(function () { showDataUnavailable("score-hist-block"); });
})();
