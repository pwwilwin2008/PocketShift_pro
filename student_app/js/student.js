const API = "";
let token = localStorage.getItem("ps_v23_student_token") || "";
let currentUser = null;
let activeLang = localStorage.getItem("ps_student_lang") || "en";
let qrStream = null;
let qrTimer = null;

function openDrawer() {
  document.getElementById("navDrawer").classList.add("active");
  document.getElementById("drawerBackdrop").classList.add("active");
}
function closeDrawer() {
  document.getElementById("navDrawer").classList.remove("active");
  document.getElementById("drawerBackdrop").classList.remove("active");
}
document.getElementById("hamburgerBtn").addEventListener("click", openDrawer);
document.getElementById("closeDrawerBtn").addEventListener("click", closeDrawer);
document.getElementById("drawerBackdrop").addEventListener("click", closeDrawer);

window.jumpStudentView = function (viewId) {
  document.querySelectorAll(".drawer-item[data-view]").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === viewId);
  });
  document.querySelectorAll(".student-view").forEach((v) => v.classList.add("hidden"));
  document.getElementById(viewId).classList.remove("hidden");
  closeDrawer();
  window.scrollTo({ top: 0, behavior: "smooth" });
};

document.querySelectorAll(".drawer-item[data-view]").forEach((btn) => {
  btn.addEventListener("click", () => jumpStudentView(btn.dataset.view));
});

document.querySelectorAll("#stuSkillChips .tap-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    const inp = document.getElementById("stuSkills");
    const val = chip.dataset.val;
    const parts = inp.value.split(",").map((s) => s.trim()).filter(Boolean);
    if (!parts.includes(val)) parts.push(val);
    inp.value = parts.join(", ");
    chip.classList.add("active");
  });
});

document.querySelectorAll("#stuLocChips .tap-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    document.querySelectorAll("#stuLocChips .tap-chip").forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    document.getElementById("stuLocation").value = chip.dataset.val;
  });
});

document.getElementById("tabNewStu").addEventListener("click", () => {
  document.getElementById("newStudentForm").classList.remove("hidden");
  document.getElementById("returningStudentForm").classList.add("hidden");
  document.getElementById("tabNewStu").classList.add("btn-mnc");
  document.getElementById("tabNewStu").classList.remove("btn-ghost");
  document.getElementById("tabLoginStu").classList.add("btn-ghost");
  document.getElementById("tabLoginStu").classList.remove("btn-mnc");
});

document.getElementById("tabLoginStu").addEventListener("click", () => {
  document.getElementById("returningStudentForm").classList.remove("hidden");
  document.getElementById("newStudentForm").classList.add("hidden");
  document.getElementById("tabLoginStu").classList.add("btn-mnc");
  document.getElementById("tabLoginStu").classList.remove("btn-ghost");
  document.getElementById("tabNewStu").classList.add("btn-ghost");
  document.getElementById("tabNewStu").classList.remove("btn-mnc");
});

