const API = "";
let token = localStorage.getItem("ps_v23_shop_token") || "";
let currentUser = null;
let activeLang = localStorage.getItem("ps_shop_lang") || "en";

const offDateInput = document.getElementById("offDate");
if (offDateInput) offDateInput.value = new Date().toISOString().split("T")[0];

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

window.switchMerchantView = function (viewId) {
  document.querySelectorAll(".drawer-item[data-view]").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === viewId);
  });
  document.querySelectorAll(".merchant-view").forEach((v) => v.classList.add("hidden"));
  document.getElementById(viewId).classList.remove("hidden");
  if (viewId === "viewApplicants") loadMyPostedShifts();
  closeDrawer();
};

document.querySelectorAll(".drawer-item[data-view]").forEach((btn) => {
  btn.addEventListener("click", () => switchMerchantView(btn.dataset.view));
});

function bindChips(containerId, targetInputId) {
  document.querySelectorAll(`#${containerId} .tap-chip`).forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(`#${containerId} .tap-chip`).forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      document.getElementById(targetInputId).value = chip.dataset.val;
    });
  });
}
bindChips("offRoleChips", "offTitle");
bindChips("offPayChips", "offPay");
bindChips("offLocChips", "offLocation");
bindChips("onRoleChips", "onTitle");
bindChips("onPayChips", "onPay");

