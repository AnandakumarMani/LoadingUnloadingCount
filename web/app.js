const state = {
  user: null,
  language: "en",
  jobId: "D-104",
  summary: null,
  events: [],
  jobs: [],
  health: null,
  answer: null,
  question: "",
  analytics: null,
  setup: {
    file: null,
    fileName: "",
    frame: null,
    objectName: "sack",
    aMax: 0.38,
    bMin: 0.62,
    reverse: false,
    reference: null,
    mode: "object",
    draft: null,
    result: null,
    status: "",
    statusKind: "",
    saved: false,
  },
  view: "dispatch",
  count: {
    model: null,
    upload: null,
    preview: "",
    points: [],
    flip: false,
    both: false,
    job: null,
    events: [],
    status: "",
    history: [],
    cameras: [],
    cameraId: "",
    cameraPoints: [],
    cameraFlip: false,
    cameraBoth: false,
    cameraEvents: [],
    cameraStatus: "",
  },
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
    pendingState: "Pending",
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
    cameraHealth: "Camera health",
    noChannel: "No recorder channel is configured. Live counting stays off until an admin connects RTSP.",
    openDispatch: "Open a dispatch",
    startVisit: "Start visit",
    closeDispatch: "Close dispatch",
    liveDispatch: "Live dispatch",
    isolatedReplay: "Isolated replay",
    noPending: "No pending movements.",
    supervisorRequired: "Supervisor review required",
    confirm: "Confirm",
    reject: "Reject",
    assistantIdle: "The assistant is read-only. It uses the same totals as this dashboard.",
    bagCount: "Bag count",
    motionDeductions: "Motion deductions",
    recording: "Recording",
    startTime: "Start time",
    timeZone: "Time zone",
    analyzeReplay: "Analyze isolated replay",
    setupTitle: "Cameras and counting setup",
    setupHelp: "Open recorded footage, draw the object, set the gate, test the count, then save. Test counts stay isolated from production totals.",
    identifyObject: "Identify object",
    drawGate: "Draw counting gate",
    reverseDirection: "Reverse load and unload",
    testDetection: "Test detection",
    saveConfig: "Save configuration",
    objectName: "Object name",
    warehouseLine: "Warehouse line",
    truckLine: "Truck line",
    liveCountingOff: "The bay camera channel is separate from the live counting cameras.",
    tabDispatch: "Dispatch",
    tabCount: "Count a video",
    tabLive: "Live cameras",
    tabHistory: "History",
    countTitle: "Count a video",
    countHelp: "Upload a recording, click two points to draw the counting line, set the direction, then start counting. These counts stay out of the dispatch ledger.",
    drawLine: "Click two points on the frame to draw the counting line.",
    flipArrow: "Flip arrow",
    bothWays: "Count both directions",
    startCount: "Start counting",
    cancelCount: "Cancel",
    countResult: "Counted bags",
    downloadCsv: "Download CSV",
    downloadJson: "Download JSON",
    annotatedVideo: "Annotated video",
    snapshots: "Counted bag snapshots",
    historyTitle: "Counting history",
    historyEmpty: "No counting jobs yet.",
    liveTitle: "Live cameras",
    liveHelp: "Add an RTSP or HTTP camera, wait for a picture, draw the counting line, and save it. The live count updates as bags cross that line.",
    cameraName: "Camera name",
    cameraUrl: "Camera URL",
    addCamera: "Add camera",
    saveLine: "Save counting line",
    removeCamera: "Remove camera",
    noCameras: "No live cameras yet.",
    modelReady: "Bag detector ready",
    modelMissing: "Bag detector weights are not loaded",
    waitingFrame: "Waiting for a camera picture.",
    openHistory: "Open",
    openPreview: "Open preview",
    clearSelection: "Clear selection",
    chosenFile: "Selected recording",
    loginHint: "Local pilot for one camera, one lane, and a traceable bag count.",
    accounts: "Development accounts: viewer, operator, supervisor, admin. Password matches the username.",
    coverageIncomplete: "Coverage is incomplete. A final dispatch claim is blocked.",
    coverageComplete: "Coverage complete",
    shortfallPrefix: "Provisional shortfall of",
    differencePrefix: "Difference of",
    bagsWord: "bags",
    countMatches: "Count matches the order",
    pendingReasons: "Pending reasons",
    none: "none",
    dispatch: "Dispatch",
    expectedBags: "Expected bags",
    loadedWord: "loaded",
    returnedWord: "returned",
    lastFrame: "Last frame",
    noneFrame: "none",
    coverageGaps: "Coverage gaps",
    rtspChannel: "RTSP channel",
    saveChannel: "Save and test channel",
    defaultQuestion: "Open the loading report for dispatch D-104 and show how many bags are missing.",
    bagCountQuestion: "How many bags are missing on",
    motionQuestion: "Show the motion deductions for",
    savedLoaded: "Saved configuration is loaded.",
    openingPreview: "Opening preview…",
    testingDetection: "Testing detection on this recording…",
    testUnchanged: "Production totals were not changed.",
    savedCounting: "Saved counting for",
    reviewReason: "Reason for this review decision",
    analyzing: "Analyzing recording…",
    alreadyImported: "This recording was already imported as",
    replayResult: "Replay",
    previewNote: "Pause on a clear frame, draw the object, then set the counting gate.",
    testNote: "Test counts stay isolated from production totals. Reference matching is not a site-validated model.",
    noMatch: "No matching objects were found. Draw a box that covers the object, then test again.",
    motionMissing: "This dispatch has no stored motion trace. Totals still come from confirmed ledger events.",
    motionRule: "A detection is only an observation. A confirmed load or unload requires a stable zone crossing. Turnbacks and incomplete crossings do not change the official count. Returned bags are deducted from loaded bags to produce the net.",
    brandSub: "Warehouse loading and unloading",
    siteLabel: "Dindigul warehouse · Bay 01",
  },
  ta: {
    signIn: "உள்நுழைக",
    username: "பயனர் பெயர்",
    password: "கடவுச்சொல்",
    loaded: "ஏற்றியவை",
    returned: "திரும்பியவை",
    net: "நிகர / ஆணை",
    pending: "நிலுவை",
    pendingState: "நிலுவை",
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
    cameraHealth: "கேமரா நிலை",
    noChannel: "பதிவு சேனல் அமைக்கப்படவில்லை. நிர்வாகி RTSP இணைக்கும் வரை நேரடி எண்ணிக்கை அணைக்கப்பட்டிருக்கும்.",
    openDispatch: "அனுப்பீட்டைத் தொடங்கு",
    startVisit: "வருகையைத் தொடங்கு",
    closeDispatch: "அனுப்பீட்டை முடி",
    liveDispatch: "நேரடி அனுப்பீடு",
    isolatedReplay: "தனிமைப்படுத்தப்பட்ட மறுஇயக்கம்",
    noPending: "நிலுவை இயக்கங்கள் இல்லை.",
    supervisorRequired: "மேற்பார்வையாளர் மதிப்பாய்வு தேவை",
    confirm: "உறுதிசெய்",
    reject: "நிராகரி",
    assistantIdle: "உதவியாளர் படிக்க மட்டும். இந்த பலகையின் அதே மொத்தங்களைப் பயன்படுத்துகிறது.",
    bagCount: "மூட்டை எண்ணிக்கை",
    motionDeductions: "இயக்கக் கழிவுகள்",
    recording: "பதிவு",
    startTime: "தொடக்க நேரம்",
    timeZone: "நேர மண்டலம்",
    analyzeReplay: "தனிமைப்படுத்தப்பட்ட மறுஇயக்கத்தை பகுப்பாய்வு செய்",
    setupTitle: "கேமரா மற்றும் எண்ணிக்கை அமைப்பு",
    setupHelp: "பதிவு செய்யப்பட்ட காணொளியைத் திறந்து, பொருளை வரைந்து, வாயிலை அமைத்து, எண்ணிக்கையைச் சோதித்து, பிறகு சேமிக்கவும். சோதனை எண்ணிக்கை உற்பத்தி மொத்தங்களை மாற்றாது.",
    identifyObject: "பொருளை அடையாளம் காண்",
    drawGate: "எண்ணிக்கை வாயிலை வரை",
    reverseDirection: "ஏற்றம் மற்றும் இறக்கத்தை மாற்று",
    testDetection: "கண்டறிதலைச் சோதி",
    saveConfig: "அமைப்பைச் சேமி",
    objectName: "பொருளின் பெயர்",
    warehouseLine: "கிடங்கு கோடு",
    truckLine: "லாரி கோடு",
    liveCountingOff: "விரிகுடா கேமரா சேனல் நேரடி எண்ணிக்கை கேமராக்களிலிருந்து தனியானது.",
    tabDispatch: "அனுப்பீடு",
    tabCount: "காணொளியை எண்ணு",
    tabLive: "நேரடி கேமராக்கள்",
    tabHistory: "வரலாறு",
    countTitle: "காணொளியை எண்ணு",
    countHelp: "பதிவைப் பதிவேற்றி, இரண்டு புள்ளிகளைச் சொடுக்கி எண்ணிக்கைக் கோட்டை வரைந்து, திசையை அமைத்து, எண்ணத் தொடங்குங்கள். இந்த எண்ணிக்கை அனுப்பீட்டு பேரேட்டை மாற்றாது.",
    drawLine: "எண்ணிக்கைக் கோட்டை வரைய சட்டத்தில் இரண்டு புள்ளிகளைச் சொடுக்கவும்.",
    flipArrow: "அம்பைத் திருப்பு",
    bothWays: "இரு திசைகளிலும் எண்ணு",
    startCount: "எண்ணத் தொடங்கு",
    cancelCount: "ரத்து செய்",
    countResult: "எண்ணப்பட்ட மூட்டைகள்",
    downloadCsv: "CSV பதிவிறக்கு",
    downloadJson: "JSON பதிவிறக்கு",
    annotatedVideo: "குறிக்கப்பட்ட காணொளி",
    snapshots: "எண்ணப்பட்ட மூட்டைப் படங்கள்",
    historyTitle: "எண்ணிக்கை வரலாறு",
    historyEmpty: "இன்னும் எண்ணிக்கை வேலைகள் இல்லை.",
    liveTitle: "நேரடி கேமராக்கள்",
    liveHelp: "RTSP அல்லது HTTP கேமராவைச் சேர்த்து, படம் வரும் வரை காத்திருந்து, எண்ணிக்கைக் கோட்டை வரைந்து சேமிக்கவும். மூட்டைகள் அந்தக் கோட்டைக் கடக்கும்போது நேரடி எண்ணிக்கை மாறும்.",
    cameraName: "கேமரா பெயர்",
    cameraUrl: "கேமரா முகவரி",
    addCamera: "கேமராவைச் சேர்",
    saveLine: "எண்ணிக்கைக் கோட்டைச் சேமி",
    removeCamera: "கேமராவை நீக்கு",
    noCameras: "இன்னும் நேரடி கேமராக்கள் இல்லை.",
    modelReady: "மூட்டை கண்டறிவி தயார்",
    modelMissing: "மூட்டை கண்டறிவி எடைகள் ஏற்றப்படவில்லை",
    waitingFrame: "கேமரா படத்திற்காக காத்திருக்கிறது.",
    openHistory: "திற",
    openPreview: "முன்னோட்டத்தைத் திற",
    clearSelection: "தேர்வை அழி",
    chosenFile: "தேர்ந்தெடுத்த பதிவு",
    loginHint: "ஒரு கேமரா, ஒரு பாதை, கண்காணிக்கக்கூடிய மூட்டை எண்ணிக்கைக்கான உள்ளூர் முன்னோட்டம்.",
    accounts: "மேம்பாட்டு கணக்குகள்: viewer, operator, supervisor, admin. கடவுச்சொல் பயனர் பெயருடன் பொருந்தும்.",
    coverageIncomplete: "கவரேஜ் முழுமையடையவில்லை. இறுதி அனுப்பீட்டு கூற்று தடுக்கப்பட்டுள்ளது.",
    coverageComplete: "கவரேஜ் முழுமையானது",
    shortfallPrefix: "தற்காலிக குறைவு",
    differencePrefix: "வேறுபாடு",
    bagsWord: "மூட்டைகள்",
    countMatches: "எண்ணிக்கை ஆணையுடன் பொருந்துகிறது",
    pendingReasons: "நிலுவை காரணங்கள்",
    none: "இல்லை",
    dispatch: "அனுப்பீடு",
    expectedBags: "எதிர்பார்க்கும் மூட்டைகள்",
    loadedWord: "ஏற்றியவை",
    returnedWord: "திரும்பியவை",
    lastFrame: "கடைசி சட்டகம்",
    noneFrame: "இல்லை",
    coverageGaps: "கவரேஜ் இடைவெளிகள்",
    rtspChannel: "RTSP சேனல்",
    saveChannel: "சேனலைச் சேமித்து சோதி",
    defaultQuestion: "D-104 அனுப்பீட்டு அறிக்கையைத் திறந்து எத்தனை மூட்டைகள் குறைவு என்று காட்டு.",
    bagCountQuestion: "இந்த அனுப்பீட்டில் எத்தனை மூட்டைகள் குறைவு",
    motionQuestion: "இந்த அனுப்பீட்டின் இயக்கக் கழிவுகளைக் காட்டு",
    savedLoaded: "சேமித்த அமைப்பு ஏற்றப்பட்டது.",
    openingPreview: "முன்னோட்டம் திறக்கிறது…",
    testingDetection: "இந்தப் பதிவில் கண்டறிதல் சோதிக்கப்படுகிறது…",
    testUnchanged: "உற்பத்தி மொத்தங்கள் மாற்றப்படவில்லை.",
    savedCounting: "எண்ணிக்கை சேமிக்கப்பட்டது",
    reviewReason: "இந்த மதிப்பாய்வு முடிவுக்கான காரணம்",
    analyzing: "பதிவு பகுப்பாய்வு செய்யப்படுகிறது…",
    alreadyImported: "இந்தப் பதிவு ஏற்கனவே இறக்குமதி செய்யப்பட்டது",
    replayResult: "மறுஇயக்கம்",
    previewNote: "தெளிவான சட்டகத்தில் நிறுத்தி, பொருளை வரைந்து, பிறகு எண்ணிக்கை வாயிலை அமைக்கவும்.",
    testNote: "சோதனை எண்ணிக்கை உற்பத்தி மொத்தங்களிலிருந்து தனிமைப்படுத்தப்பட்டுள்ளது. குறிப்பு பொருத்தம் தளத்தில் சரிபார்க்கப்பட்ட மாதிரி அல்ல.",
    noMatch: "பொருந்தும் பொருள்கள் கிடைக்கவில்லை. பொருளை உள்ளடக்கிய பெட்டியை வரைந்து மீண்டும் சோதிக்கவும்.",
    motionMissing: "இந்த அனுப்பீட்டில் சேமித்த இயக்கத் தடம் இல்லை. மொத்தங்கள் உறுதிசெய்யப்பட்ட பேரேட்டு நிகழ்வுகளிலிருந்தே வருகின்றன.",
    motionRule: "கண்டறிதல் ஒரு கவனிப்பு மட்டுமே. உறுதிசெய்யப்பட்ட ஏற்றம் அல்லது இறக்கம் நிலையான மண்டலக் கடப்பைக் கோரும். திரும்புதல்களும் முழுமையடையாத கடப்புகளும் அதிகாரப்பூர்வ எண்ணிக்கையை மாற்றாது. திரும்பிய மூட்டைகள் ஏற்றியவற்றிலிருந்து கழிக்கப்பட்டு நிகர எண் கிடைக்கும்.",
    brandSub: "கிடங்கு ஏற்றம் மற்றும் இறக்கம்",
    siteLabel: "திண்டுக்கல் கிடங்கு · விரிகுடா 01",
  },
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: "include",
    headers: options.body instanceof FormData ? undefined : { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (response.status === 401) {
    if (path !== "/v1/login") {
      resetSession();
      render();
    }
    throw new Error(data.detail || "Sign in required");
  }
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "Request failed");
  }
  return data;
}

