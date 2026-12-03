/* GatorWeed user interface (M2 module M1). Vanilla JavaScript, no frameworks.
 *
 * Talks to the Flask API in docs/api_contract.md (v0.2):
 *   GET  /api/traits, /api/weeds       knowledge the UI renders (questions, options, weed profiles)
 *   POST /api/photos/validate          photo quality -> rules R1-R3, season
 *   POST /api/identify                 checklist answers -> R4-R10 -> R11/R12
 *   POST /api/followup                 one follow-up answer -> re-run the rules
 *   POST /api/reset                    clear the server-side session
 * The UI never decides the species itself: it only renders what the inference engine returns.
 */
(function () {
  "use strict";

  const { icon, TIPS, PLACEHOLDER } = window.GatorIcons;
  const ROLES = ["closeup", "wide"];
  const WHOLE_PATCH = "wide_photo_shows_whole_patch";
  const ALLOWED_EXT = [".jpg", ".jpeg", ".png", ".webp"];
  const MAX_BYTES = 10 * 1024 * 1024;
  const EXTENSION_URL = "https://sfyl.ifas.ufl.edu/find-your-local-office/";

  // Reference photos shown with a follow-up question ("what to look for"): rule -> media (M2 section 2.3).
  const HINTS = {
    leaf_stalk_attachment: { src: "/static/media/hints/leaf_stalk_attachment.jpg",
      caption: "Umbrella-like: the stalk joins the middle of the leaf." },
    underground_parts: { src: "/static/media/hints/underground_parts.jpg",
      caption: "Florida betony tuber: white and segmented, like a rattlesnake rattle." },
    seed_capsules_under_branch: { src: "/static/images/chamberbitter/closeup.jpg",
      caption: "Chamberbitter: tiny round capsules in a row under the branch." },
  };

  // Short names for traits and photo facts, used in the "Why?" panel.
  const FACT_NAMES = {
    leaf_type: "Leaf type", seedhead: "Seedhead", growth_habit: "Growth habit", leaf_edge: "Leaf edge",
    stem_shape: "Stem shape", leaf_arrangement: "Leaf arrangement", leaf_stalk_attachment: "Leaf-stalk attachment",
    site_moisture: "Site moisture", underground_parts: "Underground parts",
    seed_capsules_under_branch: "Seed capsules under branch", season: "Season",
    wide_photo_shows_whole_patch: "Wide photo shows whole patch",
    closeup_present: "Close-up uploaded", closeup_size_ok: "Close-up size OK", closeup_sharp: "Close-up sharp",
    closeup_exposure_ok: "Close-up lighting OK", wide_present: "Wide photo uploaded", wide_size_ok: "Wide size OK",
    wide_sharp: "Wide photo sharp", wide_exposure_ok: "Wide lighting OK",
  };
  const SOURCE_NAMES = {
    user: "Your answers", photo_checker: "Photo checker (OpenCV / Pillow)",
    photo_date: "Photo date (EXIF)", system_clock: "Today's date",
  };

  const state = {
    traits: [], traitById: {}, weeds: [], weedById: {}, credits: {},
    files: { closeup: null, wide: null }, urls: { closeup: null, wide: null },
    validated: false, season: null, answers: {}, last: null,
  };

  // ------------------------------------------------------------------ helpers
  const $ = (sel, el = document) => el.querySelector(sel);
  const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pct = (cf) => `${Math.round((cf || 0) * 100)}%`;
  const cf3 = (cf) => Number(cf || 0).toFixed(2);
  const weedName = (id) => (state.weedById[id] && state.weedById[id].common_name) || id;

  function valueLabel(name, value) {
    if (typeof value === "boolean") return value ? "Yes" : "No";
    const t = state.traitById[name];
    const opt = t && t.allowed_values.find((v) => v.value === value);
    return opt ? opt.label : String(value);
  }

  async function api(path, options = {}) {
    let res;
    try {
      res = await fetch(path, { credentials: "same-origin", ...options });
    } catch (e) {
      throw new Error("Cannot reach the GatorWeed server. Is `python app.py` running?");
    }
    const body = await res.json().catch(() => null);
    if (!res.ok) {
      const msg = body && body.error ? body.error.message : `Request failed (${res.status}).`;
      const err = new Error(msg);
      err.code = body && body.error && body.error.code;
      throw err;
    }
    return body;
  }
  const postJSON = (path, data) =>
    api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });

  function showError(message) {
    const b = $("#banner");
    b.innerHTML = `<span>${esc(message)}</span><button type="button" class="btn small ghost" aria-label="Dismiss">✕</button>`;
    b.hidden = false;
    $("button", b).onclick = () => { b.hidden = true; };
    b.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  const clearError = () => { $("#banner").hidden = true; };

  async function busy(button, label, fn) {
    const old = button.innerHTML;
    button.disabled = true;
    button.innerHTML = `<span class="spinner" aria-hidden="true"></span>${esc(label)}`;
    clearError();
    try { return await fn(); } catch (e) { showError(e.message); } finally {
      button.disabled = false;
      button.innerHTML = old;
    }
  }

  // ------------------------------------------------------------------ audio (Web Speech API, built into the browser)
  const canSpeak = "speechSynthesis" in window;
  function speak(text) {
    if (!canSpeak) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 1;
    window.speechSynthesis.speak(u);
  }
  const speakButton = (text) => canSpeak
    ? `<button type="button" class="btn small ghost speak" data-speak="${esc(text)}" aria-label="Read aloud">🔊 Read aloud</button>`
    : "";

  // ------------------------------------------------------------------ navigation
  function showView(name) {
    $$(".view").forEach((v) => { v.hidden = v.id !== `view-${name}`; });
    $$(".tab").forEach((t) => t.classList.toggle("is-active", t.dataset.view === name));
  }

  function goto(step) {
    ["photos", "traits", "result"].forEach((s) => { $(`#step-${s}`).hidden = s !== step; });
    const order = ["photos", "traits", "result"];
    $$(".stepper li").forEach((li) => {
      const i = order.indexOf(li.dataset.step), cur = order.indexOf(step);
      li.classList.toggle("is-current", i === cur);
      li.classList.toggle("is-done", i < cur);
    });
    if (step === "traits") refreshMyPhotos();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // ------------------------------------------------------------------ option tiles (picture icons)
  function optionTiles(trait, selected, name = trait.id) {
    return trait.allowed_values.map((opt) => `
      <label class="option ${opt.value === "unknown" ? "is-unknown" : ""}">
        <input type="radio" name="${esc(name)}" value="${esc(opt.value)}" ${opt.value === selected ? "checked" : ""}>
        <span class="tile">${icon(trait.id, opt.value)}<span class="tile-label">${esc(opt.label)}</span></span>
      </label>`).join("");
  }

  function hintFigure(traitId) {
    const h = HINTS[traitId];
    if (!h) return "";
    return `<figure class="hint">${imageWithFallback(h.src, h.caption, "")}
      <figcaption><strong>What to look for:</strong> ${esc(h.caption)}
        <span class="credit">${esc(creditFor({ src: h.src, credit: "" }))}</span></figcaption></figure>`;
  }

  function traitCard(trait, extra = "") {
    return `
      <fieldset class="trait-card" data-trait-card="${esc(trait.id)}">
        <legend>${esc(trait.question)}</legend>
        <p class="muted small">${esc(trait.help || "")}${extra}</p>
        ${hintFigure(trait.id)}
        <div class="options" data-trait="${esc(trait.id)}">${optionTiles(trait, state.answers[trait.id])}</div>
      </fieldset>`;
  }

  function seasonExtra() {
    if (!state.season) return "";
    const src = state.season.source === "photo_date"
      ? `from your photo's date (${esc(state.season.date)})`
      : `from today's date (${esc(state.season.date)}), because the photos had no date`;
    return ` <span class="auto-tag">Auto-filled ${src}</span>`;
  }

  function renderChecklist() {
    const checklist = state.traits.filter((t) => t.entry === "checklist" && t.id !== WHOLE_PATCH);
    const season = state.traits.filter((t) => t.entry === "auto");
    const followups = state.traits.filter((t) => t.entry === "followup");
    $("#checklist").innerHTML = checklist.map((t) => traitCard(t)).join("") +
      season.map((t) => traitCard(t, seasonExtra())).join("");
    $("#advanced-list").innerHTML = followups.map((t) => traitCard(t)).join("");
    updateProgress();
  }

  function updateProgress() {
    const checklist = state.traits.filter((t) => t.entry === "checklist" && t.id !== WHOLE_PATCH);
    const answered = checklist.filter((t) => state.answers[t.id] && state.answers[t.id] !== "unknown").length;
    $("#trait-progress").textContent = `${answered} of ${checklist.length} picture questions answered`;
  }

  // ------------------------------------------------------------------ step 1: photos
  function setFile(role, file) {
    clearError();
    if (file) {
      const name = file.name.toLowerCase();
      if (!ALLOWED_EXT.some((ext) => name.endsWith(ext))) {
        const heic = name.endsWith(".heic") || name.endsWith(".heif");
        showError(heic
          ? "iPhone HEIC photos are not supported. In Settings › Camera › Formats choose “Most Compatible”, or export the photo as JPEG."
          : "Please choose a JPEG, PNG or WebP photo.");
        return;
      }
      if (file.size > MAX_BYTES) { showError("That photo is larger than 10 MB. Please choose a smaller one."); return; }
    }
    if (state.urls[role]) URL.revokeObjectURL(state.urls[role]);
    state.files[role] = file;
    state.urls[role] = file ? URL.createObjectURL(file) : null;
    const zone = $(`.upload[data-role="${role}"] .dropzone`);
    const img = $(".preview", zone);
    img.hidden = !file;
    if (file) img.src = state.urls[role];
    zone.classList.toggle("has-file", !!file);
    $(`[data-report="${role}"]`).innerHTML = "";
    invalidatePhotos();
  }

  function invalidatePhotos() {
    state.validated = false;
    $("#btn-to-traits").disabled = true;
    $("#photo-requests").innerHTML = "";
  }

  // A small horizontal gauge: green band = accepted range, dot = measured value (clamped to the scale).
  function meter(value, { min = null, max = null, scaleMax, unit = "", text = null }) {
    const clamp = (v) => Math.max(0, Math.min(100, (v / scaleMax) * 100));
    const ok = (min === null || value >= min) && (max === null || value <= max);
    const band = `left:${clamp(min ?? 0)}%;width:${clamp(max ?? scaleMax) - clamp(min ?? 0)}%`;
    return `<span class="meter ${ok ? "ok" : "bad"}" aria-hidden="true">
        <span class="meter-band" style="${band}"></span><span class="meter-dot" style="left:${clamp(value)}%"></span>
      </span><span class="meter-val">${esc(text ?? value)}${unit}</span>`;
  }

  function photoReport(role, p) {
    if (!p || !p.present) return `<p class="report-missing">No ${role === "closeup" ? "close-up" : "wide"} photo uploaded.</p>`;
    const m = p.metrics || {};
    // M2: only the close-up's size/sharpness feed R1; the wide photo's are shown as advice (milestone2_spec.md section 7).
    const advisory = role === "wide";
    const row = (ok, label, detail, adv = false) => `
      <li class="${ok ? "pass" : adv ? "warn" : "fail"}">
        <span class="mark" aria-hidden="true">${ok ? "✓" : adv ? "!" : "✕"}</span>
        <span class="what">${label}${adv && !ok ? ' <em class="small">(advice only)</em>' : ""}</span>
        <span class="detail">${detail}</span>
      </li>`;
    if (!p.checks.format) {
      return `<ul class="checks">${row(false, "Readable image", "")}</ul>
        <p class="msg">${esc((p.messages || []).join(" "))}</p>`;
    }
    return `
      <ul class="checks">
        ${row(true, "Readable image", `${esc(m.width)} × ${esc(m.height)} px`)}
        ${row(p.checks.size, "Size", meter(m.short_side, { min: 640, scaleMax: 2000, unit: " px" }) +
          '<span class="small muted"> short side, need ≥ 640</span>', advisory)}
        ${row(p.checks.sharpness, "Sharpness", meter(m.laplacian_variance, { min: 100, scaleMax: 400, text: m.laplacian_variance }) +
          '<span class="small muted"> Laplacian variance, need ≥ 100</span>', advisory)}
        ${row(p.checks.brightness, "Lighting", meter(m.mean_brightness, { min: 40, max: 220, scaleMax: 255 }) +
          '<span class="small muted"> mean brightness, need 40–220</span>')}
      </ul>
      ${p.date_taken ? `<p class="small muted">📅 Taken ${esc(p.date_taken)} (from EXIF)</p>` : '<p class="small muted">📅 No date stored in this photo</p>'}
      ${(p.messages || []).length ? `<p class="msg">${esc(p.messages.join(" "))}</p>` : ""}`;
  }

  function requestCards(requests) {
    if (!requests || !requests.length) return "";
    const target = { closeup: "Close-up", wide: "Wide photo", both: "Both photos" };
    return `<h3 class="req-title">GatorWeed needs a better photo before it can use the rules</h3>` +
      requests.map((r) => `
        <article class="request">
          <div class="tip-art">${TIPS[r.rule_id] || ""}</div>
          <div>
            <p><span class="badge rule">${esc(r.rule_id)}</span> <span class="badge">${esc(target[r.target] || r.target)}</span></p>
            <p class="request-msg">${esc(r.message.replace(/^Request a new close-up: /, "").replace(/^"|"$/g, ""))}</p>
            ${speakButton(r.message)}
          </div>
        </article>`).join("");
  }

  async function checkPhotos() {
    const patch = $('input[name="wide_photo_shows_whole_patch"]:checked');
    if (!patch) {
      showError("Please answer “Does the wide photo show the whole patch?” first.");
      $("#whole-patch").classList.add("needs-answer");
      return;
    }
    const fd = new FormData();
    ROLES.forEach((role) => { if (state.files[role]) fd.append(role, state.files[role]); });
    fd.append(WHOLE_PATCH, patch.value);
    state.answers[WHOLE_PATCH] = patch.value;

    const res = await api("/api/photos/validate", { method: "POST", body: fd });
    ROLES.forEach((role) => { $(`[data-report="${role}"]`).innerHTML = photoReport(role, res.photos[role]); });
    $("#photo-requests").innerHTML = requestCards(res.photo_requests) ||
      `<p class="all-good">✓ Both photos passed the quality checks (R1–R3 did not fire).</p>`;

    state.season = res.season;
    if (res.season && res.season.value) state.answers.season = res.season.value;
    const note = $("#season-note");
    note.hidden = false;
    note.innerHTML = `${icon("season", res.season.value)}<span>Season: <strong>${esc(valueLabel("season", res.season.value))}</strong>
      ${res.season.source === "photo_date" ? `from the photo date ${esc(res.season.date)}` : `from today's date ${esc(res.season.date)} (no photo date found)`}.
      You can change it in step 2.</span>`;

    state.validated = res.photos_valid;
    $("#btn-to-traits").disabled = !res.photos_valid;
    renderChecklist();
    if (res.photos_valid) $("#btn-to-traits").focus();
  }

  // ------------------------------------------------------------------ step 2 -> 3: identification
  function refreshMyPhotos() {
    ROLES.forEach((role) => {
      const img = $(`img[data-mine="${role}"]`);
      img.closest("figure").hidden = !state.urls[role];
      if (state.urls[role]) img.src = state.urls[role];
    });
  }

  async function identify() {
    const traits = {};
    state.traits.forEach((t) => {
      if (state.answers[t.id] !== undefined && state.answers[t.id] !== null) traits[t.id] = state.answers[t.id];
    });
    // Send the season only when the user changed the auto-filled value, so the "Why?" panel keeps showing
    // that it came from the photo date / clock rather than from the user.
    if (state.season && traits.season === state.season.value) delete traits.season;
    renderOutcome(await postJSON("/api/identify", { traits }));
  }

  async function answerFollowup(trait, value) {
    state.answers[trait] = value;
    renderChecklist();
    renderOutcome(await postJSON("/api/followup", { trait, value }));
  }

  // ------------------------------------------------------------------ result rendering
  function candidatesChart(candidates, decision) {
    if (!candidates || !candidates.length) return "";
    const threshold = (decision && decision.threshold) || 0.6;
    const sorted = [...candidates].sort((a, b) => b.certainty - a.certainty);
    return `
      <section class="card">
        <h3>Certainty for each weed</h3>
        <div class="bars" role="list">
          ${sorted.map((c) => `
            <div class="bar-row" role="listitem">
              <span class="bar-name">${esc(c.common_name)}</span>
              <span class="bar-track"><span class="bar-fill ${c.certainty >= threshold ? "hit" : ""}" style="width:${pct(c.certainty)}"></span>
                <span class="bar-threshold" style="left:${pct(threshold)}" title="Threshold ${threshold}"></span></span>
              <span class="bar-val">CF ${cf3(c.certainty)}</span>
            </div>`).join("")}
        </div>
        <p class="small muted">The dashed line is the 0.60 threshold from rule R12. CF = certainty factor (0 to 1).</p>
      </section>`;
  }

  function evidenceChips(evidence) {
    return Object.entries(evidence || {}).map(([k, v]) => {
      const pic = state.traitById[k] ? `<span class="chip-icon">${icon(k, v)}</span>` : "";
      return `<span class="chip">${pic}${esc(FACT_NAMES[k] || k)}: <strong>${esc(valueLabel(k, v))}</strong></span>`;
    }).join(" ");
  }

  function whyPanel(ex, open) {
    if (!ex) return "";
    const fired = ex.fired_rules || [];
    const d = ex.decision || {};
    const bySource = {};
    (ex.facts || []).forEach((f) => { (bySource[f.source] = bySource[f.source] || []).push(f); });
    const decisionBox = d.threshold !== undefined ? `
      <div class="decision">
        <div><span class="badge rule">${esc(ex.decision_rule)}</span> ${esc(d.reason)}</div>
        <div class="decision-meters">
          <div><span class="dm-label">Top CF</span> ${meter(d.top_certainty, { min: d.threshold, scaleMax: 1, text: cf3(d.top_certainty) })} <span class="small muted">needs ≥ ${d.threshold.toFixed(2)}</span></div>
          <div><span class="dm-label">Lead</span> ${meter(d.lead, { min: d.min_lead, scaleMax: 1, text: cf3(d.lead) })} <span class="small muted">needs ≥ ${d.min_lead.toFixed(2)}</span></div>
        </div>
      </div>` : "";
    return `
      <details class="card why" ${open ? "open" : ""}>
        <summary><strong>Why?</strong> How GatorWeed reached this answer</summary>
        <p>${esc(ex.summary)}</p>
        <h4>Reasoning, step by step</h4>
        <ol class="steps">${(ex.steps || []).map((s) => `<li>${esc(s)}</li>`).join("")}</ol>
        ${fired.length ? `
          <h4>Rules that fired</h4>
          <div class="table-wrap"><table class="rules">
            <thead><tr><th>Rule</th><th>IF (evidence)</th><th>THEN</th><th>CF</th><th>Combined CF</th></tr></thead>
            <tbody>${fired.map((r) => `
              <tr>
                <td><span class="badge rule">${esc(r.rule_id)}</span></td>
                <td><div class="small">${esc(r.description)}</div>${evidenceChips(r.evidence)}</td>
                <td>${r.conclusion ? esc(weedName(r.conclusion)) : esc(r.action || "")}</td>
                <td>${r.cf !== undefined ? cf3(r.cf) : "–"}</td>
                <td>${r.cf_after !== undefined ? `${cf3(r.cf_before)} → <strong>${cf3(r.cf_after)}</strong>` : "–"}</td>
              </tr>`).join("")}</tbody>
          </table></div>
          <p class="small muted">Two rules for the same weed combine as CF = CF1 + CF2 × (1 − CF1).</p>` : ""}
        ${decisionBox}
        <h4>Facts in working memory</h4>
        <div class="facts">
          ${Object.entries(bySource).map(([src, facts]) => `
            <div class="fact-group"><h5>${esc(SOURCE_NAMES[src] || src)}</h5>
              ${facts.map((f) => `<span class="chip">${state.traitById[f.name] ? `<span class="chip-icon">${icon(f.name, f.value)}</span>` : ""}${esc(FACT_NAMES[f.name] || f.name)}: <strong>${esc(valueLabel(f.name, f.value))}</strong></span>`).join(" ")}
            </div>`).join("")}
        </div>
        ${(ex.unknown_traits || []).length ? `
          <h4>Left as Unknown (never counted against any weed)</h4>
          <p>${ex.unknown_traits.map((t) => `<span class="chip muted-chip">${esc(FACT_NAMES[t] || t)}</span>`).join(" ")}</p>` : ""}
      </details>`;
  }

  function imageWithFallback(src, alt, credit) {
    return `<img src="${esc(src)}" alt="${esc(alt)}" loading="lazy" data-fallback>
      ${credit ? `<figcaption class="credit">${esc(credit)}</figcaption>` : ""}`;
  }

  function creditFor(img) {
    if (img.credit) return img.credit;
    const key = img.src.replace(/^\/static\/(images\/)?/, "");   // "dollarweed/closeup.jpg" or "media/hints/x.jpg"
    return state.credits[key] || "";
  }

  function comparison(ref) {
    const refImgs = (ref && ref.images) || [];
    const pair = (role, label, refImg) => `
      <div class="compare-row">
        <figure class="mine">${state.urls[role]
          ? `<img src="${state.urls[role]}" alt="Your ${label} photo">`
          : PLACEHOLDER}<figcaption>Your ${label}</figcaption></figure>
        <span class="vs" aria-hidden="true">vs</span>
        <figure class="ref">${refImg ? imageWithFallback(refImg.src, refImg.alt, creditFor(refImg)) : PLACEHOLDER}
          <figcaption>Reference ${label}</figcaption></figure>
      </div>`;
    return `<section class="card"><h3>Compare with reference photos</h3>
      ${pair("closeup", "close-up", refImgs[0])}${pair("wide", "wide", refImgs[1])}</section>`;
  }

  function actionsRow() {
    return `<div class="actions">
      <button class="btn" type="button" data-goto="traits">← Change my answers</button>
      <button class="btn" type="button" data-goto="photos">Retake photos</button>
      <button class="btn ghost" type="button" data-action="reset">Start over</button>
    </div>`;
  }

  function renderOutcome(r) {
    state.last = r;
    const out = $("#step-result");
    const ex = r.explanation;
    let html = "";

    if (r.status === "needs_followup") {
      const f = r.followup;
      const trait = state.traitById[f.trait] || { id: f.trait, allowed_values: f.allowed_values };
      const dots = Array.from({ length: r.max_followups }, (_, i) =>
        `<span class="dot ${i < r.followups_used ? "used" : i === r.followups_used ? "current" : ""}"></span>`).join("");
      html += `
        <section class="card followup">
          <div class="followup-head">
            <h2>One more question</h2>
            <span class="dots" title="Follow-up ${r.followups_used + 1} of ${r.max_followups}">${dots}
              <span class="small muted">Follow-up ${r.followups_used + 1} of ${r.max_followups}</span></span>
          </div>
          <p class="reason"><span class="badge rule">R11</span> ${esc(ex.decision.reason || "")}
            Answering could complete <span class="badge rule">${esc(f.target_rule)}</span> for <strong>${esc(weedName(f.target_weed))}</strong>.</p>
          <fieldset class="trait-card">
            <legend>${esc(f.question)}</legend>
            <p class="muted small">${esc(f.help || "")}</p>
            ${hintFigure(f.trait)}
            <div class="options" data-followup="${esc(f.trait)}">${optionTiles({ ...trait, allowed_values: f.allowed_values }, null, "followup")}</div>
          </fieldset>
          <div class="actions">
            ${speakButton(`${f.question} ${f.help || ""}`)}
            <button class="btn primary" type="button" data-action="answer" data-trait="${esc(f.trait)}" disabled>Submit answer</button>
          </div>
        </section>`;
      html += candidatesChart(r.candidates, ex.decision) + whyPanel(ex, false) + actionsRow();
    } else if (r.status === "identified") {
      const res = r.result, ref = r.reference || {};
      const ruleIds = (ex.fired_rules || []).map((x) => x.rule_id);
      const spoken = `${res.common_name}, ${res.scientific_name}. Certainty ${cf3(res.certainty)}. ` +
        `Rules ${ruleIds.join(" and ")} fired. Key traits: ${ref.key_traits || ""}.`;
      html += `
        <section class="card result identified">
          <p class="eyebrow">Identified · rule <span class="badge rule">R12</span></p>
          <h2>${esc(res.common_name)} <em class="sci">${esc(res.scientific_name)}</em></h2>
          <div class="certainty">
            <span>Certainty factor</span>
            ${meter(res.certainty, { min: ex.decision.threshold, scaleMax: 1, text: cf3(res.certainty) })}
            <span class="small muted">threshold ${ex.decision.threshold.toFixed(2)}</span>
          </div>
          <p>Supported by ${ruleIds.map((id) => `<span class="badge rule">${esc(id)}</span>`).join(" ")}.
             ${esc(ex.summary)}</p>
          <dl class="profile">
            <dt>Type / season</dt><dd>${esc(ref.type_season)}</dd>
            <dt>Key traits</dt><dd>${esc(ref.key_traits)}</dd>
            <dt>Growth habit</dt><dd>${esc(ref.growth_habit)}</dd>
          </dl>
          <div class="actions">${speakButton(spoken)}</div>
          <p class="small muted">Rule weights are provisional team values from Milestone 2, not expert-validated.
            For treatment advice, contact <a href="${EXTENSION_URL}" target="_blank" rel="noopener">UF/IFAS Extension</a>.</p>
        </section>`;
      html += comparison(ref) + candidatesChart(r.candidates, ex.decision) + whyPanel(ex, true) + actionsRow();
    } else if (r.status === "unable_to_identify") {
      const spoken = "Unable to identify from the available evidence. Please contact UF/IFAS Extension.";
      html += `
        <section class="card result unable">
          <p class="eyebrow">Not identified · rule <span class="badge rule">R11</span></p>
          <h2>Unable to identify from the available evidence</h2>
          <p>${esc(ex.summary)}</p>
          <p>GatorWeed only answers when one weed reaches certainty 0.60 and leads the next by 0.15, so it would rather
             say “not sure” than guess. You can:</p>
          <ul>
            <li>go back and answer more of the picture questions instead of <em>Unknown</em>,</li>
            <li>check the <a href="#" data-view-link="library">Weed guide</a> to compare with the reference photos, or</li>
            <li>ask your local <a href="${EXTENSION_URL}" target="_blank" rel="noopener">UF/IFAS Extension office</a>
                (they can identify a sample in person).</li>
          </ul>
          <div class="actions">${speakButton(spoken)}</div>
        </section>`;
      html += candidatesChart(r.candidates, ex.decision) + whyPanel(ex, true) + actionsRow();
    } else if (r.status === "photo_retake") {
      html += `
        <section class="card result retake">
          <p class="eyebrow">Photos need attention · rules R1–R3</p>
          <h2>Please retake a photo first</h2>
          <p>The photo rules fired, so the identification rules did not run.</p>
          <div class="requests">${requestCards(r.photo_requests)}</div>
          <div class="actions"><button class="btn primary" type="button" data-goto="photos">← Back to photos</button></div>
        </section>` + whyPanel(ex, false);
    } else {
      html = `<section class="card"><p>Unexpected response status: ${esc(r.status)}</p></section>`;
    }

    out.innerHTML = html;
    goto("result");
  }

  // ------------------------------------------------------------------ weed guide
  function renderLibrary() {
    $("#library").innerHTML = state.weeds.map((w) => `
      <article class="card weed">
        <header>
          <h3>${esc(w.common_name)}</h3>
          <p class="sci">${esc(w.scientific_name)}</p>
        </header>
        <div class="weed-imgs">
          ${(w.images || []).map((img) => `<figure>${imageWithFallback(img.src, img.alt, creditFor(img))}</figure>`).join("")}
        </div>
        <dl class="profile">
          <dt>Type / season</dt><dd>${esc(w.type_season)}</dd>
          <dt>Key traits</dt><dd>${esc(w.key_traits)}</dd>
          <dt>Growth habit</dt><dd>${esc(w.growth_habit)}</dd>
          <dt>Rules</dt><dd>${(w.rules || []).map((id) => `<span class="badge rule">${esc(id)}</span>`).join(" ")}</dd>
        </dl>
      </article>`).join("");
  }

  // Swap any missing reference image for the placeholder illustration (api_contract.md section 3.6).
  document.addEventListener("error", (e) => {
    const img = e.target;
    if (img.tagName === "IMG" && img.hasAttribute("data-fallback")) {
      const holder = document.createElement("span");
      holder.className = "placeholder";
      holder.innerHTML = PLACEHOLDER;
      img.replaceWith(holder);
    }
  }, true);

  // ------------------------------------------------------------------ reset
  async function resetAll() {
    if (canSpeak) window.speechSynthesis.cancel();
    await api("/api/reset", { method: "POST" }).catch(() => {});
    ROLES.forEach((role) => {
      if (state.urls[role]) URL.revokeObjectURL(state.urls[role]);
      state.files[role] = null; state.urls[role] = null;
      const zone = $(`.upload[data-role="${role}"] .dropzone`);
      zone.classList.remove("has-file");
      $(".preview", zone).hidden = true;
      $("input", zone).value = "";
      $(`[data-report="${role}"]`).innerHTML = "";
    });
    state.answers = {};
    state.traits.forEach((t) => { if (t.allow_unknown) state.answers[t.id] = "unknown"; });
    state.season = null; state.last = null;
    $("#season-note").hidden = true;
    $("#whole-patch .options").innerHTML = optionTiles(state.traitById[WHOLE_PATCH], null);
    $("#step-result").innerHTML = "";
    invalidatePhotos();
    renderChecklist();
    clearError();
    showView("identify");
    goto("photos");
  }

  // ------------------------------------------------------------------ events
  function bindEvents() {
    $$(".tab").forEach((t) => t.addEventListener("click", () => showView(t.dataset.view)));

    $$(".dropzone").forEach((zone) => {
      const input = $("input", zone), role = input.dataset.role;
      input.addEventListener("change", () => setFile(role, input.files[0] || null));
      zone.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } });
      ["dragenter", "dragover"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add("drag"); }));
      ["dragleave", "drop"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.remove("drag"); }));
      zone.addEventListener("drop", (e) => { if (e.dataTransfer.files[0]) setFile(role, e.dataTransfer.files[0]); });
    });

    $("#btn-check").addEventListener("click", (e) => busy(e.currentTarget, "Checking photos…", checkPhotos));
    $("#btn-to-traits").addEventListener("click", () => goto("traits"));
    $("#btn-identify").addEventListener("click", (e) => busy(e.currentTarget, "Running the rules…", identify));
    $("#btn-reset").addEventListener("click", resetAll);

    // Delegated handlers for content rendered later.
    document.addEventListener("change", (e) => {
      const input = e.target;
      if (input.type !== "radio") return;
      if (input.name === WHOLE_PATCH) {
        state.answers[WHOLE_PATCH] = input.value;
        $("#whole-patch").classList.remove("needs-answer");
        invalidatePhotos();
      } else if (input.name === "followup") {
        const btn = $('[data-action="answer"]');
        if (btn) btn.disabled = false;
      } else if (state.traitById[input.name]) {
        state.answers[input.name] = input.value;
        updateProgress();
      }
    });

    document.addEventListener("click", (e) => {
      const el = e.target.closest("[data-goto], [data-action], [data-speak], [data-view-link]");
      if (!el) return;
      if (el.dataset.goto) { goto(el.dataset.goto); return; }
      if (el.dataset.viewLink) { e.preventDefault(); showView(el.dataset.viewLink); return; }
      if (el.dataset.speak) { speak(el.dataset.speak); return; }
      if (el.dataset.action === "reset") { resetAll(); return; }
      if (el.dataset.action === "answer") {
        const chosen = $('input[name="followup"]:checked');
        if (chosen) busy(el, "Re-running the rules…", () => answerFollowup(el.dataset.trait, chosen.value));
      }
    });
  }

  // ------------------------------------------------------------------ start
  async function init() {
    bindEvents();
    try {
      const [traits, weeds] = await Promise.all([api("/api/traits"), api("/api/weeds")]);
      state.traits = traits.traits;
      state.traits.forEach((t) => { state.traitById[t.id] = t; });
      state.weeds = weeds.weeds;
      state.weeds.forEach((w) => { state.weedById[w.id] = w; });
      state.credits = await fetch("/static/images/credits.json").then((r) => (r.ok ? r.json() : {})).catch(() => ({}));
      $("#whole-patch-help").textContent = state.traitById[WHOLE_PATCH].help || "";
      renderLibrary();
      await resetAll();       // every page load starts a fresh server session
    } catch (e) {
      showError(e.message);
    }
  }

  init();
})();