async function translateTextsMnc(texts, lang) {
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

async function applyPageLanguageMnc(lang, syncServer = true) {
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
    const map = await translateTextsMnc(originals, lang);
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
            role: "shopkeeper",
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

document.getElementById("googleMerchantBtn").addEventListener("click", () => {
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
  localStorage.setItem("ps_v23_shop_token", token);
  currentUser = data.user;
  document.getElementById("googleModal").classList.remove("active");
  renderDashboard();
}

document.getElementById("submitMerchantGoogleBtn").addEventListener("click", async () => {
  const email = document.getElementById("gMerchEmail").value.trim();
  if (!email || !email.includes("@")) return alert("Enter your registered Google email.");
  await submitGoogleLogin({ role: "shopkeeper", email, preferred_lang: activeLang });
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
    if (activeLang !== "en") await applyPageLanguageMnc(activeLang, false);
    sel.addEventListener("change", async (e) => {
      activeLang = e.target.value;
      localStorage.setItem("ps_shop_lang", activeLang);
      await applyPageLanguageMnc(activeLang, true);
    });
  } catch (_) {}
}

document.getElementById("merchantLoginBtn").addEventListener("click", async () => {
  const payload = {
    business_name: document.getElementById("shopBizName").value.trim(),
    name: document.getElementById("shopOwnerName").value.trim(),
    phone: document.getElementById("shopPhone").value.trim(),
    email: document.getElementById("shopEmail").value.trim(),
    location: document.getElementById("shopLocation").value.trim(),
    preferred_lang: activeLang,
  };
  if (!payload.business_name || !payload.name || !payload.phone) {
    return alert("Enter business name, owner name, and phone number.");
  }
  const res = await fetch(`${API}/api/auth/merchant-entry`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) return alert(data.detail || "Login failed");
  token = data.access_token;
  localStorage.setItem("ps_v23_shop_token", token);
  currentUser = data.user;
  renderDashboard();
});

async function loadProfile() {
  if (!token) return;
  const res = await fetch(`${API}/api/auth/me`, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) {
    localStorage.removeItem("ps_v23_shop_token");
    token = "";
    return;
  }
  const data = await res.json();
  if (data.user?.role !== "shopkeeper") return;
  currentUser = data.user;
  renderDashboard();
}

function renderDashboard() {
  document.getElementById("authSection").classList.add("hidden");
  document.getElementById("dashboardSection").classList.remove("hidden");
  document.getElementById("openKycBtn").classList.remove("hidden");
  document.getElementById("logoutBtn").classList.remove("hidden");

  if (!document.getElementById("offLocation").value && currentUser.location) {
    document.getElementById("offLocation").value = currentUser.location;
  }

  document.getElementById("shopWelcome").textContent = `${currentUser.business_name || currentUser.name}`;
  document.getElementById("shopMeta").textContent =
    `${currentUser.name} • 📍 ${currentUser.location} • KYC: ${currentUser.kyc_verified ? "✅ Verified" : "⚠️ Required"}`;
  loadMyPostedShifts();
}

async function createVacancy(payload) {
  if (!currentUser.kyc_verified) {
    document.getElementById("kycModal").classList.add("active");
    return alert("Complete Single-ID KYC before publishing vacancies.");
  }
  const res = await fetch(`${API}/api/shifts/create`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) return alert(data.detail || "Failed to publish");
  alert(data.message);
  loadMyPostedShifts();
}

document.getElementById("publishOfflineBtn").addEventListener("click", async () => {
  const title = document.getElementById("offTitle").value.trim();
  const pay_amount = parseFloat(document.getElementById("offPay").value || "0");
  const location = document.getElementById("offLocation").value.trim();
  const shift_date = document.getElementById("offDate").value;
  const shift_time = document.getElementById("offTime").value.trim() || "9:00 AM - 5:00 PM";
  const description = document.getElementById("offDesc").value.trim() || "On-site shift work.";
  const is_urgent_sos = document.getElementById("offSos").checked;

  if (!title || pay_amount <= 0 || !location || !shift_date) {
    return alert("Enter offline job title, pay amount, location, and shift date.");
  }
  await createVacancy({
    job_mode: "offline",
    title,
    category: title,
    pay_amount,
    location,
    shift_date,
    shift_time,
    description,
    is_urgent_sos,
  });
  document.getElementById("offTitle").value = "";
  document.getElementById("offDesc").value = "";
});

document.getElementById("publishOnlineBtn").addEventListener("click", async () => {
  const title = document.getElementById("onTitle").value.trim();
  const pay_amount = parseFloat(document.getElementById("onPay").value || "0");
  const shift_time = document.getElementById("onTime").value.trim() || "Flexible Online Delivery";
  const description = document.getElementById("onDesc").value.trim() || "Remote online work.";

  if (!title || pay_amount <= 0) {
    return alert("Enter online job title and pay amount.");
  }
  await createVacancy({
    job_mode: "online",
    title,
    category: title,
    pay_amount,
    location: "Remote / Online",
    shift_date: null,
    shift_time,
    description,
    is_urgent_sos: false,
  });
  document.getElementById("onTitle").value = "";
  document.getElementById("onDesc").value = "";
});

async function loadMyPostedShifts() {
  const res = await fetch(`${API}/api/shifts/my-posted`, { headers: { Authorization: `Bearer ${token}` } });
  const data = await res.json();
  const shifts = data.shifts || [];
  document.getElementById("myPostedShifts").innerHTML = shifts.length
    ? shifts.map((s) => `
      <div class="vacancy-card ${s.job_mode === "online" ? "online" : ""} ${s.is_urgent_sos ? "sos" : ""}">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div>
            ${s.job_mode === "online" ? `<span class="tag tag-online">ONLINE</span>` : `<span class="tag tag-amber">OFFLINE</span>`}
            <strong>${s.title} — ₹${s.pay_amount}</strong>
          </div>
          <span class="tag ${s.status === "open" ? "tag-emerald" : "tag-amber"}">${s.status.toUpperCase()}</span>
        </div>
        <p style="font-size:0.84rem; color:var(--text-muted); margin:6px 0;">
          ${s.job_mode === "online" ? `Remote • ${s.shift_time}` : `📍 ${s.location} • 📅 ${s.shift_date} • ${s.shift_time}`}
        </p>
        ${s.start_otp ? `<p style="font-weight:700; color:#67E8F9; margin:4px 0;">Check-In OTP: ${s.start_otp}</p>` : ""}
        ${(s.status === "assigned" || s.status === "in_progress") ? `
          <button class="btn btn-emerald" style="margin-top:6px;" onclick="completeShift(${s.id})">Complete & Pay Student</button>
        ` : ""}

        <div style="margin-top:10px; border-top:1px solid var(--border-subtle); padding-top:10px;">
          <strong style="font-size:0.85rem;">Applicants (${s.applicants.length}):</strong>
          ${s.applicants.map((a) => `
            <div style="margin-top:8px; padding:11px; background:rgba(6,9,19,0.6); border-radius:11px; border:1px solid var(--border-subtle);">
              <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                <div>
                  <strong>${a.student_name}</strong> (${a.institution_type}) ${a.kyc_verified ? "✅ KYC" : ""}
                  <div style="font-size:0.82rem; color:var(--text-muted);">Skills: ${a.skills} • Masked: ${a.masked_phone}</div>
                  ${a.screening_note ? `<div style="font-size:0.8rem; color:#6EE7B7; margin-top:2px;">Note: ${a.screening_note}</div>` : ""}
                </div>
                <div style="display:flex; gap:6px; align-items:center; flex-wrap:wrap;">
                  <button class="btn btn-violet" onclick="startMaskedCall(${a.application_id})">Masked Call</button>
                  <a href="tel:${a.student_phone}" class="btn btn-sky">Direct Call</a>
                  <button class="btn btn-ghost" onclick="addScreeningNote(${a.application_id}, '${(a.screening_note || "").replace(/'/g, "")}')">Note</button>
                  ${a.status === "pending" && s.status === "open"
                    ? `<button class="btn btn-emerald" onclick="acceptApplicant(${a.application_id})">Approve</button>`
                    : `<span class="tag">${a.status.toUpperCase()}</span>`}
                </div>
              </div>
            </div>
          `).join("")}
        </div>
      </div>
    `).join("")
    : `<p style="color:var(--text-muted);">No vacancies posted yet.</p>`;
}

window.startMaskedCall = async function (appId) {
  const res = await fetch(`${API}/api/rtc/masked-call/${appId}`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await res.json();
  alert(data.message || data.detail);
};

window.addScreeningNote = async function (appId, existing) {
  const note = prompt("Screening note:", existing || "");
  if (note === null) return;
  await fetch(`${API}/api/shifts/applications/${appId}/screening-note`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ screening_note: note }),
  });
  loadMyPostedShifts();
};

window.acceptApplicant = async function (appId) {
  const res = await fetch(`${API}/api/shifts/applications/${appId}/accept`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await res.json();
  alert(data.message || data.detail);
  loadMyPostedShifts();
};

window.completeShift = async function (shiftId) {
  const res = await fetch(`${API}/api/shifts/${shiftId}/complete`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await res.json();
  alert(data.message || data.detail);
  loadMyPostedShifts();
};

document.getElementById("openKycBtn").addEventListener("click", () => document.getElementById("kycModal").classList.add("active"));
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

document.getElementById("logoutBtn").addEventListener("click", () => {
  localStorage.removeItem("ps_v23_shop_token");
  location.reload();
});

initLanguages();
initGoogleSignIn();
loadProfile();