function t(key) {
  return copy[state.language][key];
}

function canConfigure() {
  return state.user && ["operator", "supervisor", "admin"].includes(state.user.role);
}

function resetSession() {
  state.user = null;
  state.answer = null;
  state.question = "";
  state.summary = null;
  state.events = [];
  state.jobs = [];
  state.health = null;
  state.analytics = null;
  state.jobId = "D-104";
  state.setup = {
    file: null,
    fileName: "",
    frame: null,
    objectName: "sack",
    aMax: 0.38,
    bMin: 0.62,
    reverse: false,
    reference: null,
    mode: "object",
    draft: null,
    result: null,
    status: "",
    statusKind: "",
    saved: false,
  };
  state.view = "dispatch";
  state.count = {
    model: null,
    upload: null,
    preview: "",
    points: [],
    flip: false,
    both: false,
    job: null,
    events: [],
    status: "",
    history: [],
    cameras: [],
    cameraId: "",
    cameraPoints: [],
    cameraFlip: false,
    cameraBoth: false,
    cameraEvents: [],
    cameraStatus: "",
  };
}

function setupStatusText() {
  const setup = state.setup;
  if (setup.statusKind === "opening") return t("openingPreview");
  if (setup.statusKind === "preview") return t("previewNote");
  if (setup.statusKind === "testing") return t("testingDetection");
  if (setup.statusKind === "noMatch") return t("noMatch");
  if (setup.statusKind === "tested" && setup.result) {
    return `${setup.result.loaded} ${t("loadedWord")}, ${setup.result.unloaded} ${t("returnedWord")}. ${t("testUnchanged")}`;
  }
  if (setup.statusKind === "saved") return `${t("savedCounting")} ${setup.objectName} · CAM-03.`;
  if (setup.statusKind === "error") return setup.status;
  if (setup.saved) return t("savedLoaded");
  return "";
}

