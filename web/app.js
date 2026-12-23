const state = {
  user: null,
  language: "en",
  jobId: "D-104",
  summary: null,
  events: [],
  jobs: [],
  health: null,
  answer: null,
  analytics: null,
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
    analytics: "Motion analytics",
    returnedDeducted: "Returned, deducted",
    heldOut: "Held out of the count",
    turnbacks: "Turnbacks not counted",
    observations: "Observations",
    tracks: "Tracks",
    timeline: "Confirmed crossings",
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
    analytics: "இயக்கப் பகுப்பாய்வு",
    returnedDeducted: "திரும்பியவை, கழிக்கப்பட்டவை",
    heldOut: "எண்ணிக்கையில் சேர்க்கப்படவில்லை",
    turnbacks: "எண்ணப்படாத திரும்புதல்கள்",
    observations: "கவனிப்புகள்",
    tracks: "தடங்கள்",
    timeline: "உறுதிசெய்யப்பட்ட கடப்புகள்",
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
  const events = await api(`/v1/events?job_id=${jobId}&state=pending`);
  state.events = events.items;
  state.jobs = (await api("/v1/dispatches")).items;
  state.health = await api("/v1/cameras/CAM-03/health");
  state.analytics = await api(`/v1/dispatches/${jobId}/analytics`);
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
              <div class="metric"><b>${s.loaded}</b><span>${t("loaded")}</span></div>
              <div class="metric"><b>${s.unloaded}</b><span>${t("returned")}</span></div>
              <div class="metric"><b>${s.net} / ${s.expected ?? "—"}</b><span>${t("net")}</span></div>
              <div class="metric"><b>${s.pending}</b><span>${t("pending")}</span></div>
            </div>
            <div class="banner">${shortfall}</div>
            <div class="row">
              <button class="secondary" id="review-btn">${t("review")}</button>
              ${state.user.role === "supervisor" || state.user.role === "admin" ? `<button class="secondary" id="export-btn">${t("exportCsv")}</button>` : ""}
              ${
                !s.isolated && !s.closed_utc && ["operator", "supervisor", "admin"].includes(state.user.role)
                  ? `<button class="secondary" id="close-btn">Close dispatch</button>`
                  : ""
              }
            </div>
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
            ${analyticsPanel(state.analytics)}
          </div>
          <div class="panel" style="margin-top:18px">
            <h2>${t("review")}</h2>
            <div class="event-list" id="event-list">
              ${
                state.events.length
                  ? state.events
                      .map(
                        (event) => `
                    <article class="event">
                      <span class="tag pending">${event.effective_state}</span>
                      <div>
                        <strong>${event.event_id}</strong>
                        <div class="muted">${event.reason || event.effective_direction} · ${event.occurred_utc}</div>
                      </div>
                      ${
                        state.user.role === "supervisor" || state.user.role === "admin"
                          ? `<div class="row">
                              <button data-confirm="${event.event_id}">Confirm</button>
                              <button class="secondary" data-reject="${event.event_id}">Reject</button>
                            </div>`
                          : `<span class="muted">Supervisor review required</span>`
                      }
                    </article>`
                      )
                      .join("")
                  : `<p class="muted">No pending movements.</p>`
              }
            </div>
          </div>
        </section>
        <aside class="stack">
          <section class="panel">
            <h2>Camera health</h2>
            <p><strong>${state.health.camera_id}</strong> · ${state.health.health}</p>
            <p class="note">${
              state.health.source_configured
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
                  <p class="note" id="source-status"></p>`
                : ""
            }
          </section>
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
              <button class="secondary" id="ask-count">Bag count</button>
              <button class="secondary" id="ask-motion">Motion deductions</button>
            </div>
            <div class="answer" id="answer">${state.answer || "The assistant is read-only. It uses the same totals as this dashboard."}</div>
          </section>
          <section class="panel">
            <h2>${t("importTitle")}</h2>
            <p class="note">${t("importHelp")}</p>
            <form id="import-form" class="stack">
              <label>Recording<input type="file" name="file" accept=".mp4,.avi,.mov" required /></label>
              <label>Start time<input name="start_time" value="2026-12-23T10:00:00+05:30" required /></label>
              <label>Time zone<input name="time_zone" value="Asia/Kolkata" required /></label>
              <button type="submit">Analyze isolated replay</button>
            </form>
            <p class="note" id="import-status"></p>
          </section>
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
  document.getElementById("ask-count").onclick = () => askPreset(`How many bags are missing on ${state.jobId}?`);
  document.getElementById("ask-motion").onclick = () => askPreset(`Show the motion deductions for ${state.jobId}`);
  document.getElementById("import-form").onsubmit = onImport;
  document.querySelectorAll("[data-job]").forEach((button) => {
    button.onclick = async () => {
      await loadJob(button.dataset.job);
      state.answer = null;
      render();
    };
  });
  const closeBtn = document.getElementById("close-btn");
  if (closeBtn) {
    closeBtn.onclick = async () => {
      await api(`/v1/dispatches/${state.jobId}/close`, { method: "POST" });
      await loadJob(state.jobId);
      render();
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

function analyticsPanel(analytics) {
  if (!analytics) return "";
  const deductions = analytics.deductions;
  const motion = analytics.motion;
  const reasons = analytics.pending_reasons.length
    ? analytics.pending_reasons.map((item) => `${item.reason} ${item.count}`).join(" · ")
    : "none";
  const timeline = analytics.timeline
    .map(
      (bucket) =>
        `<div class="timeline-row"><span>+${Math.round(bucket.offset_s / 60)}m</span><b>${bucket.loaded}</b><span>loaded</span><b>${bucket.returned}</b><span>returned</span></div>`,
    )
    .join("");
  return `
    <h2>${t("analytics")}</h2>
    <div class="metrics analytics-metrics">
      <div class="metric"><b>${deductions.returned_deducted}</b><span>${t("returnedDeducted")}</span></div>
      <div class="metric"><b>${deductions.pending_held_out}</b><span>${t("heldOut")}</span></div>
      <div class="metric"><b>${motion.turnbacks ?? "—"}</b><span>${t("turnbacks")}</span></div>
      <div class="metric"><b>${motion.observation_count ?? "—"}</b><span>${t("observations")}</span></div>
    </div>
    <p class="note">Pending reasons: ${reasons}</p>
    <p class="note">${motion.available ? `${motion.track_count} ${t("tracks").toLowerCase()} · ${motion.detector}` : motion.note}</p>
    <p class="note">${analytics.rule}</p>
    ${timeline ? `<h2>${t("timeline")}</h2><div class="timeline">${timeline}</div>` : ""}
  `;
}

function askPreset(question) {
  document.getElementById("question").value = question;
  return onAsk();
}

async function onAsk() {
  const question = document.getElementById("question").value;
  const result = await api("/v1/agent/ask", {
    method: "POST",
    body: JSON.stringify({ question, language: state.language, job_id: state.jobId }),
  });
  state.answer = result.answer;
  document.getElementById("answer").textContent = result.answer;
}

async function onReview(eventId, decision) {
  const reason = window.prompt("Reason for this review decision");
  if (!reason) return;
  state.summary = await api("/v1/reviews", {
    method: "POST",
    body: JSON.stringify({
      event_id: eventId,
      decision,
      reason,
      expected_revision: state.summary.revision,
      idempotency_key: `${eventId}-${decision}-${Date.now()}`,
    }),
  });
  state.answer = null;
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
    status.textContent = result.duplicate
      ? `This recording was already imported as ${result.job_id}.`
      : `Replay ${result.job_id}: ${result.summary.loaded} loaded, ${result.summary.unloaded} returned, ${result.summary.net} net.`;
    await loadJob(result.job_id);
    render();
  } catch (error) {
    status.textContent = error.message;
  }
}

boot();