async function translateTexts(texts, lang) {
  if (lang === "en" || !texts.length) {
    const out = {};
    texts.forEach((t) => (out[t] = t));
    return out;
  }
  const cacheKey = `ps_v23_i18n_${lang}`;
  let cache = JSON.parse(localStorage.getItem(cacheKey) || "{}");
  const missing = Array.from(new Set(texts.filter((t) => t && !cache[t])));
  if (missing.length) {
    try {
      const res = await fetch(`${API}/api/translate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target_lang: lang, texts: missing }),
      });
      if (res.ok) {
        const data = await res.json();
        cache = { ...cache, ...(data.translations || {}) };
        localStorage.setItem(cacheKey, JSON.stringify(cache));
      }
    } catch (_) {}
  }
  return cache;
}

async function applyPageLanguage(lang, syncServer = true) {
  const targets = Array.from(document.querySelectorAll("button, label, h2, h3, .drawer-item"));
  const originals = [];
  targets.forEach((el) => {
    if (el.children.length === 0) {
      if (!el.dataset.origText) el.dataset.origText = el.textContent.trim();
      if (el.dataset.origText) originals.push(el.dataset.origText);
    }
  });

  if (lang === "en") {
    targets.forEach((el) => {
      if (el.children.length === 0 && el.dataset.origText) el.textContent = el.dataset.origText;
    });
  } else {
    const map = await translateTexts(originals, lang);
    targets.forEach((el) => {
      if (el.children.length === 0 && el.dataset.origText && map[el.dataset.origText]) {
        el.textContent = map[el.dataset.origText];
      }
    });
  }

  if (syncServer && token) {
    fetch(`${API}/api/auth/set-language`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ preferred_lang: lang }),
    }).catch(() => {});
  }
}

async function initGoogleSignIn() {
  try {
    const res = await fetch(`${API}/api/auth/google-config`);
    const cfg = await res.json();
    if (cfg.google_client_id && window.google && window.google.accounts) {
      window.google.accounts.id.initialize({
        client_id: cfg.google_client_id,
        callback: async (response) => {
          const payload = JSON.parse(atob(response.credential.split(".")[1]));
          await submitGoogleLogin({
            role: "student",
            email: payload.email,
            google_sub: payload.sub,
            id_token: response.credential,
            preferred_lang: activeLang,
          });
        },
      });
      window.google.accounts.id.renderButton(document.getElementById("g_id_onload_slot"), {
        theme: "outline",
        size: "large",
        width: 320,
      });
    }
  } catch (_) {}
}

document.getElementById("googleSignInBtn").addEventListener("click", () => {
  document.getElementById("googleModal").classList.add("active");
});
document.getElementById("closeGoogleModalBtn").addEventListener("click", () => {
  document.getElementById("googleModal").classList.remove("active");
});

async function submitGoogleLogin(body) {
  const res = await fetch(`${API}/api/auth/google-signin`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) return alert(data.detail || "Google Sign-In failed");
  token = data.access_token;
  localStorage.setItem("ps_v23_student_token", token);
  currentUser = data.user;
  document.getElementById("googleModal").classList.remove("active");
  renderDashboard();
}

document.getElementById("submitCustomGoogleBtn").addEventListener("click", async () => {
  const email = document.getElementById("customGoogleEmail").value.trim();
  if (!email || !email.includes("@")) return alert("Enter your registered Google email address.");
  await submitGoogleLogin({ role: "student", email, preferred_lang: activeLang });
});

async function initLanguages() {
  try {
    const res = await fetch(`${API}/api/languages`);
    const data = await res.json();
    const sel = document.getElementById("headerLangSelect");
    sel.innerHTML = Object.entries(data.languages || { en: "English" })
      .map(([c, l]) => `<option value="${c}">${l}</option>`)
      .join("");
    sel.value = activeLang;
    if (activeLang !== "en") await applyPageLanguage(activeLang, false);
    sel.addEventListener("change", async (e) => {
      activeLang = e.target.value;
      localStorage.setItem("ps_student_lang", activeLang);
      await applyPageLanguage(activeLang, true);
    });
  } catch (_) {}
}

async function registerStudent() {
  const payload = {
    name: document.getElementById("stuName").value.trim(),
    phone: document.getElementById("stuPhone").value.trim(),
    email: document.getElementById("stuEmail").value.trim(),
    institution_type: document.getElementById("stuInstitution").value,
    skills: document.getElementById("stuSkills").value.trim(),
    location: document.getElementById("stuLocation").value.trim(),
    preferred_lang: activeLang,
  };
  if (!payload.name || !payload.phone || !payload.skills || !payload.location) {
    return alert("Please fill in your name, phone, skills, and location.");
  }
  const res = await fetch(`${API}/api/auth/student-register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) return alert(data.detail || "Registration failed");
  token = data.access_token;
  localStorage.setItem("ps_v23_student_token", token);
  currentUser = data.user;
  renderDashboard();
}

async function loginStudent() {
  const payload = {
    name: document.getElementById("loginStuName").value.trim(),
    phone: document.getElementById("loginStuPhone").value.trim(),
    preferred_lang: activeLang,
  };
  if (!payload.name || !payload.phone) return alert("Enter registered name and phone.");
  const res = await fetch(`${API}/api/auth/student-login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) return alert(data.detail || "Login failed");
  token = data.access_token;
  localStorage.setItem("ps_v23_student_token", token);
  currentUser = data.user;
  renderDashboard();
}

async function loadProfile() {
  if (!token) return;
  const res = await fetch(`${API}/api/auth/me`, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) {
    localStorage.removeItem("ps_v23_student_token");
    token = "";
    return;
  }
  const data = await res.json();
  if (data.user?.role !== "student") return;
  currentUser = data.user;
  renderDashboard();
}

function renderDashboard() {
  document.getElementById("registerSection").classList.add("hidden");
  document.getElementById("dashboardSection").classList.remove("hidden");
  document.getElementById("openKycBtn").classList.remove("hidden");
  document.getElementById("logoutBtn").classList.remove("hidden");

  document.getElementById("stuHeaderName").textContent = `${currentUser.name} • ${currentUser.institution_type}`;
  document.getElementById("stuHeaderMeta").textContent =
    `📍 ${currentUser.location} • Pass: ${currentUser.registration_fee_paid ? "✅ Active" : "⚠️ ₹100"} • KYC: ${currentUser.kyc_verified ? "✅ Verified" : "⚠️ Required"}`;

  if (currentUser.registration_fee_paid) document.getElementById("payFeeBtn").classList.add("hidden");
  if (currentUser.kyc_verified) document.getElementById("kycTriggerBtn").classList.add("hidden");

  loadWallet();
  loadOfflineShifts();
  loadOnlineShifts();
  loadMyShifts();
}

function vacancyCardHtml(s) {
  const isOnline = s.job_mode === "online";
  return `
    <div class="vacancy-card ${isOnline ? "online" : ""} ${s.is_urgent_sos ? "sos" : ""}">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
        <strong style="font-size:1.05rem;">${s.title}</strong>
        <span style="font-weight:800; color:#6EE7B7; font-size:1.12rem;">₹${s.pay_amount}</span>
      </div>
      <div style="margin:8px 0;">
        ${isOnline ? `<span class="tag tag-online">ONLINE</span>` : `<span class="tag tag-amber">OFFLINE</span>`}
        ${s.is_urgent_sos ? `<span class="tag tag-rose">URGENT</span>` : ""}
        <span class="tag">📍 ${s.location}</span>
        ${!isOnline ? `<span class="tag">📅 ${s.shift_date} • ${s.shift_time}</span>` : `<span class="tag tag-online">${s.shift_time}</span>`}
        <span class="tag tag-emerald">👥 ${s.applicant_count || 0} Applied</span>
      </div>
      <p style="font-size:0.89rem; color:var(--text-secondary); margin-bottom:12px;">${s.description}</p>
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <small style="color:var(--text-muted);">🏢 ${s.shopkeeper_name}</small>
        <button class="btn ${isOnline ? "btn-violet" : "btn-amber"}" onclick="applyShift(${s.id})">Apply Now</button>
      </div>
    </div>
  `;
}

async function loadOfflineShifts() {
  const loc = document.getElementById("searchOffLoc").value.trim();
  const role = document.getElementById("searchOffRole").value.trim();
  const params = new URLSearchParams({ job_mode: "offline" });
  if (loc) params.set("q_location", loc);
  if (role) params.set("q_needed", role);
  const res = await fetch(`${API}/api/shifts/open?${params.toString()}`);
  const data = await res.json();
  const list = data.shifts || [];
  document.getElementById("offlineShiftsList").innerHTML = list.length
    ? list.map(vacancyCardHtml).join("")
    : `<p style="color:var(--text-muted);">No open offline vacancies right now.</p>`;
}

async function loadOnlineShifts() {
  const role = document.getElementById("searchOnRole").value.trim();
  const params = new URLSearchParams({ job_mode: "online" });
  if (role) params.set("q_needed", role);
  const res = await fetch(`${API}/api/shifts/open?${params.toString()}`);
  const data = await res.json();
  const list = data.shifts || [];
  document.getElementById("onlineShiftsList").innerHTML = list.length
    ? list.map(vacancyCardHtml).join("")
    : `<p style="color:var(--text-muted);">No open online vacancies right now.</p>`;
}

window.applyShift = async function (shiftId) {
  if (!currentUser.registration_fee_paid) return alert("Please activate your ₹100 Student Pass first.");
  if (!currentUser.kyc_verified) {
    document.getElementById("kycModal").classList.add("active");
    return alert("Complete Single-ID KYC first.");
  }
  const res = await fetch(`${API}/api/shifts/${shiftId}/apply`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ note: "Available and ready." }),
  });
  const data = await res.json();
  alert(data.message || data.detail);
  loadOfflineShifts();
  loadOnlineShifts();
  loadMyShifts();
};

async function loadMyShifts() {
  const res = await fetch(`${API}/api/shifts/my-student-shifts`, { headers: { Authorization: `Bearer ${token}` } });
  const data = await res.json();
  const list = data.my_shifts || [];
  document.getElementById("myShiftsList").innerHTML = list.length
    ? list.map((s) => `
      <div class="vacancy-card ${s.job_mode === "online" ? "online" : ""}">
        <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px;">
          <strong>${s.title} — ₹${s.pay_amount}</strong>
          <span class="tag ${s.application_status === "accepted" ? "tag-emerald" : ""}">${s.application_status.toUpperCase()} (${s.status})</span>
        </div>
        <p style="font-size:0.85rem; color:var(--text-muted); margin:6px 0;">
          ${s.shopkeeper_name} • ${s.job_mode === "online" ? "Online" : `${s.location} • ${s.shift_date}`}
        </p>
        ${s.application_status === "accepted" && s.status === "assigned" ? `
          <div style="margin-top:8px; display:flex; gap:8px; max-width:340px;">
            <input id="otp_${s.id}" type="text" placeholder="4-digit OTP" />
            <button class="btn btn-emerald" onclick="verifyOtp(${s.id})">Verify</button>
          </div>
        ` : ""}
      </div>
    `).join("")
    : `<p style="color:var(--text-muted);">No applications yet.</p>`;
}

window.verifyOtp = async function (shiftId) {
  const otp = document.getElementById(`otp_${shiftId}`).value.trim();
  const res = await fetch(`${API}/api/shifts/${shiftId}/verify-arrival-otp`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ otp }),
  });
  const data = await res.json();
  alert(data.message || data.detail);
  loadMyShifts();
};

async function loadWallet() {
  const res = await fetch(`${API}/api/payments/wallet`, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) return;
  const data = await res.json();
  currentUser = data.user;
  const bal = Number(currentUser.wallet_balance || 0);
  const goal = Math.max(100, Number(currentUser.pocket_goal || 3000));
  const pct = Math.min(100, Math.round((bal / goal) * 100));

  document.getElementById("walletBalanceDisplay").textContent = `₹${bal.toFixed(2)}`;
  document.getElementById("walletUpiIdDisplay").textContent = `UPI ID: ${currentUser.upi_id}`;
  document.getElementById("goalProgressText").textContent = `Pocket Goal: ₹${bal.toFixed(0)} / ₹${goal.toFixed(0)} (${pct}%)`;
  document.getElementById("goalProgressFill").style.width = `${pct}%`;

  const txs = data.transactions || [];
  document.getElementById("walletTxList").innerHTML = txs.length
    ? txs.map((t) => `
      <div class="tx-row">
        <div>
          <strong>${t.title}</strong>
          <div style="font-size:0.78rem; color:var(--text-muted);">${t.upi_handle || ""} • ${t.created_at}</div>
        </div>
        <strong style="color:${t.tx_type === "credit" ? "#6EE7B7" : "#FDA4AF"};">${t.tx_type === "credit" ? "+" : "-"}₹${Number(t.amount).toFixed(0)}</strong>
      </div>
    `).join("")
    : `<small style="color:var(--text-muted);">No transactions yet.</small>`;
}

function applyQrText(raw) {
  const txt = (raw || "").trim();
  if (txt.toLowerCase().startsWith("upi://")) {
    try {
      const u = new URL(txt);
      const pa = u.searchParams.get("pa") || "";
      const am = u.searchParams.get("am") || "";
      if (pa) document.getElementById("qrScannedUpi").value = pa;
      if (am) document.getElementById("qrScannedAmount").value = am;
      document.getElementById("qrStatusText").textContent = `QR detected: ${pa}`;
      return;
    } catch (_) {}
  }
  if (txt.includes("@")) {
    document.getElementById("qrScannedUpi").value = txt;
    document.getElementById("qrStatusText").textContent = `UPI ID detected: ${txt}`;
  }
}

async function openQrScanner() {
  document.getElementById("qrScannerModal").classList.add("active");
  const statusEl = document.getElementById("qrStatusText");
  const video = document.getElementById("qrVideo");

  if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    try {
      qrStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
      video.srcObject = qrStream;
      await video.play();
      statusEl.textContent = "Camera active — point at QR code";

      if ("BarcodeDetector" in window) {
        const detector = new window.BarcodeDetector({ formats: ["qr_code"] });
        qrTimer = setInterval(async () => {
          try {
            const codes = await detector.detect(video);
            if (codes.length > 0 && codes[0].rawValue) applyQrText(codes[0].rawValue);
          } catch (_) {}
        }, 500);
      }
    } catch (_) {
      statusEl.textContent = "Camera unavailable — upload QR image or enter UPI ID below.";
    }
  } else {
    statusEl.textContent = "Upload QR image or enter UPI ID below.";
  }
}

function closeQrScanner() {
  document.getElementById("qrScannerModal").classList.remove("active");
  if (qrTimer) clearInterval(qrTimer);
  if (qrStream) {
    qrStream.getTracks().forEach((t) => t.stop());
    qrStream = null;
  }
}

document.getElementById("qrFileInput").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file || !("BarcodeDetector" in window)) return;
  try {
    const bmp = await createImageBitmap(file);
    const detector = new window.BarcodeDetector({ formats: ["qr_code"] });
    const codes = await detector.detect(bmp);
    if (codes.length > 0 && codes[0].rawValue) applyQrText(codes[0].rawValue);
  } catch (_) {}
});

document.getElementById("openQrScannerBtn").addEventListener("click", openQrScanner);
document.getElementById("quickQrPayBtn").addEventListener("click", openQrScanner);
document.getElementById("closeQrModalBtn").addEventListener("click", closeQrScanner);

document.getElementById("confirmQrPayBtn").addEventListener("click", async () => {
  const recipient_upi_id = document.getElementById("qrScannedUpi").value.trim();
  const amount = parseFloat(document.getElementById("qrScannedAmount").value || "0");
  const res = await fetch(`${API}/api/payments/wallet/send-upi`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ recipient_upi_id, amount, note: "QR Code Payment" }),
  });
  const data = await res.json();
  if (!res.ok) return alert(data.detail || "Payment failed");
  alert(data.message);
  closeQrScanner();
  loadWallet();
});

document.getElementById("payFeeBtn").addEventListener("click", async () => {
  const oRes = await fetch(`${API}/api/payments/gateway/create-order`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ purpose: "activation_100", amount: 100 }),
  });
  const oData = await oRes.json();
  const vRes = await fetch(`${API}/api/payments/gateway/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ order_id: oData.order_id, purpose: "activation_100", amount: 100 }),
  });
  const data = await vRes.json();
  if (!vRes.ok) return alert(data.detail);
  alert(data.message);
  currentUser = data.user;
  renderDashboard();
});