async function boot() {
  try {
    state.user = await api("/v1/me");
    await loadJob(state.jobId);
  } catch {
    resetSession();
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
  if (canConfigure()) {
    const config = await api("/v1/setup/config");
    state.setup.objectName = config.object_name;
    state.setup.aMax = config.a_max;
    state.setup.bMin = config.b_min;
    state.setup.reverse = Boolean(config.reverse_direction);
    state.setup.reference = config.reference;
    state.setup.saved = Boolean(config.saved);
  }
  await refreshCountView();
}

function render() {
  const root = document.getElementById("app");
  if (!state.user) {
    root.innerHTML = `
      <main class="login">
        <form class="login-card stack" id="login-form">
          <div class="brand"><strong>AMIUGO AI</strong><span>${t("brandSub")}</span></div>
          <h1>${t("signIn")}</h1>
          <p>${t("loginHint")}</p>
          <label>${t("username")}<input name="username" value="supervisor" autocomplete="username" /></label>
          <label>${t("password")}<input name="password" type="password" value="supervisor" autocomplete="current-password" /></label>
          <button type="submit">${t("signIn")}</button>
          <p class="note">${t("accounts")}</p>
          <p class="error" id="login-error"></p>
        </form>
      </main>`;
    document.getElementById("login-form").addEventListener("submit", onLogin);
    return;
  }

  const s = state.summary;
  const shortfall =
    s.coverage !== "complete"
      ? t("coverageIncomplete")
      : s.pending
        ? `${t("coverageComplete")} · ${t("shortfallPrefix")} ${s.variance} ${t("bagsWord")}`
        : s.variance
          ? `${t("differencePrefix")} ${s.variance} ${t("bagsWord")}`
          : `${t("coverageComplete")} · ${t("countMatches")}`;

  root.innerHTML = `
    <div class="shell">
      <header class="topbar">
        <div class="brand">
          <strong>AMIUGO AI</strong>
          <span>${t("siteLabel")} · ${state.user.username} · ${state.user.role}</span>
        </div>
        <div class="top-actions">
          <button class="secondary" id="lang-btn">${state.language === "en" ? "தமிழ்" : "English"}</button>
          <button class="secondary" id="logout-btn">${t("logout")}</button>
        </div>
      </header>
      <nav class="tabs">
        <button class="secondary ${state.view === "dispatch" ? "active" : ""}" data-view="dispatch">${t("tabDispatch")}</button>
        <button class="secondary ${state.view === "count" ? "active" : ""}" data-view="count">${t("tabCount")}</button>
        <button class="secondary ${state.view === "live" ? "active" : ""}" data-view="live">${t("tabLive")}</button>
        <button class="secondary ${state.view === "history" ? "active" : ""}" data-view="history">${t("tabHistory")}</button>
      </nav>
      ${state.view === "dispatch" ? `<main class="layout">` : `<main class="count-layout">${countView()}</main>`}
      ${state.view === "dispatch" ? `
        <section>
          <div class="panel">
            <div class="row" style="justify-content:space-between;align-items:center">
              <h2>${s.job_id} · REV ${s.revision}</h2>
              <span class="muted">${s.isolated ? t("isolatedReplay") : t("liveDispatch")}</span>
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
                  ? `<button class="secondary" id="close-btn">${t("closeDispatch")}</button>`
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
          ${canConfigure() ? setupPanel() : ""}
          <div class="panel" style="margin-top:18px">
            <h2>${t("review")}</h2>
            <div class="event-list" id="event-list">
              ${
                state.events.length
                  ? state.events
                      .map(
                        (event) => `
                    <article class="event">
                      <span class="tag pending">${t("pending")}</span>
                      <div>
                        <strong>${event.event_id}</strong>
                        <div class="muted">${reasonLabel(event.reason) || event.effective_direction} · ${event.occurred_utc}</div>
                      </div>
                      ${
                        state.user.role === "supervisor" || state.user.role === "admin"
                          ? `<div class="row">
                              <button data-confirm="${event.event_id}">${t("confirm")}</button>
                              <button class="secondary" data-reject="${event.event_id}">${t("reject")}</button>
                            </div>`
                          : `<span class="muted">${t("supervisorRequired")}</span>`
                      }
                    </article>`
                      )
                      .join("")
                  : `<p class="muted">${t("noPending")}</p>`
              }
            </div>
          </div>
        </section>
        <aside class="stack">
          <section class="panel">
            <h2>${t("cameraHealth")}</h2>
            <p><strong>${state.health.camera_id}</strong> · ${healthLabel(state.health.health)}</p>
            <p class="note">${
              state.health.source_configured
                ? `${t("lastFrame")} ${state.health.last_frame_utc || t("noneFrame")}`
                : t("noChannel")
            }</p>
            <p class="note">${t("liveCountingOff")}</p>
            ${
              state.health.missing_intervals.length
                ? `<p class="note">${t("coverageGaps")}: ${state.health.missing_intervals.length}</p>`
                : ""
            }
            ${
              state.user.role === "admin"
                ? `<form id="source-form" class="stack">
                    <label>${t("rtspChannel")}<input name="stream_url" placeholder="rtsp://recorder.local/channel" required /></label>
                    <button type="submit">${t("saveChannel")}</button>
                  </form>
                  <p class="note" id="source-status"></p>`
                : ""
            }
          </section>
          ${
            ["operator", "supervisor", "admin"].includes(state.user.role)
              ? `<section class="panel">
                  <h2>${t("openDispatch")}</h2>
                  <form id="open-form" class="stack">
                    <label>${t("dispatch")}<input name="job_id" value="D-105" required /></label>
                    <label>${t("expectedBags")}<input name="expected_units" type="number" value="500" /></label>
                    <button type="submit">${t("startVisit")}</button>
                  </form>
                  <p class="note" id="open-status"></p>
                </section>`
              : ""
          }
          <section class="panel assistant">
            <h2>${t("ask")}</h2>
            <textarea id="question">${state.question || t("defaultQuestion")}</textarea>
            <div class="row" style="margin-top:10px">
              <button id="ask-btn">${t("send")}</button>
              <button class="secondary" id="ask-count">${t("bagCount")}</button>
              <button class="secondary" id="ask-motion">${t("motionDeductions")}</button>
            </div>
            <div class="answer" id="answer">${state.answer || t("assistantIdle")}</div>
          </section>
          ${
            canConfigure()
              ? `<section class="panel">
            <h2>${t("importTitle")}</h2>
            <p class="note">${t("importHelp")}</p>
            <form id="import-form" class="stack">
              <label>${t("recording")}<input type="file" name="file" accept=".mp4,.avi,.mov" required /></label>
              <label>${t("startTime")}<input name="start_time" value="2026-12-23T10:00:00+05:30" required /></label>
              <label>${t("timeZone")}<input name="time_zone" value="Asia/Kolkata" required /></label>
              <button type="submit">${t("analyzeReplay")}</button>
            </form>
            <p class="note" id="import-status"></p>
          </section>`
              : ""
          }
        </aside>
      </main>` : ""}
    </div>`;

  document.querySelectorAll("[data-view]").forEach((button) => {
    button.onclick = async () => {
      state.view = button.dataset.view;
      await refreshCountView();
      render();
    };
  });
  document.getElementById("lang-btn").onclick = () => {
    state.language = state.language === "en" ? "ta" : "en";
    state.answer = null;
    state.question = "";
    render();
  };
  document.getElementById("logout-btn").onclick = async () => {
    await api("/v1/logout", { method: "POST" });
    resetSession();
    render();
  };
  const askBtn = document.getElementById("ask-btn");
  if (askBtn) askBtn.onclick = onAsk;
  const askCount = document.getElementById("ask-count");
  if (askCount) askCount.onclick = () => askPreset(`${t("bagCountQuestion")} ${state.jobId}?`);
  const askMotion = document.getElementById("ask-motion");
  if (askMotion) askMotion.onclick = () => askPreset(`${t("motionQuestion")} ${state.jobId}`);
  const importForm = document.getElementById("import-form");
  if (importForm) importForm.onsubmit = onImport;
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
  bindSetup();
  bindCountView();
}

function setupPanel() {
  const setup = state.setup;
  const result = setup.result
    ? `<div class="metrics analytics-metrics">
        <div class="metric"><b>${setup.result.loaded}</b><span>${t("loaded")}</span></div>
        <div class="metric"><b>${setup.result.unloaded}</b><span>${t("returned")}</span></div>
        <div class="metric"><b>${setup.result.pending}</b><span>${t("pending")}</span></div>
        <div class="metric"><b>${setup.result.turnbacks}</b><span>${t("turnbacks")}</span></div>
      </div>
      <p class="note">${t("testNote")}</p>
      ${setup.result.warning ? `<p class="note">${t("noMatch")}</p>` : ""}`
    : "";
  return `
    <div class="panel" style="margin-top:18px" id="setup-panel">
      <h2>${t("setupTitle")}</h2>
      <p class="note">${t("setupHelp")}</p>
      <form id="setup-preview-form" class="stack">
        <label>${t("recording")}<input type="file" id="setup-file" accept=".mp4,.avi,.mov" required /></label>
        <button type="submit">${t("openPreview")}</button>
      </form>
      ${setup.fileName ? `<p class="note">${t("chosenFile")}: ${setup.fileName}</p>` : ""}
      ${
        setup.frame
          ? `<div class="setup-stage">
              <canvas id="setup-canvas" width="640" height="360"></canvas>
            </div>
            <div class="row" style="margin-top:12px">
              <button class="secondary ${setup.mode === "object" ? "active" : ""}" id="mode-object">${t("identifyObject")}</button>
              <button class="secondary ${setup.mode === "gate" ? "active" : ""}" id="mode-gate">${t("drawGate")}</button>
              <button class="secondary" id="clear-selection">${t("clearSelection")}</button>
            </div>
            <div class="setup-fields">
              <label>${t("objectName")}<input id="object-name" value="${setup.objectName}" /></label>
              <label>${t("warehouseLine")}<input id="a-max" type="number" min="0.06" max="0.88" step="0.01" value="${setup.aMax}" /></label>
              <label>${t("truckLine")}<input id="b-min" type="number" min="0.12" max="0.94" step="0.01" value="${setup.bMin}" /></label>
            </div>
            <label class="check"><input id="reverse-direction" type="checkbox" ${setup.reverse ? "checked" : ""} /> ${t("reverseDirection")}</label>
            <div class="row" style="margin-top:12px">
              <button id="test-setup">${t("testDetection")}</button>
              <button class="secondary" id="save-setup">${t("saveConfig")}</button>
            </div>`
          : ""
      }
      <p class="note" id="setup-status">${setupStatusText()}</p>
      ${result}
    </div>`;
}

function bindSetup() {
  const previewForm = document.getElementById("setup-preview-form");
  if (!previewForm) return;
  previewForm.onsubmit = onSetupPreview;
  const canvas = document.getElementById("setup-canvas");
  if (!canvas) return;
  drawSetup();
  canvas.onpointerdown = onCanvasDown;
  canvas.onpointermove = onCanvasMove;
  canvas.onpointerup = onCanvasUp;
  document.getElementById("mode-object").onclick = () => {
    state.setup.mode = "object";
    render();
  };
  document.getElementById("mode-gate").onclick = () => {
    state.setup.mode = "gate";
    render();
  };
  document.getElementById("clear-selection").onclick = () => {
    state.setup.reference = null;
    state.setup.draft = null;
    render();
  };
  document.getElementById("object-name").onchange = (event) => {
    state.setup.objectName = event.target.value.trim() || "sack";
  };
  document.getElementById("a-max").onchange = (event) => {
    state.setup.aMax = Number(event.target.value);
    drawSetup();
  };
  document.getElementById("b-min").onchange = (event) => {
    state.setup.bMin = Number(event.target.value);
    drawSetup();
  };
  document.getElementById("reverse-direction").onchange = (event) => {
    state.setup.reverse = event.target.checked;
  };
  document.getElementById("test-setup").onclick = onSetupTest;
  document.getElementById("save-setup").onclick = onSetupSave;
}

function canvasPoint(canvas, event) {
  const rect = canvas.getBoundingClientRect();
  return {
    x: Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width)),
    y: Math.min(1, Math.max(0, (event.clientY - rect.top) / rect.height)),
  };
}

