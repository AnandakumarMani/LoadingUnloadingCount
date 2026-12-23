const state = {
  user: null,
  language: "en",
  jobId: "D-104",
  summary: null,
  events: [],
  jobs: [],
  health: null,
  coverage: [],
  audit: [],
  selectedEvent: null,
  filters: { direction: "", state: "pending", date: "", reason: "", camera_id: "", shift: "", flagged: "" },
  answer: null,
  reportView: null,
  nextCursor: null,
  eventsTotal: 0,
  staleReport: false,
  zones: null,
  users: [],
  snapshot: null,
};

const copy = {
  en: {
    signIn: "Sign in",
    username: "Username",
    password: "Password",
    loaded: "Loaded",
    returned: "Returned",
    net: "Net / order",
    pending: "Pending",
    review: "Review movements",
    ask: "Ask about this dispatch",
    send: "Ask",
    importTitle: "Import recorded footage",
    importHelp: "Replay stays isolated from live dispatch totals.",
    exportCsv: "Export CSV",
    logout: "Sign out",
    illustrative: "Illustrative handbook example. Not a live camera count.",
  },
  ta: {
    signIn: "உள்நுழைக",
    username: "பயனர் பெயர்",
    password: "கடவுச்சொல்",
    loaded: "ஏற்றியவை",
    returned: "திரும்பியவை",
    net: "நிகர / ஆணை",
    pending: "நிலுவை",
    review: "இயக்கங்களை மதிப்பாய்வு செய்க",
    ask: "இந்த அனுப்பீட்டைப் பற்றி கேளுங்கள்",
    send: "கேள்",
    importTitle: "பதிவு செய்யப்பட்ட காணொளியை இறக்குமதி செய்க",
    importHelp: "மறுஇயக்கம் நேரடி அனுப்பீட்டு மொத்தங்களை மாற்றாது.",
    exportCsv: "CSV ஏற்றுமதி",
    logout: "வெளியேறு",
    illustrative: "கையேட்டின் விளக்க எடுத்துக்காட்டு. நேரடி கேமரா எண்ணிக்கை அல்ல.",
  },
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: "include",
    headers: options.body instanceof FormData ? undefined : { "Content-Type": "application/json" },
    ...options,
  });
  if (response.status === 401) {
    state.user = null;
    render();
    throw new Error("Sign in required");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Request failed");
  }
  return data;
}

function t(key) {
  return copy[state.language][key];
}

async function boot() {
  try {
    state.user = await api("/v1/me");
    await loadJob(state.jobId);
  } catch {
    state.user = null;
  }
  render();
}

async function loadJob(jobId) {
  state.jobId = jobId;
  state.summary = await api(`/v1/dispatches/${jobId}`);
  const params = new URLSearchParams({ job_id: jobId });
  if (state.filters.direction) params.set("direction", state.filters.direction);
  if (state.filters.state) params.set("state", state.filters.state);
  if (state.filters.date) params.set("date", state.filters.date);
  if (state.filters.reason) params.set("reason", state.filters.reason);
  if (state.filters.camera_id) params.set("camera_id", state.filters.camera_id);
  if (state.filters.shift) params.set("shift", state.filters.shift);
  if (state.filters.flagged) params.set("flagged", state.filters.flagged);
  const events = await api(`/v1/events?${params.toString()}`);
  state.events = events.items;
  state.nextCursor = events.next_cursor;
  state.eventsTotal = events.total;
  state.jobs = (await api("/v1/dispatches")).items;
  state.health = await api("/v1/cameras/CAM-03/health");
  state.coverage = (await api(`/v1/dispatches/${jobId}/coverage`)).items;
  if (["supervisor", "admin"].includes(state.user.role)) {
    state.audit = (await api("/v1/audit")).items;
  } else {
    state.audit = [];
  }
  state.zones = await api("/v1/cameras/CAM-03/zones");
  if (state.user.role === "admin") {
    state.users = (await api("/v1/users")).items;
  } else {
    state.users = [];
  }
}

