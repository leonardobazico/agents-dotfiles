(() => {
  const DATA = JSON.parse(document.getElementById("review-data").textContent);
  const STEP_MAP = Object.fromEntries(DATA.steps.map((s) => [s.id, s]));
  const HAS_FINDINGS = DATA.findings.length + DATA.rulings.length + DATA.deferred.length > 0;
  const HAS_FOLLOWUP = Boolean(DATA.followUp && ((DATA.followUp.steps || []).length || (DATA.followUp.cleanup || []).length));
  const STORAGE_KEY = "change-review-" + DATA.meta.stateFingerprint;

  function defaultState() {
    const checkStatus = {};
    for (const v of DATA.verifications) {
      checkStatus[v.id] = v.tier === "agent-verified" ? "pass" : "todo";
    }
    const stepFilters = {};
    for (const s of DATA.steps) stepFilters[s.id] = s.defaultFilter;
    return {
      activeView: "walkthrough",
      activeStepId: DATA.steps[0].id,
      stepStatus: {},
      stepNotes: {},
      stepFilters,
      fileSearch: "",
      unviewedOnly: false,
      viewedFiles: {},
      checkStatus,
      checkNotes: {},
      rulingChoice: {},
      rulingNotes: {},
      deferredWantFix: {},
      followUpDone: {},
      resetArmed: false,
    };
  }

  function loadState() {
    const base = defaultState();
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (!saved || typeof saved !== "object") return base;
      return {
        ...base,
        ...saved,
        stepFilters: { ...base.stepFilters, ...(saved.stepFilters || {}) },
        checkStatus: { ...base.checkStatus, ...(saved.checkStatus || {}) },
        resetArmed: false,
      };
    } catch {
      return base;
    }
  }

  let state = loadState();
  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...state, resetArmed: false }));
    } catch {}
  }

  function esc(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function computeReadiness() {
    const totalSteps = DATA.steps.length;
    const stepsApproved = DATA.steps.filter((s) => state.stepStatus[s.id] === "approved").length;
    const stepsFlagged = DATA.steps.filter((s) => state.stepStatus[s.id] === "flagged").length;
    const mustRuns = DATA.verifications.filter((v) => v.tier === "must-run");
    const mustCleared = mustRuns.filter((v) => ["pass", "skip"].includes(state.checkStatus[v.id])).length;
    const anyFailed = DATA.verifications.filter((v) => state.checkStatus[v.id] === "fail").length;
    const rulingsRevisit = DATA.rulings.filter((r) => state.rulingChoice[r.id] === "revisit").length;
    const deferredFixes = DATA.deferred.filter((d) => state.deferredWantFix[d.id]).length;
    const blockers = (totalSteps - stepsApproved) + (mustRuns.length - mustCleared) + rulingsRevisit + deferredFixes;
    return {
      totalSteps, stepsApproved, stepsFlagged,
      mustTotal: mustRuns.length, mustCleared, mustLeft: mustRuns.length - mustCleared,
      anyFailed, rulingsRevisit, deferredFixes, blockers,
    };
  }

  function stepViewedCount(step) {
    return step.files.filter((f) => state.viewedFiles[f.path]).length;
  }

  function nextUnreviewedStepId(fromId) {
    const idx = DATA.steps.findIndex((s) => s.id === fromId);
    for (let i = 1; i <= DATA.steps.length; i++) {
      const cand = DATA.steps[(idx + i) % DATA.steps.length];
      if ((state.stepStatus[cand.id] || "unreviewed") === "unreviewed") return cand.id;
    }
    return null;
  }

  function filteredFiles(step) {
    const mode = state.stepFilters[step.id] || "all";
    const q = state.fileSearch.trim().toLowerCase();
    return step.files.filter((f) => {
      if (mode === "focus" && !["config", "prod"].includes(f.role)) return false;
      if (mode === "docs" && f.role !== "docs") return false;
      if (mode === "test" && f.role !== "test") return false;
      if (state.unviewedOnly && state.viewedFiles[f.path]) return false;
      if (q && !f.path.toLowerCase().includes(q)) return false;
      return true;
    });
  }

  function renderDiffHtml(lines) {
    return lines
      .map((line) => {
        const cls = line.startsWith("+") ? "da" : line.startsWith("-") ? "dd" : line.startsWith("@@") ? "dh" : "";
        return '<span class="' + cls + '">' + esc(line || " ") + "</span>";
      })
      .join("");
  }

  function renderVerifCard(v) {
    const st = state.checkStatus[v.id] || "todo";
    const tierBadge =
      v.tier === "must-run" ? '<span class="badge b-warn">MUST RUN</span>'
      : v.tier === "agent-verified" ? '<span class="badge b-ok">VERIFIED</span>'
      : v.tier === "spot-check" ? '<span class="badge b-muted">OPTIONAL</span>'
      : '<span class="badge b-info">AFTER ACTION</span>';
    const segs = ["todo", "pass", "fail", "skip"]
      .map((opt) =>
        '<button type="button" class="seg-btn' + (st === opt ? " active-" + opt : "") +
        '" data-check-id="' + esc(v.id) + '" data-check-status="' + opt + '">' + opt.toUpperCase() + "</button>"
      ).join("");
    const obsHtml = v.observed
      ? '<div class="observed-box">Observed (' + esc(v.who) + "): " + esc(v.observed) + "</div>"
      : "";
    return (
      '<div class="verif-card tier-' + esc(v.tier) + " status-" + esc(st) + '">' +
      '<div class="verif-head"><div class="verif-title">' + tierBadge + "<span>" + esc(v.title) +
      '</span><span class="small muted">(' + esc(v.who) + ')</span></div><div class="seg-group">' + segs + "</div></div>" +
      '<div class="small muted">' + esc(v.why) + "</div>" +
      '<div class="cmd-box"><pre>' + esc(v.command) + '</pre><button type="button" class="btn btn-sm" data-copy="' + esc(v.command) + '">Copy</button></div>' +
      '<div class="small"><b>Expected:</b> ' + esc(v.expected) + "</div>" + obsHtml +
      '<input type="text" class="note-input" placeholder="Optional note for this check..." data-check-note="' + esc(v.id) +
      '" value="' + esc(state.checkNotes[v.id] || "") + '"></div>'
    );
  }

  function renderFileCard(f) {
    const seen = Boolean(state.viewedFiles[f.path]);
    const roleLabel = f.role.toUpperCase();
    const supBadge = f.superseded ? ' <span class="badge b-muted">SUPERSEDED</span>' : "";
    const stateTag = f.state === "changed" ? "" : f.state + " ";
    return (
      '<details class="file-item' + (seen ? " seen" : "") + '" data-file-path="' + esc(f.path) + '"><summary>' +
      '<input type="checkbox" data-viewed-file="' + esc(f.path) + '" aria-label="Mark ' + esc(f.path) + ' viewed"' + (seen ? " checked" : "") + ">" +
      '<span class="role-tag role-' + esc(f.role) + '">' + esc(roleLabel) + "</span>" +
      '<code class="file-path">' + esc(f.path) + "</code>" + supBadge +
      '<span class="small muted">' + esc(stateTag) + '<span class="add">+' + f.add + '</span> <span class="del">-' + f.del + "</span></span>" +
      '<button type="button" class="btn btn-sm" data-copy="' + esc(f.diffCmd) + '">Copy diff</button></summary>' +
      '<div class="diff-slot" data-diff-slot="' + esc(f.path) + '"></div></details>'
    );
  }

  function renderRail() {
    const r = computeReadiness();
    const readinessClass = r.anyFailed > 0 || r.stepsFlagged > 0 ? "failing" : r.blockers === 0 ? "ready" : "blocked";
    const badgeHtml =
      r.anyFailed > 0 ? '<span class="badge b-bad">' + r.anyFailed + " FAILED</span>"
      : r.stepsFlagged > 0 ? '<span class="badge b-bad">' + r.stepsFlagged + " FLAGGED</span>"
      : r.blockers === 0 ? '<span class="badge b-ok">READY</span>'
      : '<span class="badge b-warn">' + r.blockers + " LEFT</span>";

    const tabs = [
      { id: "walkthrough", label: "Walkthrough", count: r.stepsApproved + "/" + r.totalSteps, alert: false },
      { id: "verifications", label: "Verifications", count: r.mustLeft > 0 ? r.mustLeft + " must-run" : "All clear", alert: r.mustLeft > 0 },
    ];
    if (HAS_FINDINGS) {
      const fCount = r.rulingsRevisit + r.deferredFixes;
      tabs.push({ id: "findings", label: "Findings & Rulings", count: fCount > 0 ? fCount + " flagged" : DATA.rulings.length + " rulings", alert: fCount > 0 });
    }
    if (HAS_FOLLOWUP) {
      tabs.push({ id: "followup", label: "After Action", count: String((DATA.followUp.steps || []).length), alert: false });
    }
    tabs.push({ id: "summary", label: "Export Summary", count: "MD", alert: false });

    const tabsHtml = tabs.map((t) =>
      '<button type="button" class="nav-btn' + (state.activeView === t.id ? " active" : "") + '" data-view="' + t.id + '">' +
      "<span>" + esc(t.label) + '</span><span class="nav-count' + (t.alert ? " alert" : "") + '">' + esc(t.count) + "</span></button>"
    ).join("");

    const stepsHtml = DATA.steps.map((s) => {
      const st = state.stepStatus[s.id] || "unreviewed";
      const tag = st === "approved" ? "OK" : st === "flagged" ? "FLAG" : "TODO";
      return (
        '<button type="button" class="step-item' + (state.activeView === "walkthrough" && state.activeStepId === s.id ? " active" : "") +
        '" data-select-step="' + esc(s.id) + '"><span class="dot" style="background:' + esc(s.color) + '"></span>' +
        '<div><div class="s-name">' + s.order + ". " + esc(s.shortTitle) + '</div><div class="s-sub">' + stepViewedCount(s) + "/" + s.fileCount + " files viewed</div></div>" +
        '<span class="st-tag st-' + st + '">' + tag + "</span></button>"
      );
    }).join("");

    const resetHtml = state.resetArmed
      ? '<span style="display:flex;gap:4px"><button type="button" class="btn btn-sm btn-bad" id="confirm-reset">Confirm</button><button type="button" class="btn btn-sm" id="cancel-reset">Cancel</button></span>'
      : '<button type="button" class="btn btn-sm" id="arm-reset">Reset</button>';

    const metaSub = DATA.meta.commitCount > 0
      ? DATA.meta.targetLabel + " (" + DATA.meta.commitCount + " commits, " + DATA.meta.filesChanged + " files)"
      : DATA.meta.targetLabel + " (" + DATA.meta.filesChanged + " files)";

    document.getElementById("rail").innerHTML =
      '<div class="brand"><h1>' + esc(DATA.meta.title) + '</h1><div class="meta">' + esc(DATA.meta.repoName + " | " + metaSub) + "</div></div>" +
      '<div class="readiness ' + readinessClass + '"><div class="readiness-head"><span class="readiness-title">Review readiness</span>' + badgeHtml +
      '</div><div class="readiness-stats"><div><b>' + r.stepsApproved + "/" + r.totalSteps + "</b><span>Steps</span></div><div><b>" +
      r.mustCleared + "/" + r.mustTotal + "</b><span>Must-run</span></div><div><b>" + (r.rulingsRevisit + r.deferredFixes) + "</b><span>Follow-ups</span></div></div></div>" +
      '<nav class="nav-tabs">' + tabsHtml + '</nav><div class="rail-label">Review steps (' + DATA.steps.length + ')</div><div class="step-list">' + stepsHtml +
      '</div><div class="rail-footer"><div>Regenerate report:</div><div class="rail-cmd"><code>' + esc(DATA.meta.regenerateCmd) +
      '</code><button type="button" class="btn btn-sm" data-copy="' + esc(DATA.meta.regenerateCmd) + '">Copy</button></div>' +
      '<div style="display:flex;justify-content:space-between;align-items:center"><span>' + esc(DATA.meta.generatedAt) + "</span>" + resetHtml + "</div></div>";
  }

  function renderWalkthrough() {
    const s = STEP_MAP[state.activeStepId] || DATA.steps[0];
    const idx = DATA.steps.findIndex((item) => item.id === s.id);
    const st = state.stepStatus[s.id] || "unreviewed";
    const statusBadge =
      st === "approved" ? '<span class="badge b-ok">APPROVED</span>'
      : st === "flagged" ? '<span class="badge b-bad">FLAGGED</span>'
      : '<span class="badge b-muted">TO REVIEW</span>';

    const propBar = '<div class="prop-bar">' + DATA.steps.map((item) =>
      '<div class="prop-seg' + (item.id === s.id ? " active" : "") + '" style="flex:' + Math.max(1, item.fileCount) + ";background:" + esc(item.color) +
      '" title="' + esc(item.order + ". " + item.shortTitle) + '" data-select-step="' + esc(item.id) + '"></div>'
    ).join("") + "</div>";

    const calloutBanner = s.callout
      ? '<div class="banner banner-' + (s.callout.tone === "warn" ? "warn" : "info") + '"><span class="badge ' +
        (s.callout.tone === "warn" ? "b-warn" : "b-info") + '">' + esc(s.callout.label || "NOTE") + "</span> " + esc(s.callout.text) + "</div>"
      : "";
    const historyBanner = s.historyNote
      ? '<div class="banner banner-info"><span class="badge b-info">HISTORY NOTE</span> ' + esc(s.historyNote) + "</div>"
      : "";

    const stepChecks = DATA.verifications.filter((v) => v.stepId === s.id && (v.tier === "must-run" || v.tier === "agent-verified"));
    const mustInStep = stepChecks.filter((v) => v.tier === "must-run");
    const verInStep = stepChecks.filter((v) => v.tier === "agent-verified");
    const checksSection = stepChecks.length
      ? '<div class="card"><h3>Verifications for this step (' + mustInStep.length + " must-run, " + verInStep.length + " verified)</h3>" +
        mustInStep.map(renderVerifCard).join("") +
        (verInStep.length ? '<details style="margin-top:8px"><summary class="small muted" style="cursor:pointer">Show ' + verInStep.length + ' verified checks</summary><div style="margin-top:8px">' + verInStep.map(renderVerifCard).join("") + "</div></details>" : "") +
        "</div>"
      : "";

    const activeFilter = state.stepFilters[s.id] || "all";
    const filterDefs = [];
    if (s.roleCounts.focus > 0) filterDefs.push(["focus", "Prod & Config (" + s.roleCounts.focus + ")"]);
    if (s.roleCounts.docs > 0) filterDefs.push(["docs", "Docs (" + s.roleCounts.docs + ")"]);
    if (s.roleCounts.test > 0) filterDefs.push(["test", "Tests (" + s.roleCounts.test + ")"]);
    filterDefs.push(["all", "All (" + s.roleCounts.all + ")"]);
    const pillsHtml = filterDefs.map(([k, lbl]) =>
      '<button type="button" class="pill-btn' + (activeFilter === k ? " active" : "") + '" data-file-filter="' + k + '">' + esc(lbl) + "</button>"
    ).join("");

    const shown = filteredFiles(s);
    const filesHtml = shown.length ? shown.map(renderFileCard).join("") : '<div class="muted small" style="padding:8px 0">No files match the current filter.</div>';

    const commitsSection = s.commits.length
      ? '<div class="card"><details><summary style="cursor:pointer;font-weight:700">Commits touching this step (' + s.commits.length + ')</summary><div style="margin-top:10px">' +
        s.commits.map((c) =>
          '<div class="commit-row"><div class="commit-main"><div class="commit-left"><code>' + esc(c.hash) + '</code><span class="small muted">' + esc(c.date) +
          "</span><span>" + esc(c.subject) + '</span></div><div style="display:flex;gap:8px;align-items:center"><span class="small"><span class="add">+' + c.insertions +
          '</span> <span class="del">-' + c.deletions + '</span></span><button type="button" class="btn btn-sm" data-copy="' + esc(c.showCmd) + '">Copy git show</button></div></div>' +
          (c.body ? '<details style="margin-top:4px"><summary class="small muted" style="cursor:pointer">Commit body</summary><pre style="margin-top:5px">' + esc(c.body) + "</pre></details>" : "") +
          "</div>"
        ).join("") + "</div></details></div>"
      : "";

    return (
      propBar +
      '<div class="card"><div class="walk-header"><div><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:5px">' +
      '<span class="badge b-muted">Step ' + s.order + " of " + DATA.steps.length + "</span>" + statusBadge + "</div><h2>" + esc(s.title) +
      '</h2><div class="stat-row"><span class="pill">' + stepViewedCount(s) + "/" + s.fileCount + ' files viewed</span><span class="pill"><span class="add">+' +
      s.insertions + '</span> / <span class="del">-' + s.deletions + "</span> net diff</span>" +
      (s.commits.length ? '<span class="pill">' + s.commits.length + " commits</span>" : "") +
      '</div></div><div class="step-controls"><button type="button" class="btn btn-sm" id="btn-prev"' + (idx === 0 ? " disabled" : "") +
      '>Prev</button><button type="button" class="btn btn-sm" id="btn-next"' + (idx === DATA.steps.length - 1 ? " disabled" : "") +
      '>Next</button><button type="button" class="btn btn-primary btn-sm" id="btn-next-unreviewed">Next unreviewed</button></div></div>' +
      '<div class="kbd-hint">Keys: j/k or [/] step, a approve and next, f flag, u next unreviewed</div></div>' +
      calloutBanner + historyBanner +
      '<div class="card"><h3>What changed</h3><p style="margin:0 0 10px">' + esc(s.why) + "</p>" +
      (s.lookFor.length ? '<h3>Look closely at</h3><ul class="checklist">' + s.lookFor.map((t) => "<li>" + esc(t) + "</li>").join("") + "</ul>" : "") + "</div>" +
      checksSection +
      '<div class="card"><div class="files-toolbar"><div><h3 style="margin:0">Net diff files (' + esc(DATA.meta.targetLabel) + ')</h3><div class="small muted">Showing ' +
      shown.length + " of " + s.fileCount + ' files. Click a file to open its diff; check the box when reviewed.</div></div>' +
      '<div style="display:flex;gap:6px;flex-wrap:wrap"><button type="button" class="btn btn-sm" id="btn-expand-files">Expand visible</button><button type="button" class="btn btn-sm" id="btn-collapse-files">Collapse all</button></div></div>' +
      '<div class="files-toolbar"><div class="filter-pills">' + pillsHtml + '</div><div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">' +
      '<label class="small" style="display:inline-flex;align-items:center;gap:5px;cursor:pointer"><input type="checkbox" id="chk-unviewed-only"' + (state.unviewedOnly ? " checked" : "") + '> Unviewed only</label>' +
      '<input type="search" class="filter-input" id="file-search" placeholder="Filter file path..." value="' + esc(state.fileSearch) + '"></div></div><div id="files-list">' + filesHtml + "</div></div>" +
      commitsSection
    );
  }

  function renderVerifications() {
    const mustRun = DATA.verifications.filter((v) => v.tier === "must-run");
    const verified = DATA.verifications.filter((v) => v.tier === "agent-verified");
    const spot = DATA.verifications.filter((v) => v.tier === "spot-check");
    const post = DATA.verifications.filter((v) => v.tier === "post-action");
    const r = computeReadiness();
    const hero = r.mustLeft === 0
      ? '<div class="banner banner-ok"><span class="badge b-ok">ALL CLEAR</span> Every Tier 1 verification is marked PASS or SKIP.</div>'
      : '<div class="banner banner-warn"><span class="badge b-warn">ACTION NEEDED</span> Run the <b>' + r.mustLeft + "</b> remaining Tier 1 check" + (r.mustLeft === 1 ? "" : "s") + " below before proceeding.</div>";
    return (
      '<div class="card"><h2>Verification plan</h2><p class="muted" style="margin:0">Checks are split by who must run them. Statuses sync with Walkthrough cards, Review Readiness, and Export Summary.</p></div>' + hero +
      '<div class="tier-head"><h2>Tier 1: You must run (' + mustRun.length + ')</h2><span class="small muted">Blocks READY</span></div>' +
      (mustRun.length ? mustRun.map(renderVerifCard).join("") : '<div class="card muted small">No human-only checks required.</div>') +
      '<div class="tier-head"><h2>Tier 2: Already verified (' + verified.length + ')</h2><span class="small muted">Rerun optional</span></div>' +
      (verified.length ? verified.map(renderVerifCard).join("") : '<div class="card muted small">No automated checks recorded.</div>') +
      (spot.length ? '<div class="tier-head"><h2>Tier 3: Optional spot checks (' + spot.length + ')</h2></div><details class="card"><summary style="cursor:pointer;font-weight:700">Expand ' + spot.length + ' optional spot checks</summary><div style="margin-top:10px">' + spot.map(renderVerifCard).join("") + "</div></details>" : "") +
      (post.length ? '<div class="tier-head"><h2>Tier 4: After merge or push (' + post.length + ")</h2></div>" + post.map(renderVerifCard).join("") : "")
    );
  }

  function renderFindings() {
    const findingsCard = DATA.findings.length
      ? '<div class="card"><h2>Review findings already fixed (' + DATA.findings.length + ')</h2><div class="tbl-wrap"><table><thead><tr><th>Severity</th><th>Problem</th><th>Found by</th><th>Fix</th></tr></thead><tbody>' +
        DATA.findings.map((f) => '<tr><td><span class="badge ' + (f.severity === "Critical" ? "b-bad" : "b-warn") + '">' + esc(f.severity) + "</span></td><td>" + esc(f.problem) + "</td><td>" + esc(f.foundBy) + "</td><td>" + esc(f.fix) + "</td></tr>").join("") +
        "</tbody></table></div></div>"
      : "";
    const rulingsCard = DATA.rulings.length
      ? '<div class="card"><h2>Rulings to sign off (' + DATA.rulings.length + ')</h2><p class="muted small">Mark any ruling as REVISIT to flag it in Export Summary.</p>' +
        DATA.rulings.map((r) => {
          const ch = state.rulingChoice[r.id] || "pending";
          return '<div class="ruling-card' + (r.contested ? " contested" : "") + (ch === "revisit" ? " revisit" : ch === "accept" ? " accept" : "") +
            '"><div class="ruling-top"><div style="flex:1 1 320px">' + (r.contested ? '<span class="badge b-warn" style="margin-right:6px">CONTESTED</span>' : "") +
            "<b>" + esc(r.decision) + '</b><div class="small muted" style="margin-top:4px"><b>Cost if wrong:</b> ' + esc(r.costIfWrong) + '</div></div><div class="seg-group">' +
            '<button type="button" class="seg-btn' + (ch === "accept" ? " active-pass" : "") + '" data-ruling-id="' + esc(r.id) + '" data-ruling-choice="accept">ACCEPT</button>' +
            '<button type="button" class="seg-btn' + (ch === "revisit" ? " active-fail" : "") + '" data-ruling-id="' + esc(r.id) + '" data-ruling-choice="revisit">REVISIT</button></div></div>' +
            '<input type="text" class="note-input" placeholder="Optional note..." data-ruling-note="' + esc(r.id) + '" value="' + esc(state.rulingNotes[r.id] || "") + '"></div>';
        }).join("") + "</div>"
      : "";
    const deferredCard = DATA.deferred.length
      ? '<div class="card"><h2>Deferred items (' + DATA.deferred.length + ')</h2><p class="muted small">Check any item you want addressed before finalizing.</p>' +
        DATA.deferred.map((d) => {
          const checked = Boolean(state.deferredWantFix[d.id]);
          return '<label class="def-row' + (checked ? " want-fix" : "") + '" style="cursor:pointer"><input type="checkbox" data-deferred-id="' + esc(d.id) + '"' + (checked ? " checked" : "") +
            '><div><div>' + esc(d.text) + '</div><div class="small muted">' + (checked ? "Marked: Address now (included in Export Summary)" : "Check to request fix") + "</div></div></label>";
        }).join("") + "</div>"
      : "";
    return findingsCard + rulingsCard + deferredCard;
  }

  function renderFollowUp() {
    const f = DATA.followUp || {};
    const stepsHtml = (f.steps || []).map((step, i) => {
      const checked = Boolean(state.followUpDone[step.id]);
      return '<div class="follow-step' + (checked ? " done" : "") + '"><input type="checkbox" data-followup-step="' + esc(step.id) + '"' + (checked ? " checked" : "") +
        '><div style="flex:1"><b>' + (i + 1) + ". " + esc(step.title) + '</b><div class="small muted">' + esc(step.detail || "") + "</div>" +
        (step.command ? '<div class="cmd-box"><pre>' + esc(step.command) + '</pre><button type="button" class="btn btn-sm" data-copy="' + esc(step.command) + '">Copy</button></div>' : "") + "</div></div>";
    }).join("");
    const cleanupHtml = (f.cleanup || []).map((c) =>
      '<div style="margin-bottom:12px"><b>' + esc(c.title) + '</b><div class="small muted">' + esc(c.detail || "") +
      '</div><div class="cmd-box"><pre>' + esc(c.command) + '</pre><button type="button" class="btn btn-sm" data-copy="' + esc(c.command) + '">Copy</button></div></div>'
    ).join("");
    return (
      (stepsHtml ? '<div class="card"><h2>Follow-up checklist</h2>' + stepsHtml + "</div>" : "") +
      (cleanupHtml ? '<div class="card"><h2>Optional cleanup</h2>' + cleanupHtml + "</div>" : "")
    );
  }

  function buildExportMarkdown() {
    const r = computeReadiness();
    const verdict = r.anyFailed > 0 || r.stepsFlagged > 0
      ? "BLOCKED (" + r.anyFailed + " failed, " + r.stepsFlagged + " flagged)"
      : r.blockers === 0 ? "READY" : r.blockers + " blockers left";
    const lines = [
      "# " + DATA.meta.title,
      "",
      "- Repo: `" + DATA.meta.repoName + "` | Target: `" + DATA.meta.targetLabel + "` (" + DATA.meta.filesChanged + " files, +" + DATA.meta.insertions + "/-" + DATA.meta.deletions + ")",
      "- Readiness: **" + verdict + "** (Steps " + r.stepsApproved + "/" + r.totalSteps + ", Must-run " + r.mustCleared + "/" + r.mustTotal + ", Follow-ups " + (r.rulingsRevisit + r.deferredFixes) + ")",
      "",
      "## Review steps",
      "",
    ];
    for (const s of DATA.steps) {
      const st = (state.stepStatus[s.id] || "unreviewed").toUpperCase();
      const note = (state.stepNotes[s.id] || "").trim();
      lines.push("- [" + st + "] " + s.order + ". " + s.shortTitle + " (" + stepViewedCount(s) + "/" + s.fileCount + " files viewed)" + (note ? " -- " + note : ""));
    }
    lines.push("", "## Tier 1 must-run verifications", "");
    for (const v of DATA.verifications.filter((x) => x.tier === "must-run")) {
      const st = (state.checkStatus[v.id] || "todo").toUpperCase();
      const note = (state.checkNotes[v.id] || "").trim();
      lines.push("- [" + st + "] " + v.title + (note ? " (" + note + ")" : ""));
    }
    const failedOther = DATA.verifications.filter((x) => x.tier !== "must-run" && state.checkStatus[x.id] === "fail");
    if (failedOther.length) {
      lines.push("", "## Failed checks (other tiers)", "");
      for (const v of failedOther) lines.push("- [FAIL] " + v.title + ((state.checkNotes[v.id] || "").trim() ? " (" + state.checkNotes[v.id].trim() + ")" : ""));
    }
    const revisit = DATA.rulings.filter((x) => state.rulingChoice[x.id] === "revisit");
    if (revisit.length) {
      lines.push("", "## Rulings to revisit", "");
      for (const x of revisit) lines.push("- " + x.decision + ((state.rulingNotes[x.id] || "").trim() ? " | Note: " + state.rulingNotes[x.id].trim() : ""));
    }
    const wanted = DATA.deferred.filter((x) => state.deferredWantFix[x.id]);
    if (wanted.length) {
      lines.push("", "## Deferred items requested", "");
      for (const d of wanted) lines.push("- " + d.text);
    }
    const flagged = DATA.steps.filter((s) => state.stepStatus[s.id] === "flagged");
    if (flagged.length) {
      lines.push("", "## Flagged steps", "");
      for (const s of flagged) lines.push("- " + s.shortTitle + ": " + ((state.stepNotes[s.id] || "").trim() || "(no note)"));
    }
    return lines.join("\n");
  }

  function renderSummary() {
    const md = buildExportMarkdown();
    return '<div class="card"><div class="walk-header" style="margin-bottom:10px"><div><h2>Export review summary</h2><div class="small muted">Copy and paste back into chat to act on flagged steps, rulings, or fixes.</div></div>' +
      '<button type="button" class="btn btn-primary" data-copy="' + esc(md) + '">Copy Markdown</button></div><pre id="export-md">' + esc(md) + "</pre></div>";
  }

  function renderStickyBar() {
    const bar = document.getElementById("sticky-bar");
    if (state.activeView !== "walkthrough") {
      bar.style.display = "none";
      bar.innerHTML = "";
      return;
    }
    const s = STEP_MAP[state.activeStepId] || DATA.steps[0];
    bar.style.display = "block";
    bar.innerHTML =
      '<div class="sticky-inner"><input type="text" class="sticky-note" id="sticky-step-note" placeholder="Notes for ' + esc(s.shortTitle) +
      ' (auto-saved)..." value="' + esc(state.stepNotes[s.id] || "") + '"><div class="sticky-actions">' +
      '<button type="button" class="btn btn-ok" id="btn-approve-next">Approve &amp; Next</button>' +
      '<button type="button" class="btn btn-bad" id="btn-flag-step">Flag</button>' +
      '<button type="button" class="btn" id="btn-clear-step">Clear</button></div></div>';
  }

  function render(opts = {}) {
    renderRail();
    const main = document.getElementById("main");
    if (state.activeView === "walkthrough") main.innerHTML = renderWalkthrough();
    else if (state.activeView === "verifications") main.innerHTML = renderVerifications();
    else if (state.activeView === "findings" && HAS_FINDINGS) main.innerHTML = renderFindings();
    else if (state.activeView === "followup" && HAS_FOLLOWUP) main.innerHTML = renderFollowUp();
    else main.innerHTML = renderSummary();
    renderStickyBar();
    if (opts.scrollTop) window.scrollTo({ top: 0, behavior: "instant" });
  }

  async function copyText(text, btn) {
    const orig = btn.textContent;
    try { await navigator.clipboard.writeText(text); btn.textContent = "Copied"; }
    catch { btn.textContent = "Copy failed"; }
    setTimeout(() => { if (btn.isConnected) btn.textContent = orig; }, 1500);
  }

  function stepByDelta(delta) {
    const idx = DATA.steps.findIndex((s) => s.id === state.activeStepId);
    const next = idx + delta;
    if (next >= 0 && next < DATA.steps.length) {
      state.activeStepId = DATA.steps[next].id;
      state.fileSearch = "";
      saveState();
      render({ scrollTop: true });
    }
  }

  function approveAndNext() {
    state.stepStatus[state.activeStepId] = "approved";
    const nextId = nextUnreviewedStepId(state.activeStepId);
    if (nextId) { state.activeStepId = nextId; state.fileSearch = ""; }
    saveState();
    render({ scrollTop: true });
  }

  document.addEventListener("toggle", (event) => {
    const det = event.target;
    if (!det || !det.matches || !det.matches("details.file-item") || !det.open) return;
    const slot = det.querySelector("[data-diff-slot]");
    if (!slot || slot.dataset.rendered === "1") return;
    const s = STEP_MAP[state.activeStepId];
    const file = s && s.files.find((f) => f.path === det.dataset.filePath);
    if (!file) return;
    slot.innerHTML = '<pre class="diff-pre">' + renderDiffHtml(file.lines) + "</pre>";
    slot.dataset.rendered = "1";
  }, true);

  document.addEventListener("click", (event) => {
    if (event.target.matches && event.target.matches("input[data-viewed-file]")) {
      event.stopPropagation();
      return;
    }
    const target = event.target.closest("button, [data-select-step]");
    if (!target) return;
    if (target.dataset.copy !== undefined) { event.stopPropagation(); event.preventDefault(); copyText(target.dataset.copy, target); return; }
    if (target.dataset.view) { state.activeView = target.dataset.view; saveState(); render({ scrollTop: true }); return; }
    if (target.dataset.selectStep) { state.activeView = "walkthrough"; state.activeStepId = target.dataset.selectStep; state.fileSearch = ""; saveState(); render({ scrollTop: true }); return; }
    if (target.dataset.fileFilter) { state.stepFilters[state.activeStepId] = target.dataset.fileFilter; saveState(); render(); return; }
    if (target.dataset.checkId && target.dataset.checkStatus) { state.checkStatus[target.dataset.checkId] = target.dataset.checkStatus; saveState(); render(); return; }
    if (target.dataset.rulingId && target.dataset.rulingChoice) {
      const id = target.dataset.rulingId, ch = target.dataset.rulingChoice;
      state.rulingChoice[id] = state.rulingChoice[id] === ch ? "pending" : ch;
      saveState(); render(); return;
    }
    if (target.id === "btn-prev") return stepByDelta(-1);
    if (target.id === "btn-next") return stepByDelta(1);
    if (target.id === "btn-next-unreviewed") {
      const nxt = nextUnreviewedStepId(state.activeStepId);
      if (nxt) { state.activeStepId = nxt; state.fileSearch = ""; saveState(); render({ scrollTop: true }); }
      return;
    }
    if (target.id === "btn-approve-next") return approveAndNext();
    if (target.id === "btn-flag-step") { state.stepStatus[state.activeStepId] = "flagged"; saveState(); render(); return; }
    if (target.id === "btn-clear-step") { state.stepStatus[state.activeStepId] = "unreviewed"; saveState(); render(); return; }
    if (target.id === "btn-expand-files") { document.querySelectorAll("#files-list details.file-item").forEach((d) => { d.open = true; }); return; }
    if (target.id === "btn-collapse-files") { document.querySelectorAll("#files-list details.file-item").forEach((d) => { d.open = false; }); return; }
    if (target.id === "arm-reset") { state.resetArmed = true; renderRail(); return; }
    if (target.id === "cancel-reset") { state.resetArmed = false; renderRail(); return; }
    if (target.id === "confirm-reset") { try { localStorage.removeItem(STORAGE_KEY); } catch {} state = defaultState(); render({ scrollTop: true }); }
  });

  document.addEventListener("change", (event) => {
    const el = event.target;
    if (el.dataset && el.dataset.viewedFile) {
      if (el.checked) state.viewedFiles[el.dataset.viewedFile] = true;
      else delete state.viewedFiles[el.dataset.viewedFile];
      const det = el.closest("details.file-item");
      if (det) { det.classList.toggle("seen", el.checked); if (el.checked) det.open = false; }
      saveState(); renderRail(); if (state.unviewedOnly) render(); return;
    }
    if (el.id === "chk-unviewed-only") { state.unviewedOnly = el.checked; saveState(); render(); return; }
    if (el.dataset && el.dataset.deferredId) { state.deferredWantFix[el.dataset.deferredId] = el.checked; saveState(); render(); return; }
    if (el.dataset && el.dataset.followupStep) { state.followUpDone[el.dataset.followupStep] = el.checked; saveState(); render(); }
  });

  document.addEventListener("input", (event) => {
    const el = event.target;
    if (el.id === "sticky-step-note") { state.stepNotes[state.activeStepId] = el.value; saveState(); return; }
    if (el.dataset && el.dataset.checkNote) { state.checkNotes[el.dataset.checkNote] = el.value; saveState(); return; }
    if (el.dataset && el.dataset.rulingNote) { state.rulingNotes[el.dataset.rulingNote] = el.value; saveState(); return; }
    if (el.id === "file-search") {
      state.fileSearch = el.value; saveState();
      const s = STEP_MAP[state.activeStepId], list = document.getElementById("files-list");
      if (s && list) {
        const shown = filteredFiles(s);
        list.innerHTML = shown.length ? shown.map(renderFileCard).join("") : '<div class="muted small" style="padding:8px 0">No files match the current filter.</div>';
      }
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    const active = document.activeElement;
    if (active && (["INPUT", "TEXTAREA", "SELECT"].includes(active.tagName) || active.isContentEditable)) return;
    if (state.activeView !== "walkthrough") return;
    if (event.key === "j" || event.key === "]") { event.preventDefault(); stepByDelta(1); }
    else if (event.key === "k" || event.key === "[") { event.preventDefault(); stepByDelta(-1); }
    else if (event.key === "a") { event.preventDefault(); approveAndNext(); }
    else if (event.key === "f") { event.preventDefault(); state.stepStatus[state.activeStepId] = "flagged"; saveState(); render(); }
    else if (event.key === "u") {
      event.preventDefault();
      const nxt = nextUnreviewedStepId(state.activeStepId);
      if (nxt) { state.activeStepId = nxt; state.fileSearch = ""; saveState(); render({ scrollTop: true }); }
    }
  });

  render();
})();