function onCanvasDown(event) {
  const canvas = event.currentTarget;
  canvas.setPointerCapture(event.pointerId);
  const point = canvasPoint(canvas, event);
  if (state.setup.mode === "gate") {
    if (Math.abs(point.x - state.setup.aMax) <= Math.abs(point.x - state.setup.bMin)) {
      state.setup.aMax = Number(point.x.toFixed(3));
    } else {
      state.setup.bMin = Number(point.x.toFixed(3));
    }
    drawSetup();
    return;
  }
  state.setup.draft = { x: point.x, y: point.y, w: 0, h: 0, originX: point.x, originY: point.y };
}

function onCanvasMove(event) {
  if (!state.setup.draft || state.setup.mode !== "object") return;
  const point = canvasPoint(event.currentTarget, event);
  const originX = state.setup.draft.originX;
  const originY = state.setup.draft.originY;
  state.setup.draft = {
    originX,
    originY,
    x: Math.min(originX, point.x),
    y: Math.min(originY, point.y),
    w: Math.abs(point.x - originX),
    h: Math.abs(point.y - originY),
  };
  drawSetup();
}

function onCanvasUp() {
  if (!state.setup.draft) return;
  if (state.setup.draft.w > 0.02 && state.setup.draft.h > 0.02) {
    state.setup.reference = {
      x: state.setup.draft.x,
      y: state.setup.draft.y,
      w: state.setup.draft.w,
      h: state.setup.draft.h,
    };
  }
  state.setup.draft = null;
  render();
}