function render() {
  const root = document.getElementById("app");
  if (!state.user) {
    root.innerHTML = `
      <main class="login">
        <form class="login-card stack" id="login-form">
          <div class="brand"><strong>AMIUGO AI</strong><span>Warehouse loading and unloading</span></div>
          <h1>${t("signIn")}</h1>
          <p>Local pilot for one camera, one lane, and a traceable bag count.</p>
          <label>${t("username")}<input name="username" value="supervisor" autocomplete="username" /></label>
          <label>${t("password")}<input name="password" type="password" value="supervisor" autocomplete="current-password" /></label>
          <button type="submit">${t("signIn")}</button>
          <p class="note">Development accounts: viewer, operator, supervisor, admin. Password matches the username.</p>
          <p class="error" id="login-error"></p>
        </form>
      </main>`;
    document.getElementById("login-form").addEventListener("submit", onLogin);
    return;
  }

  const s = state.summary;
  const shortfall =
    s.coverage !== "complete"
      ? "Coverage is incomplete. A final dispatch claim is blocked."
      : s.pending
        ? `Coverage complete · Provisional shortfall of ${s.variance} bags`
        : s.variance
          ? `Difference of ${s.variance} bags`
          : "Coverage complete · Count matches the order";

  root.innerHTML = `
    <div class="shell">
      <header class="topbar">
        <div class="brand">
          <strong>AMIUGO AI</strong>
          <span>Dindigul warehouse · Bay 01 · ${state.user.username} · ${state.user.role}</span>
        </div>
        <div class="top-actions">
          <button class="secondary" id="lang-btn">${state.language === "en" ? "தமிழ்" : "English"}</button>
          <button class="secondary" id="logout-btn">${t("logout")}</button>
        </div>
      </header>
      <main class="layout">
        <section>
          <div class="panel">
            <div class="row" style="justify-content:space-between;align-items:center">
              <h2>${s.job_id} · REV ${s.revision}</h2>
              <span class="muted">${s.isolated ? "Isolated replay" : "Live dispatch"}</span>
            </div>
            ${s.illustrative ? `<p class="note">${t("illustrative")}</p>` : ""}
            <div class="metrics">
              <button class="metric" data-filter-direction="load" data-filter-state="confirmed"><b>${s.loaded}</b><span>${t("loaded")}</span></button>
              <button class="metric" data-filter-direction="unload" data-filter-state="confirmed"><b>${s.unloaded}</b><span>${t("returned")}</span></button>
              <div class="metric"><b>${s.net} / ${s.expected ?? "—"}</b><span>${t("net")}</span></div>
              <button class="metric" data-filter-state="pending"><b>${s.pending}</b><span>${t("pending")}</span></button>
            </div>
            ${
              s.manual_loaded != null
                ? `<p class="note">Manual comparison: AI net ${s.net}, manual net ${s.manual_net}, difference ${s.manual_difference}.</p>`
                : ""
            }
            <div class="banner">${shortfall}</div>
            <p class="note">Job status: ${s.job_status}${s.closed_utc ? ` · close decision ${s.close_decision}` : ""}${s.signed_off ? " · signed off" : ""} · zone ${s.zone_version || "Z-1"}</p>
            ${
              s.manual_tally
                ? `<p class="note">Manual tally ${s.manual_tally.loaded} loaded, ${s.manual_tally.unloaded} returned, ${s.manual_tally.net} net. This is not camera-confirmed.</p>`
                : ""
            }
            ${state.snapshot ? `<p class="note">Snapshot ${state.snapshot.snapshot_id} · revision ${state.snapshot.revision} · net ${state.snapshot.net}${state.snapshot.stale ? " · stale" : ""}</p>` : ""}
            ${
              s.documented_variance != null
                ? `<p class="note">Documented variance ${s.documented_variance}: ${s.variance_reason}. Physical counts were not changed.</p>`
                : ""
            }
            ${state.staleReport ? `<p class="note">This report revision changed. Refresh before comparing totals.</p>` : ""}
            <div class="row">
              <button class="secondary" id="review-btn">${t("review")}</button>
              ${state.user.role === "supervisor" || state.user.role === "admin" ? `<button class="secondary" id="export-btn">${t("exportCsv")}</button>` : ""}
              ${
                !s.isolated && !s.closed_utc && ["operator", "supervisor", "admin"].includes(state.user.role)
                  ? `<button class="secondary" id="close-btn">Close dispatch</button>`
                  : ""
              }
              ${
                s.closed_utc && s.close_decision === "difference" && s.documented_variance == null && ["supervisor", "admin"].includes(state.user.role)
                  ? `<button class="secondary" id="variance-btn">Record variance</button>`
                  : ""
              }
              ${
                s.closed_utc && !s.signed_off && ["supervisor", "admin"].includes(state.user.role)
                  ? `<button id="signoff-btn">Sign off</button>`
                  : ""
              }
              ${
                ["supervisor", "admin"].includes(state.user.role)
                  ? `<button class="secondary" id="snapshot-btn">Save report snapshot</button>`
                  : ""
              }
              ${
                s.isolated && s.run_id && !s.promoted && ["supervisor", "admin"].includes(state.user.role)
                  ? `<button id="promote-btn">Promote reviewed replay</button>`
                  : ""
              }
            </div>
            ${
              ["supervisor", "admin"].includes(state.user.role)
                ? `<form id="tally-form" class="row" style="margin-top:12px">
                    <label>Manual loaded<input name="loaded" type="number" min="0" required /></label>
                    <label>Manual returned<input name="unloaded" type="number" min="0" required /></label>
                    <label>Tally reason<input name="reason" required /></label>
                    <button type="submit">Record manual tally</button>
                  </form>`
                : ""
            }
            <div class="row job-switch">
              ${state.jobs
                .map(
                  (job) =>
                    `<button class="secondary ${job.job_id === state.jobId ? "active" : ""}" data-job="${job.job_id}">${job.job_id}</button>`
                )
                .join("")}
            </div>
          </div>
          <div class="panel" style="margin-top:18px">
            <h2>Movements</h2>
            <div class="row filters">
              <label>Direction
                <select id="filter-direction">
                  <option value="">All</option>
                  <option value="load" ${state.filters.direction === "load" ? "selected" : ""}>Load</option>
                  <option value="unload" ${state.filters.direction === "unload" ? "selected" : ""}>Unload</option>
                </select>
              </label>
              <label>State
                <select id="filter-state">
                  <option value="">All</option>
                  <option value="pending" ${state.filters.state === "pending" ? "selected" : ""}>Pending</option>
                  <option value="confirmed" ${state.filters.state === "confirmed" ? "selected" : ""}>Confirmed</option>
                  <option value="rejected" ${state.filters.state === "rejected" ? "selected" : ""}>Rejected</option>
                </select>
              </label>
              <label>Date
                <input id="filter-date" type="date" value="${state.filters.date}" />
              </label>
              <label>Reason
                <select id="filter-reason">
                  <option value="">All</option>
                  <option value="crossing" ${state.filters.reason === "crossing" ? "selected" : ""}>Crossing</option>
                  <option value="merged_bags" ${state.filters.reason === "merged_bags" ? "selected" : ""}>Merged bags</option>
                  <option value="tracking_gap" ${state.filters.reason === "tracking_gap" ? "selected" : ""}>Tracking gap</option>
                  <option value="unclear_crossing" ${state.filters.reason === "unclear_crossing" ? "selected" : ""}>Unclear crossing</option>
                </select>
              </label>
              <label>Camera
                <select id="filter-camera">
                  <option value="">All</option>
                  <option value="CAM-03" ${state.filters.camera_id === "CAM-03" ? "selected" : ""}>CAM-03</option>
                </select>
              </label>
              <label>Shift
                <select id="filter-shift">
                  <option value="">All</option>
                  <option value="morning" ${state.filters.shift === "morning" ? "selected" : ""}>Morning</option>
                  <option value="afternoon" ${state.filters.shift === "afternoon" ? "selected" : ""}>Afternoon</option>
                  <option value="night" ${state.filters.shift === "night" ? "selected" : ""}>Night</option>
                </select>
              </label>
              <label>Flags
                <select id="filter-flagged">
                  <option value="">All</option>
                  <option value="true" ${state.filters.flagged === "true" ? "selected" : ""}>Flagged</option>
                </select>
              </label>
            </div>
            <p class="note">Active filters: ${state.filters.direction || "all directions"} · ${state.filters.state || "all states"} · ${state.filters.date || "all dates"} · ${state.filters.reason || "all reasons"} · ${state.filters.camera_id || "all cameras"} · ${state.filters.shift || "all shifts"} · showing ${state.events.length} of ${state.eventsTotal}</p>
            <div class="event-list" id="event-list">
              ${
                state.events.length
                  ? state.events
                      .map(
                        (event) => `
                    <article class="event">
                      <span class="tag ${event.effective_state === "pending" ? "pending" : event.effective_direction}">${event.effective_state}</span>
                      <div>
                        <button class="linkish" data-event="${event.event_id}"><strong>${event.event_id}</strong></button>
                        <div class="muted">${event.effective_direction} · ${event.reason || "crossing"} · evidence ${event.evidence_status} · ${event.occurred_utc}</div>
                      </div>
                      ${
                        (state.user.role === "supervisor" || state.user.role === "admin") && event.effective_state === "pending"
                          ? `<div class="row">
                              <button data-confirm="${event.event_id}">Confirm</button>
                              <button class="secondary" data-reject="${event.event_id}">Reject</button>
                              <button class="secondary" data-correct="${event.event_id}">Correct</button>
                              <button class="secondary" data-unresolved="${event.event_id}">Keep unresolved</button>
                            </div>`
                          : `<span class="muted">${event.flagged ? `Flagged · ${event.flag_reason}` : event.effective_state === "pending" ? "Supervisor review required" : "Recorded"}</span>`
                      }
                    </article>`
                      )
                      .join("")
                  : `<p class="muted">No movements match the current filters.</p>`
              }
            </div>
            ${state.nextCursor ? `<button class="secondary" id="more-btn">Load more movements</button>` : ""}
            ${
              state.selectedEvent
                ? `<div class="detail">
                    <h3>${state.selectedEvent.event.event_id}</h3>
                    <p>Original ${state.selectedEvent.event.direction} · current ${state.selectedEvent.event.effective_direction} · ${state.selectedEvent.event.effective_state}</p>
                    <p class="note">Evidence ${state.selectedEvent.event.evidence_status}${state.selectedEvent.clip ? ` · clip ${state.selectedEvent.clip.status}` : ""}${state.selectedEvent.evidence_access ? "" : " · clip playback needs an evidence grant"}</p>
                    <p class="note">Original ${state.selectedEvent.event.direction} / ${state.selectedEvent.event.initial_state} · current ${state.selectedEvent.event.effective_direction} / ${state.selectedEvent.event.effective_state}</p>
                    <div class="row">
                      <button class="secondary" id="prev-event" ${state.selectedEvent.previous ? "" : "disabled"}>Previous ${state.selectedEvent.previous?.event_id || ""}</button>
                      <button class="secondary" id="next-event" ${state.selectedEvent.next ? "" : "disabled"}>Next ${state.selectedEvent.next?.event_id || ""}</button>
                      ${
                        ["operator", "supervisor", "admin"].includes(state.user.role)
                          ? `<button class="secondary" id="flag-event">Flag suspected mistake</button>`
                          : ""
                      }
                    </div>
                    ${
                      state.selectedEvent.reviews.length
                        ? state.selectedEvent.reviews
                            .map((review) => `<p class="note">${review.decided_utc}: ${review.decision} · ${review.reason}</p>`)
                            .join("")
                        : `<p class="note">No review decisions yet.</p>`
                    }
                  </div>`
                : ""
            }
          </div>
          <div class="panel" style="margin-top:18px">
            <h2>Coverage</h2>
            ${
              state.coverage.length
                ? state.coverage
                    .map(
                      (item) =>
                        `<p class="note">${item.complete ? "Complete" : "Gap"} · ${item.reason} · ${item.start_utc} to ${item.end_utc}</p>`
                    )
                    .join("")
                : `<p class="note">No coverage records.</p>`
            }
          </div>
        </section>
        <aside class="stack">
          <section class="panel">
            <h2>Camera health</h2>
            <p><strong>${state.health.camera_id}</strong> · ${state.health.health}</p>
            <p class="note">Zone ${state.health.zone_version || "Z-1"}${state.health.zones ? ` · A < ${state.health.zones.a_max} · B > ${state.health.zones.b_min}` : ""}</p>
            <p class="note">${
              state.health.processing_stopped
                ? `Processing stopped: ${state.health.stop_reason}`
                : state.health.source_configured
                  ? `Last frame ${state.health.last_frame_utc || "none"}`
                  : "No recorder channel is configured. Live counting stays off until an admin connects RTSP."
            }</p>
            ${
              state.health.missing_intervals.length
                ? `<p class="note">Coverage gaps: ${state.health.missing_intervals.length}</p>`
                : ""
            }
            ${
              state.user.role === "admin"
                ? `<form id="source-form" class="stack">
                    <label>RTSP channel<input name="stream_url" placeholder="rtsp://recorder.local/channel" required /></label>
                    <button type="submit">Save and test channel</button>
                  </form>
                  <p class="note" id="source-status"></p>
                    <form id="stop-form" class="stack">
                      <label>Stop reason<input name="reason" required /></label>
                      <button type="submit">Stop processing</button>
                    </form>
                    <button class="secondary" id="resume-btn">Resume processing</button>
                    <form id="zone-form" class="stack">
                      <label>Warehouse A max<input name="a_max" type="number" step="0.01" value="${state.health.zones?.a_max ?? 0.38}" required /></label>
                      <label>Truck B min<input name="b_min" type="number" step="0.01" value="${state.health.zones?.b_min ?? 0.62}" required /></label>
                      <label>Zone change reason<input name="reason" required /></label>
                      <button type="submit">Save zone version</button>
                    </form>
                    <p class="note" id="admin-status"></p>`
                : ""
            }
          </section>
          ${
            state.user.role === "admin"
              ? `<section class="panel">
                  <h2>Site users</h2>
                  ${state.users
                    .map(
                      (item) =>
                        `<p class="note">${item.username} · ${item.role} · evidence ${item.evidence_grant ? "granted" : "denied"} · ${item.active ? "active" : "revoked"}
                          <button class="secondary" data-revoke="${item.username}">Revoke sessions</button>
                        </p>`
                    )
                    .join("")}
                </section>`
              : ""
          }
          ${
            ["operator", "supervisor", "admin"].includes(state.user.role)
              ? `<section class="panel">
                  <h2>Open a dispatch</h2>
                  <form id="open-form" class="stack">
                    <label>Dispatch<input name="job_id" value="D-105" required /></label>
                    <label>Expected bags<input name="expected_units" type="number" value="500" /></label>
                    <button type="submit">Start visit</button>
                  </form>
                  <p class="note" id="open-status"></p>
                </section>`
              : ""
          }
          <section class="panel assistant">
            <h2>${t("ask")}</h2>
            <textarea id="question">Open the loading report for dispatch D-104 and show how many bags are missing.</textarea>
            <div class="row" style="margin-top:10px">
              <button id="ask-btn">${t("send")}</button>
            </div>
            <div class="answer" id="answer">${state.answer || "The assistant is read-only. It uses the same totals as this dashboard."}</div>
            ${state.reportView ? `<button class="secondary" id="open-report">Open report</button>` : ""}
          </section>
          <section class="panel">
            <h2>${t("importTitle")}</h2>
            <p class="note">${t("importHelp")}</p>
            <form id="import-form" class="stack">
              <label>Recording<input type="file" name="file" accept=".mp4,.avi,.mov" required /></label>
              <label>Start time<input name="start_time" value="2026-12-23T10:00:00+05:30" required /></label>
              <label>Time zone<input name="time_zone" value="Asia/Kolkata" required /></label>
              <label>Manual loads<input name="manual_loaded" type="number" min="0" placeholder="Optional" /></label>
              <label>Manual unloads<input name="manual_unloaded" type="number" min="0" placeholder="Optional" /></label>
              <label>Gap ID<input name="gap_id" placeholder="Optional coverage gap" /></label>
              <label><input type="checkbox" name="reanalyze" value="true" /> Reanalyze as isolated comparison</label>
              <button type="submit">Analyze isolated replay</button>
            </form>
            <p class="note" id="import-status"></p>
          </section>
          ${
            state.audit.length
              ? `<section class="panel">
                  <h2>Audit</h2>
                  ${state.audit
                    .slice(0, 8)
                    .map((item) => `<p class="note">${item.time_utc} · ${item.operation} · ${item.result}</p>`)
                    .join("")}
                </section>`
              : ""
          }
        </aside>
      </main>
    </div>`;

  document.getElementById("lang-btn").onclick = () => {
    state.language = state.language === "en" ? "ta" : "en";
    render();
  };
  document.getElementById("logout-btn").onclick = async () => {
    await api("/v1/logout", { method: "POST" });
    state.user = null;
    render();
  };
  document.getElementById("ask-btn").onclick = onAsk;
  document.getElementById("import-form").onsubmit = onImport;
  document.querySelectorAll("[data-job]").forEach((button) => {
    button.onclick = async () => {
      await loadJob(button.dataset.job);
      state.answer = null;
      render();
    };
  });
  const reviewBtn = document.getElementById("review-btn");
  if (reviewBtn) {
    reviewBtn.onclick = async () => {
      state.filters.direction = "";
      state.filters.state = "pending";
      state.selectedEvent = null;
      await loadJob(state.jobId);
      render();
    };
  }
  const closeBtn = document.getElementById("close-btn");
  if (closeBtn) {
    closeBtn.onclick = async () => {
      await api(`/v1/dispatches/${state.jobId}/close`, { method: "POST" });
      await loadJob(state.jobId);
      render();
    };
  }
  const varianceBtn = document.getElementById("variance-btn");
  if (varianceBtn) {
    varianceBtn.onclick = async () => {
      const reason = window.prompt("Reason for the documented variance. Physical counts stay unchanged.");
      if (!reason) return;
      await api(`/v1/dispatches/${state.jobId}/variance`, {
        method: "POST",
        body: JSON.stringify({ reason, expected_revision: state.summary.revision }),
      });
      await loadJob(state.jobId);
      render();
    };
  }
  const signoffBtn = document.getElementById("signoff-btn");
  if (signoffBtn) {
    signoffBtn.onclick = async () => {
      try {
        await api(`/v1/dispatches/${state.jobId}/sign-off`, {
          method: "POST",
          body: JSON.stringify({ expected_revision: state.summary.revision }),
        });
        await loadJob(state.jobId);
        render();
      } catch (error) {
        window.alert(error.message);
      }
    };
  }
  const openForm = document.getElementById("open-form");
  if (openForm) {
    openForm.onsubmit = async (event) => {
      event.preventDefault();
      const form = new FormData(openForm);
      const status = document.getElementById("open-status");
      try {
        const summary = await api("/v1/dispatches", {
          method: "POST",
          body: JSON.stringify({
            job_id: form.get("job_id"),
            expected_units: Number(form.get("expected_units")),
          }),
        });
        await loadJob(summary.job_id);
        render();
      } catch (error) {
        status.textContent = error.message;
      }
    };
  }
  const sourceForm = document.getElementById("source-form");
  if (sourceForm) {
    sourceForm.onsubmit = async (event) => {
      event.preventDefault();
      const form = new FormData(sourceForm);
      const status = document.getElementById("source-status");
      try {
        state.health = await api("/v1/cameras/CAM-03/source", {
          method: "POST",
          body: JSON.stringify({ stream_url: form.get("stream_url") }),
        });
        status.textContent = `${state.health.health} · ${state.health.display_url || ""}`;
        render();
      } catch (error) {
        status.textContent = error.message;
      }
    };
  }
  const snapshotBtn = document.getElementById("snapshot-btn");
  if (snapshotBtn) {
    snapshotBtn.onclick = async () => {
      state.snapshot = await api(`/v1/dispatches/${state.jobId}/snapshots`, { method: "POST" });
      render();
    };
  }
  const promoteBtn = document.getElementById("promote-btn");
  if (promoteBtn) {
    promoteBtn.onclick = async () => {
      const reason = window.prompt("Reason for promoting this reviewed replay");
      if (!reason) return;
      const expected = state.summary.gap_id
        ? Number(window.prompt("Expected live dispatch revision"))
        : state.summary.revision;
      state.summary = await api(`/v1/runs/${state.summary.run_id}/promote`, {
        method: "POST",
        body: JSON.stringify({ expected_revision: expected, reason }),
      });
      await loadJob(state.summary.job_id);
      render();
    };
  }
  const tallyForm = document.getElementById("tally-form");
  if (tallyForm) {
    tallyForm.onsubmit = async (event) => {
      event.preventDefault();
      const form = new FormData(tallyForm);
      await api(`/v1/dispatches/${state.jobId}/manual-tally`, {
        method: "POST",
        body: JSON.stringify({
          loaded: Number(form.get("loaded")),
          unloaded: Number(form.get("unloaded")),
          reason: form.get("reason"),
        }),
      });
      await loadJob(state.jobId);
      render();
    };
  }
  const stopForm = document.getElementById("stop-form");
  if (stopForm) {
    stopForm.onsubmit = async (event) => {
      event.preventDefault();
      const form = new FormData(stopForm);
      const status = document.getElementById("admin-status");
      try {
        state.health = await api("/v1/cameras/CAM-03/stop", {
          method: "POST",
          body: JSON.stringify({ reason: form.get("reason") }),
        });
        await loadJob(state.jobId);
        render();
      } catch (error) {
        status.textContent = error.message;
      }
    };
  }
  const resumeBtn = document.getElementById("resume-btn");
  if (resumeBtn) {
    resumeBtn.onclick = async () => {
      state.health = await api("/v1/cameras/CAM-03/resume", { method: "POST" });
      await loadJob(state.jobId);
      render();
    };
  }
  const zoneForm = document.getElementById("zone-form");
  if (zoneForm) {
    zoneForm.onsubmit = async (event) => {
      event.preventDefault();
      const form = new FormData(zoneForm);
      const status = document.getElementById("admin-status");
      try {
        state.zones = await api("/v1/cameras/CAM-03/zones", {
          method: "POST",
          body: JSON.stringify({
            a_max: Number(form.get("a_max")),
            b_min: Number(form.get("b_min")),
            reason: form.get("reason"),
          }),
        });
        await loadJob(state.jobId);
        render();
      } catch (error) {
        status.textContent = error.message;
      }
    };
  }
  document.querySelectorAll("[data-revoke]").forEach((button) => {
    button.onclick = async () => {
      await api(`/v1/users/${button.dataset.revoke}/revoke-sessions`, { method: "POST" });
      await loadJob(state.jobId);
      render();
    };
  });
  const exportBtn = document.getElementById("export-btn");
  if (exportBtn) {
    exportBtn.onclick = () => {
      window.location.href = `/v1/dispatches/${state.jobId}/export.csv`;
    };
  }
  document.querySelectorAll("[data-confirm]").forEach((button) => {
    button.onclick = () => onReview(button.dataset.confirm, "confirm");
  });
  document.querySelectorAll("[data-reject]").forEach((button) => {
    button.onclick = () => onReview(button.dataset.reject, "reject");
  });
  document.querySelectorAll("[data-correct]").forEach((button) => {
    button.onclick = () => onReview(button.dataset.correct, "correct");
  });
  document.querySelectorAll("[data-unresolved]").forEach((button) => {
    button.onclick = () => onReview(button.dataset.unresolved, "unresolved");
  });
  document.querySelectorAll("[data-event]").forEach((button) => {
    button.onclick = async () => {
      state.selectedEvent = await api(`/v1/events/${button.dataset.event}`);
      render();
    };
  });
  const moreBtn = document.getElementById("more-btn");
  if (moreBtn) {
    moreBtn.onclick = async () => {
      const params = new URLSearchParams({ job_id: state.jobId, cursor: state.nextCursor });
      if (state.filters.direction) params.set("direction", state.filters.direction);
      if (state.filters.state) params.set("state", state.filters.state);
      if (state.filters.date) params.set("date", state.filters.date);
      if (state.filters.reason) params.set("reason", state.filters.reason);
      if (state.filters.camera_id) params.set("camera_id", state.filters.camera_id);
      if (state.filters.shift) params.set("shift", state.filters.shift);
      if (state.filters.flagged) params.set("flagged", state.filters.flagged);
      const events = await api(`/v1/events?${params.toString()}`);
      state.events = state.events.concat(events.items);
      state.nextCursor = events.next_cursor;
      state.eventsTotal = events.total;
      render();
    };
  }
  const prevEvent = document.getElementById("prev-event");
  if (prevEvent && state.selectedEvent?.previous) {
    prevEvent.onclick = async () => {
      state.selectedEvent = await api(`/v1/events/${state.selectedEvent.previous.event_id}`);
      render();
    };
  }
  const nextEvent = document.getElementById("next-event");
  if (nextEvent && state.selectedEvent?.next) {
    nextEvent.onclick = async () => {
      state.selectedEvent = await api(`/v1/events/${state.selectedEvent.next.event_id}`);
      render();
    };
  }
  const flagEvent = document.getElementById("flag-event");
  if (flagEvent && state.selectedEvent) {
    flagEvent.onclick = async () => {
      const reason = window.prompt("Why should this movement be reviewed?");
      if (!reason) return;
      state.selectedEvent = await api(`/v1/events/${state.selectedEvent.event.event_id}/flag`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      });
      await loadJob(state.jobId);
      render();
    };
  }
  const openReport = document.getElementById("open-report");
  if (openReport && state.reportView) {
    openReport.onclick = async () => {
      const view = await api(`/v1/views/${state.reportView.view_id}`);
      state.staleReport = Boolean(view.stale);
      if (view.filters) {
        state.filters.direction = view.filters.direction || "";
        state.filters.state = view.filters.state || "";
      }
      await loadJob(view.job_id);
      render();
    };
  }
  document.querySelectorAll("[data-filter-state]").forEach((button) => {
    button.onclick = async () => {
      state.filters.direction = button.dataset.filterDirection || "";
      state.filters.state = button.dataset.filterState || "";
      state.selectedEvent = null;
      await loadJob(state.jobId);
      render();
    };
  });
  const applyFilters = async () => {
    state.filters.direction = document.getElementById("filter-direction").value;
    state.filters.state = document.getElementById("filter-state").value;
    state.filters.date = document.getElementById("filter-date").value;
    state.filters.reason = document.getElementById("filter-reason").value;
    state.filters.camera_id = document.getElementById("filter-camera").value;
    state.filters.shift = document.getElementById("filter-shift").value;
    state.filters.flagged = document.getElementById("filter-flagged").value;
    state.selectedEvent = null;
    await loadJob(state.jobId);
    render();
  };
  document.getElementById("filter-direction").onchange = applyFilters;
  document.getElementById("filter-state").onchange = applyFilters;
  document.getElementById("filter-date").onchange = applyFilters;
  document.getElementById("filter-reason").onchange = applyFilters;
  document.getElementById("filter-camera").onchange = applyFilters;
  document.getElementById("filter-shift").onchange = applyFilters;
  document.getElementById("filter-flagged").onchange = applyFilters;
}