document.getElementById("openAddUpiBtn").addEventListener("click", () => document.getElementById("addUpiModal").classList.add("active"));
document.getElementById("closeAddUpiBtn").addEventListener("click", () => document.getElementById("addUpiModal").classList.remove("active"));
document.getElementById("confirmAddUpiBtn").addEventListener("click", async () => {
  const amount = parseFloat(document.getElementById("addUpiAmount").value || "0");
  const upi_app = document.getElementById("upiAppSelect").value;
  const sender_upi_id = document.getElementById("addUpiHandle").value.trim();
  const oRes = await fetch(`${API}/api/payments/gateway/create-order`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ purpose: "wallet_topup", amount, upi_app, sender_upi_id }),
  });
  const oData = await oRes.json();
  const vRes = await fetch(`${API}/api/payments/gateway/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ order_id: oData.order_id, purpose: "wallet_topup", amount, upi_app, sender_upi_id }),
  });
  const data = await vRes.json();
  if (!vRes.ok) return alert(data.detail);
  alert(data.message);
  document.getElementById("addUpiModal").classList.remove("active");
  loadWallet();
});

document.getElementById("openSendUpiBtn").addEventListener("click", () => document.getElementById("sendUpiModal").classList.add("active"));
document.getElementById("closeSendUpiBtn").addEventListener("click", () => document.getElementById("sendUpiModal").classList.remove("active"));
document.getElementById("confirmSendUpiBtn").addEventListener("click", async () => {
  const recipient_upi_id = document.getElementById("sendUpiId").value.trim();
  const amount = parseFloat(document.getElementById("sendUpiAmount").value || "0");
  const note = document.getElementById("sendUpiNote").value.trim();
  const res = await fetch(`${API}/api/payments/wallet/send-upi`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ recipient_upi_id, amount, note }),
  });
  const data = await res.json();
  if (!res.ok) return alert(data.detail);
  alert(data.message);
  document.getElementById("sendUpiModal").classList.remove("active");
  loadWallet();
});

document.getElementById("editGoalBtn").addEventListener("click", async () => {
  const val = prompt("Pocket Money Goal (₹):", String(currentUser.pocket_goal || 3000));
  if (!val) return;
  const res = await fetch(`${API}/api/payments/wallet/set-goal`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ pocket_goal: parseFloat(val) }),
  });
  const data = await res.json();
  if (!res.ok) return alert(data.detail);
  loadWallet();
});

document.getElementById("openKycBtn").addEventListener("click", () => document.getElementById("kycModal").classList.add("active"));
document.getElementById("kycTriggerBtn").addEventListener("click", () => document.getElementById("kycModal").classList.add("active"));
document.getElementById("closeKycBtn").addEventListener("click", () => document.getElementById("kycModal").classList.remove("active"));
document.getElementById("saveKycBtn").addEventListener("click", async () => {
  const aadhaar_number = document.getElementById("kycAadhaar").value.trim();
  const pan_number = document.getElementById("kycPan").value.trim();
  const driving_license = document.getElementById("kycDl").value.trim();
  const res = await fetch(`${API}/api/auth/kyc-update`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ aadhaar_number, pan_number, driving_license }),
  });
  const data = await res.json();
  if (!res.ok) {
    const errMsg = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail;
    return alert(errMsg || "KYC validation failed");
  }
  alert(data.message);
  currentUser = data.user;
  document.getElementById("kycModal").classList.remove("active");
  renderDashboard();
});

document.getElementById("completeRegBtn").addEventListener("click", registerStudent);
document.getElementById("loginStuBtn").addEventListener("click", loginStudent);
document.getElementById("btnSearchOffline").addEventListener("click", loadOfflineShifts);
document.getElementById("btnSearchOnline").addEventListener("click", loadOnlineShifts);
document.getElementById("logoutBtn").addEventListener("click", () => {
  localStorage.removeItem("ps_v23_student_token");
  location.reload();
});

initLanguages();
initGoogleSignIn();
loadProfile();