function drawSetup() {
  const canvas = document.getElementById("setup-canvas");
  if (!canvas || !state.setup.frame) return;
  const image = new Image();
  image.onload = () => {
    canvas.width = image.width;
    canvas.height = image.height;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(image, 0, 0);
    const aX = state.setup.aMax * canvas.width;
    const bX = state.setup.bMin * canvas.width;
    ctx.fillStyle = "rgba(61, 190, 140, 0.16)";
    ctx.fillRect(0, 0, aX, canvas.height);
    ctx.fillStyle = "rgba(224, 161, 74, 0.16)";
    ctx.fillRect(bX, 0, canvas.width - bX, canvas.height);
    ctx.strokeStyle = "#3dbe8c";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(aX, 0);
    ctx.lineTo(aX, canvas.height);
    ctx.stroke();
    ctx.strokeStyle = "#e0a14a";
    ctx.beginPath();
    ctx.moveTo(bX, 0);
    ctx.lineTo(bX, canvas.height);
    ctx.stroke();
    const box = state.setup.draft || state.setup.reference;
    if (box) {
      ctx.strokeStyle = "#7ec8ff";
      ctx.lineWidth = 2;
      ctx.strokeRect(box.x * canvas.width, box.y * canvas.height, box.w * canvas.width, box.h * canvas.height);
    }
  };
  image.src = state.setup.frame;
}

async function onSetupPreview(event) {
  event.preventDefault();
  const file = document.getElementById("setup-file").files[0];
  if (!file) return;
  state.setup.file = file;
  state.setup.fileName = file.name;
  state.setup.statusKind = "opening";
  state.setup.result = null;
  render();
  const body = new FormData();
  body.append("file", file);
  try {
    const preview = await api("/v1/setup/preview", { method: "POST", body });
    state.setup.frame = preview.frame;
    state.setup.statusKind = "preview";
  } catch (error) {
    state.setup.statusKind = "error";
    state.setup.status = error.message;
  }
  render();
}

function setupFormData() {
  const body = new FormData();
  body.append("file", state.setup.file);
  body.append("object_name", state.setup.objectName);
  body.append("a_max", String(state.setup.aMax));
  body.append("b_min", String(state.setup.bMin));
  body.append("reverse_direction", state.setup.reverse ? "true" : "false");
  if (state.setup.reference) body.append("reference_json", JSON.stringify(state.setup.reference));
  return body;
}

async function onSetupTest() {
  if (!state.setup.file) return;
  state.setup.statusKind = "testing";
  render();
  try {
    state.setup.result = await api("/v1/setup/test", { method: "POST", body: setupFormData() });
    state.setup.statusKind = state.setup.result.warning ? "noMatch" : "tested";
  } catch (error) {
    state.setup.statusKind = "error";
    state.setup.status = error.message;
  }
  render();
}