async function onLogin(event) {
  event.preventDefault();
  const form = new FormData(event.target);
  try {
    state.user = await api("/v1/login", {
      method: "POST",
      body: JSON.stringify({ username: form.get("username"), password: form.get("password") }),
    });
    await loadJob("D-104");
    render();
  } catch (error) {
    document.getElementById("login-error").textContent = error.message;
  }
}

async function onAsk() {
  const question = document.getElementById("question").value;
  const result = await api("/v1/agent/ask", {
    method: "POST",
    body: JSON.stringify({ question, language: state.language, job_id: state.jobId }),
  });
  state.answer = result.answer;
  state.reportView = result.open_report || null;
  render();
}

async function onReview(eventId, decision) {
  const reason = window.prompt("Reason for this review decision");
  if (!reason) return;
  let corrected_direction = null;
  if (decision === "correct") {
    corrected_direction = window.prompt("Corrected direction: load or unload");
    if (!corrected_direction) return;
  }
  state.summary = await api("/v1/reviews", {
    method: "POST",
    body: JSON.stringify({
      event_id: eventId,
      decision,
      reason,
      corrected_direction,
      expected_revision: state.summary.revision,
      idempotency_key: `${eventId}-${decision}-${Date.now()}`,
    }),
  });
  state.answer = null;
  state.selectedEvent = null;
  await loadJob(state.jobId);
  render();
}

async function onImport(event) {
  event.preventDefault();
  const status = document.getElementById("import-status");
  status.textContent = "Analyzing recording…";
  try {
    const result = await api("/v1/recordings/import", {
      method: "POST",
      body: new FormData(event.target),
    });
    const comparison =
      result.summary.manual_loaded != null
        ? ` Manual net ${result.summary.manual_net}, difference ${result.summary.manual_difference}.`
        : "";
    status.textContent = result.duplicate
      ? `This recording was already imported as ${result.job_id}.`
      : `Replay ${result.job_id}: ${result.summary.loaded} loaded, ${result.summary.unloaded} returned, ${result.summary.net} net.${result.reanalysis ? " Isolated reanalysis." : ""}${comparison}`;
    await loadJob(result.job_id);
    render();
  } catch (error) {
    status.textContent = error.message;
  }
}

boot();