async function onSetupSave() {
  try {
    const saved = await api("/v1/setup/config", {
      method: "POST",
      body: JSON.stringify({
        object_name: state.setup.objectName,
        a_max: state.setup.aMax,
        b_min: state.setup.bMin,
        reverse_direction: state.setup.reverse,
        reference: state.setup.reference,
      }),
    });
    state.setup.saved = true;
    state.setup.objectName = saved.object_name;
    state.setup.statusKind = "saved";
  } catch (error) {
    state.setup.statusKind = "error";
    state.setup.status = error.message;
  }
  render();
}

async function onLogin(event) {
  event.preventDefault();
  const form = new FormData(event.target);
  try {
    state.user = await api("/v1/login", {
      method: "POST",
      body: JSON.stringify({ username: form.get("username"), password: form.get("password") }),
    });
    state.answer = null;
    state.question = "";
    await loadJob("D-104");
    render();
  } catch (error) {
    document.getElementById("login-error").textContent = error.message;
  }
}

function healthLabel(health) {
  const labels = {
    en: { not_connected: "not connected", healthy: "healthy", offline: "offline" },
    ta: { not_connected: "இணைக்கப்படவில்லை", healthy: "நலமாக உள்ளது", offline: "இணைப்பு இல்லை" },
  };
  return labels[state.language][health] || health;
}

function reasonLabel(reason) {
  const labels = {
    en: {
      merged_bags: "merged bags",
      tracking_gap: "tracking gap",
      unclear_crossing: "unclear crossing",
    },
    ta: {
      merged_bags: "இணைந்த மூட்டைகள்",
      tracking_gap: "கண்காணிப்பு இடைவெளி",
      unclear_crossing: "தெளிவற்ற கடப்பு",
    },
  };
  return labels[state.language][reason] || reason;
}

function analyticsPanel(analytics) {
  if (!analytics) return "";
  const deductions = analytics.deductions;
  const motion = analytics.motion;
  const reasons = analytics.pending_reasons.length
    ? analytics.pending_reasons.map((item) => `${reasonLabel(item.reason)} ${item.count}`).join(" · ")
    : t("none");
  const timeline = analytics.timeline
    .map(
      (bucket) =>
        `<div class="timeline-row"><span>+${Math.round(bucket.offset_s / 60)}m</span><b>${bucket.loaded}</b><span>${t("loadedWord")}</span><b>${bucket.returned}</b><span>${t("returnedWord")}</span></div>`,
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
    <p class="note">${t("pendingReasons")}: ${reasons}</p>
    <p class="note">${motion.available ? `${motion.track_count} ${t("tracks").toLowerCase()} · ${motion.detector}` : t("motionMissing")}</p>
    <p class="note">${t("motionRule")}</p>
    ${timeline ? `<h2>${t("timeline")}</h2><div class="timeline">${timeline}</div>` : ""}
  `;
}

function askPreset(question) {
  document.getElementById("question").value = question;
  return onAsk();
}

async function onAsk() {
  const question = document.getElementById("question").value;
  state.question = question;
  const result = await api("/v1/agent/ask", {
    method: "POST",
    body: JSON.stringify({ question, language: state.language, job_id: state.jobId }),
  });
  state.answer = result.answer;
  document.getElementById("answer").textContent = result.answer;
}

async function onReview(eventId, decision) {
  const reason = window.prompt(t("reviewReason"));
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
  status.textContent = t("analyzing");
  try {
    const result = await api("/v1/recordings/import", {
      method: "POST",
      body: new FormData(event.target),
    });
    status.textContent = result.duplicate
      ? `${t("alreadyImported")} ${result.job_id}.`
      : `${t("replayResult")} ${result.job_id}: ${result.summary.loaded} ${t("loadedWord")}, ${result.summary.unloaded} ${t("returnedWord")}, ${result.summary.net} net.`;
    await loadJob(result.job_id);
    render();
  } catch (error) {
    status.textContent = error.message;
  }
}

function formatWhen(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(state.language === "ta" ? "ta-IN" : "en-IN", { timeZone: "Asia/Kolkata" });
}

function lineValue(points, flip, both) {
  const [[ax, ay], [bx, by]] = points;
  const round = (value) => Math.round(value * 10000) / 10000;
  return {
    ax: round(ax),
    ay: round(ay),
    bx: round(bx),
    by: round(by),
    direction: both ? "both" : flip ? "negative" : "positive",
  };
}

function lineReady(points) {
  if (points.length !== 2) return false;
  const [[ax, ay], [bx, by]] = points;
  return Math.hypot(bx - ax, by - ay) >= 0.02;
}

function countView() {
  if (state.view === "count") return countVideoPanel();
  if (state.view === "live") return liveCameraPanel();
  return historyPanel();
}

function modelNote() {
  const model = state.count.model;
  if (!model) return "";
  return `<p class="note">${model.ready ? t("modelReady") : t("modelMissing")}${model.detector ? ` · ${model.detector}` : ""}. ${model.note}</p>`;
}

function countVideoPanel() {
  const job = state.count.job;
  const result = job && job.status === "succeeded"
    ? `<div class="metrics analytics-metrics"><div class="metric"><b>${job.count}</b><span>${t("countResult")}</span></div></div>
       <p class="note">${job.detector || ""}</p>
       <div class="row">
         <a href="${job.files.events_csv}">${t("downloadCsv")}</a>
         <a href="${job.files.report_json}">${t("downloadJson")}</a>
       </div>
       ${job.files.annotated_video ? `<p>${t("annotatedVideo")}</p><video class="count-video" controls src="${job.files.annotated_video}"></video>` : ""}
       <h2>${t("snapshots")}</h2>
       <div class="snap-grid">${state.count.events.map((event) => `<img src="${event.snapshot_url}" alt="bag ${event.seq}" />`).join("")}</div>`
    : "";
  return `
    <section class="panel">
      <h2>${t("countTitle")}</h2>
      <p class="note">${t("countHelp")}</p>
      ${modelNote()}
      <form id="count-upload-form" class="stack">
        <label>${t("recording")}<input type="file" id="count-file" accept=".mp4,.avi,.mov" required /></label>
        <button type="submit">${t("openPreview")}</button>
      </form>
      ${state.count.preview ? `<p class="note">${t("drawLine")}</p>
        <div class="setup-stage line-stage">
          <img id="count-preview" src="${state.count.preview}" alt="" />
          <canvas id="count-canvas"></canvas>
        </div>
        <div class="row" style="margin-top:12px">
          <button class="secondary" id="count-flip">${t("flipArrow")}</button>
          <label class="check"><input id="count-both" type="checkbox" ${state.count.both ? "checked" : ""} /> ${t("bothWays")}</label>
          <button id="count-start" ${canConfigure() ? "" : "disabled"}>${t("startCount")}</button>
          ${job && (job.status === "queued" || job.status === "running") ? `<button class="secondary" id="count-cancel">${t("cancelCount")}</button>` : ""}
        </div>` : ""}
      <p class="note" id="count-status">${state.count.status}</p>
      ${job ? `<p class="note">${job.status} · ${Math.round((job.progress || 0) * 100)}% · ${job.count}</p>` : ""}
      ${result}
    </section>`;
}

function liveCameraPanel() {
  const selected = state.count.cameras.find((camera) => camera.camera_id === state.count.cameraId);
  return `
    <section class="panel">
      <h2>${t("liveTitle")}</h2>
      <p class="note">${t("liveHelp")}</p>
      ${modelNote()}
      ${canConfigure() ? `<form id="camera-form" class="stack">
        <label>${t("cameraName")}<input name="name" required /></label>
        <label>${t("cameraUrl")}<input name="url" placeholder="rtsp:// or http://" required /></label>
        <button type="submit">${t("addCamera")}</button>
      </form>` : ""}
      ${state.count.cameraStatus ? `<p class="note" id="camera-status">${state.count.cameraStatus}</p>` : `<p class="note" id="camera-status" hidden></p>`}
      <div class="row job-switch">
        ${state.count.cameras.map((camera) => `<button class="secondary ${camera.camera_id === state.count.cameraId ? "active" : ""}" data-camera="${camera.camera_id}">${camera.name}</button>`).join("")}
      </div>
      ${state.count.cameras.length ? "" : `<p class="note">${t("noCameras")}</p>`}
      ${selected ? `<div class="metrics analytics-metrics" style="margin-top:12px">
          <div class="metric"><b>${selected.count_total}</b><span>${t("countResult")}</span></div>
          <div class="metric"><b>${selected.state}</b><span>${selected.status}</span></div>
        </div>
        <p class="note">${selected.url}${selected.detector ? ` · ${selected.detector}` : ""}</p>
        <div class="setup-stage line-stage">
          <img id="camera-preview" src="${selected.preview_url}?t=${Date.now()}" alt="" />
          <canvas id="camera-canvas"></canvas>
        </div>
        <div class="row" style="margin-top:12px">
          <button class="secondary" id="camera-flip">${t("flipArrow")}</button>
          <label class="check"><input id="camera-both" type="checkbox" ${state.count.cameraBoth ? "checked" : ""} /> ${t("bothWays")}</label>
          ${canConfigure() ? `<button id="camera-save-line">${t("saveLine")}</button><button class="secondary" id="camera-remove">${t("removeCamera")}</button>` : ""}
        </div>
        <div class="snap-grid">${state.count.cameraEvents.map((event) => event.snapshot_url ? `<img src="${event.snapshot_url}" alt="bag ${event.seq}" />` : "").join("")}</div>` : ""}
    </section>`;
}

function historyPanel() {
  const rows = state.count.history;
  return `
    <section class="panel">
      <h2>${t("historyTitle")}</h2>
      ${rows.length ? rows.map((job) => `<div class="event">
        <span>${job.filename}</span>
        <span>${job.status} · ${job.count} · ${formatWhen(job.finished_utc || job.created_utc)}</span>
        <button class="secondary" data-open-job="${job.job_id}">${t("openHistory")}</button>
      </div>`).join("") : `<p class="note">${t("historyEmpty")}</p>`}
    </section>`;
}

async function refreshCountView() {
  if (!state.user) return;
  state.count.model = await api("/v1/count/model");
  state.count.history = await api("/v1/count/jobs");
  state.count.cameras = await api("/v1/count/cameras");
  if (state.count.cameraId) {
    try {
      state.count.cameraEvents = await api(`/v1/count/cameras/${state.count.cameraId}/events`);
    } catch {
      state.count.cameraEvents = [];
    }
  }
}

function drawLineCanvas(canvas, image, points, flip, both) {
  if (!canvas || !image) return;
  const width = image.clientWidth;
  const height = image.clientHeight;
  canvas.width = width;
  canvas.height = height;
  canvas.style.width = `${width}px`;
  canvas.style.height = `${height}px`;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, width, height);
  const point = (item) => [item[0] * width, item[1] * height];
  for (const item of points) {
    const [x, y] = point(item);
    ctx.fillStyle = "#e11d48";
    ctx.beginPath();
    ctx.arc(x, y, 6, 0, Math.PI * 2);
    ctx.fill();
  }
  if (points.length !== 2) return;
  const [ax, ay] = point(points[0]);
  const [bx, by] = point(points[1]);
  ctx.strokeStyle = "#e11d48";
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(ax, ay);
  ctx.lineTo(bx, by);
  ctx.stroke();
  const mx = (ax + bx) / 2;
  const my = (ay + by) / 2;
  const dx = bx - ax;
  const dy = by - ay;
  const length = Math.hypot(dx, dy) || 1;
  const nx = -dy / length;
  const ny = dx / length;
  const arrow = (sx, sy) => {
    ctx.strokeStyle = "#fde047";
    ctx.fillStyle = "#fde047";
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(mx, my);
    ctx.lineTo(mx + sx * 42, my + sy * 42);
    ctx.stroke();
  };
  if (both || !flip) arrow(nx, ny);
  if (both || flip) arrow(-nx, -ny);
}

function bindLineCanvas(canvas, image, getPoints, setPoints, flip, both) {
  if (!canvas || !image) return;
  const redraw = () => drawLineCanvas(canvas, image, getPoints(), flip(), both());
  image.onload = redraw;
  redraw();
  canvas.onclick = (event) => {
    const rect = canvas.getBoundingClientRect();
    const points = getPoints();
    if (points.length >= 2) points.length = 0;
    points.push([
      Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width)),
      Math.min(1, Math.max(0, (event.clientY - rect.top) / rect.height)),
    ]);
    setPoints(points);
    redraw();
  };
}

function bindCountView() {
  const uploadForm = document.getElementById("count-upload-form");
  if (uploadForm) {
    uploadForm.onsubmit = async (event) => {
      event.preventDefault();
      const file = document.getElementById("count-file").files[0];
      const body = new FormData();
      body.append("file", file);
      try {
        state.count.upload = await api("/v1/count/uploads", { method: "POST", body });
        state.count.preview = state.count.upload.preview_url;
        state.count.points = [];
        state.count.job = null;
        state.count.events = [];
        state.count.status = "";
        render();
      } catch (error) {
        state.count.status = error.message;
        render();
      }
    };
  }
  bindLineCanvas(
    document.getElementById("count-canvas"),
    document.getElementById("count-preview"),
    () => state.count.points,
    (points) => {
      state.count.points = points;
    },
    () => state.count.flip,
    () => state.count.both,
  );
  const flip = document.getElementById("count-flip");
  if (flip) flip.onclick = () => {
    state.count.flip = !state.count.flip;
    state.count.both = false;
    render();
  };
  const both = document.getElementById("count-both");
  if (both) both.onchange = () => {
    state.count.both = both.checked;
    render();
  };
  const start = document.getElementById("count-start");
  if (start) start.onclick = onStartCount;
  const cancel = document.getElementById("count-cancel");
  if (cancel) cancel.onclick = onCancelCount;
  const cameraForm = document.getElementById("camera-form");
  if (cameraForm) {
    cameraForm.onsubmit = async (event) => {
      event.preventDefault();
      const form = new FormData(cameraForm);
      try {
        const camera = await api("/v1/count/cameras", {
          method: "POST",
          body: JSON.stringify({ name: form.get("name"), url: form.get("url") }),
        });
        state.count.cameraId = camera.camera_id;
        state.count.cameraStatus = "";
        await refreshCountView();
        render();
      } catch (error) {
        state.count.cameraStatus = error.message;
        render();
      }
    };
  }
  document.querySelectorAll("[data-camera]").forEach((button) => {
    button.onclick = async () => {
      state.count.cameraId = button.dataset.camera;
      const camera = state.count.cameras.find((item) => item.camera_id === state.count.cameraId);
      if (camera && camera.line) {
        state.count.cameraPoints = [[camera.line.ax, camera.line.ay], [camera.line.bx, camera.line.by]];
        state.count.cameraBoth = camera.line.direction === "both";
        state.count.cameraFlip = camera.line.direction === "negative";
      }
      await refreshCountView();
      render();
    };
  });
  const preview = document.getElementById("camera-preview");
  if (preview) {
    preview.onerror = () => {
      state.count.cameraStatus = t("waitingFrame");
    };
  }
  bindLineCanvas(
    document.getElementById("camera-canvas"),
    preview,
    () => state.count.cameraPoints,
    (points) => {
      state.count.cameraPoints = points;
    },
    () => state.count.cameraFlip,
    () => state.count.cameraBoth,
  );
  const cameraFlip = document.getElementById("camera-flip");
  if (cameraFlip) cameraFlip.onclick = () => {
    state.count.cameraFlip = !state.count.cameraFlip;
    state.count.cameraBoth = false;
    render();
  };
  const cameraBoth = document.getElementById("camera-both");
  if (cameraBoth) cameraBoth.onchange = () => {
    state.count.cameraBoth = cameraBoth.checked;
    render();
  };
  const saveLine = document.getElementById("camera-save-line");
  if (saveLine) saveLine.onclick = async () => {
    if (!lineReady(state.count.cameraPoints)) {
      state.count.cameraStatus = t("drawLine");
      render();
      return;
    }
    try {
      await api(`/v1/count/cameras/${state.count.cameraId}`, {
        method: "PATCH",
        body: JSON.stringify({ line: lineValue(state.count.cameraPoints, state.count.cameraFlip, state.count.cameraBoth) }),
      });
      state.count.cameraStatus = "";
      await refreshCountView();
      render();
    } catch (error) {
      state.count.cameraStatus = error.message;
      render();
    }
  };
  const remove = document.getElementById("camera-remove");
  if (remove) remove.onclick = async () => {
    await api(`/v1/count/cameras/${state.count.cameraId}`, { method: "DELETE" });
    state.count.cameraId = "";
    await refreshCountView();
    render();
  };
  document.querySelectorAll("[data-open-job]").forEach((button) => {
    button.onclick = async () => {
      state.count.job = await api(`/v1/count/jobs/${button.dataset.openJob}`);
      state.count.events = state.count.job.status === "succeeded" ? await api(`/v1/count/jobs/${state.count.job.job_id}/events`) : [];
      state.view = "count";
      render();
    };
  });
  window.clearTimeout(window.countLiveTimer);
  if (state.view === "live" && state.count.cameraId) {
    window.countLiveTimer = window.setTimeout(async () => {
      if (state.view !== "live" || !state.count.cameraId) return;
      await refreshCountView();
      const camera = state.count.cameras.find((item) => item.camera_id === state.count.cameraId);
      const image = document.getElementById("camera-preview");
      if (image && camera) image.src = `${camera.preview_url}?t=${Date.now()}`;
      const metrics = document.querySelectorAll(".count-layout .metric b");
      if (camera && metrics[0]) metrics[0].textContent = camera.count_total;
      if (camera && metrics[1]) metrics[1].textContent = camera.state;
      bindCountViewRefreshOnly(camera);
    }, 1000);
  }
}

function bindCountViewRefreshOnly(camera) {
  const status = document.getElementById("camera-status");
  if (status && camera) status.textContent = camera.status || "";
  const liveStatus = document.getElementById("camera-live-status");
  if (liveStatus && camera) liveStatus.textContent = camera.status || "";
  const tileStatus = document.querySelectorAll(".count-layout .metric span")[1];
  if (tileStatus && camera) tileStatus.textContent = camera.status || "";
  if (state.view === "live" && state.count.cameraId) {
    window.clearTimeout(window.countLiveTimer);
    window.countLiveTimer = window.setTimeout(async () => {
      if (state.view !== "live" || !state.count.cameraId) return;
      await refreshCountView();
      const current = state.count.cameras.find((item) => item.camera_id === state.count.cameraId);
      const image = document.getElementById("camera-preview");
      if (image && current) image.src = `${current.preview_url}?t=${Date.now()}`;
      const metrics = document.querySelectorAll(".count-layout .metric b");
      if (current && metrics[0]) metrics[0].textContent = current.count_total;
      if (current && metrics[1]) metrics[1].textContent = current.state;
      bindCountViewRefreshOnly(current);
    }, 1000);
  }
}

async function onStartCount() {
  if (!state.count.upload || !lineReady(state.count.points)) {
    state.count.status = t("drawLine");
    render();
    return;
  }
  try {
    state.count.job = await api("/v1/count/jobs", {
      method: "POST",
      body: JSON.stringify({
        upload_id: state.count.upload.upload_id,
        line: lineValue(state.count.points, state.count.flip, state.count.both),
        annotate: true,
      }),
    });
    state.count.status = state.count.job.status;
    render();
    await pollCountJob(state.count.job.job_id);
  } catch (error) {
    state.count.status = error.message;
    render();
  }
}

async function pollCountJob(jobId) {
  for (let attempt = 0; attempt < 180; attempt += 1) {
    const job = await api(`/v1/count/jobs/${jobId}`);
    state.count.job = job;
    state.count.status = `${job.status} · ${Math.round((job.progress || 0) * 100)}%`;
    if (job.status === "succeeded") {
      state.count.events = await api(`/v1/count/jobs/${jobId}/events`);
      await refreshCountView();
      render();
      return;
    }
    if (job.status === "failed" || job.status === "cancelled") {
      state.count.status = job.error || job.status;
      render();
      return;
    }
    render();
    await new Promise((resolve) => setTimeout(resolve, 700));
  }
}

async function onCancelCount() {
  if (!state.count.job) return;
  state.count.job = await api(`/v1/count/jobs/${state.count.job.job_id}/cancel`, { method: "POST" });
  state.count.status = state.count.job.status;
  render();
}

boot();
