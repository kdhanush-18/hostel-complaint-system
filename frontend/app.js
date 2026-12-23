const API_BASE = "";

function getToken() {
  return localStorage.getItem("hcms_token");
}

function getUser() {
  try {
    const raw = localStorage.getItem("hcms_user");
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function saveSession(token, user) {
  localStorage.setItem("hcms_token", token);
  localStorage.setItem("hcms_user", JSON.stringify(user));
}

function clearSession() {
  localStorage.removeItem("hcms_token");
  localStorage.removeItem("hcms_user");
}

function redirectByRole(role) {
  if (role === "warden") {
    window.location.href = "/warden_dashboard.html";
  } else {
    window.location.href = "/student_dashboard.html";
  }
}

async function apiFetch(path, options = {}) {
  const token = getToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && document.body.dataset.page) {
    clearSession();
    window.location.href = "/login.html";
    throw new Error("Session expired");
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

function showAlert(elementId, message, type = "error") {
  const el = document.getElementById(elementId);
  if (!el) return;
  el.textContent = message;
  el.className = `alert ${type === "success" ? "alert-success" : "alert-error"}`;
  el.classList.remove("hidden");
}

function hideAlert(elementId) {
  const el = document.getElementById(elementId);
  if (el) el.classList.add("hidden");
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

function formatDateTime(val) {
  if (!val) return "—";
  const normalized = String(val).includes("T") ? String(val) : String(val).replace(" ", "T") + "Z";
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return String(val);
  return date.toLocaleString();
}

function statusBadgeClass(status) {
  switch (status) {
    case "Resolved":
      return "badge-resolved";
    case "Escalated":
      return "badge-escalated";
    case "Awaiting Warden Approval":
      return "badge-awaiting";
    case "In Progress":
      return "badge-progress";
    case "Assigned":
      return "badge-assigned";
    default:
      return "";
  }
}

function priorityBadgeClass(priority) {
  if (priority === "High") return "badge-high";
  if (priority === "Medium") return "badge-medium";
  if (priority === "Low") return "badge-low";
  return "";
}

function bind3DTilt(root = document) {
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const coarsePointer = window.matchMedia("(pointer: coarse)").matches;
  if (reducedMotion || coarsePointer || window.innerWidth < 768) return;

  root.querySelectorAll(".card-3d").forEach((card) => {
    if (card.dataset.tiltBound === "1") return;
    card.dataset.tiltBound = "1";
    card.addEventListener("mousemove", (e) => {
      const rect = card.getBoundingClientRect();
      const x = (e.clientX - rect.left) / rect.width - 0.5;
      const y = (e.clientY - rect.top) / rect.height - 0.5;
      card.style.transform =
        `perspective(1000px) rotateX(${(-y * 8).toFixed(2)}deg) ` +
        `rotateY(${(x * 8).toFixed(2)}deg) translateZ(6px)`;
    });
    card.addEventListener("mouseleave", () => {
      card.style.transform =
        "perspective(1000px) rotateX(0deg) rotateY(0deg) translateZ(0px)";
    });
  });
}

function renderTracker(complaint) {
  const status = typeof complaint === "string" ? complaint : complaint.status;
  const hasCategory = typeof complaint === "object" && Boolean(complaint.category);
  const wasEscalated =
    status === "Escalated" ||
    (typeof complaint === "object" && Boolean(complaint.escalated_to_warden));

  const middleStep =
    status === "Awaiting Warden Approval" ? "Awaiting Approval" : "Assigned";
  const steps = [
    "Submitted",
    "Classified",
    middleStep,
    "In Progress",
    "Escalated",
    "Resolved",
  ];

  const getStepClass = (step, idx) => {
    let cls = "step-pill";
    if (status === "Submitted") {
      return idx === 0 ? `${cls} current` : cls;
    }
    if (status === "Awaiting Warden Approval") {
      if (idx <= 1) return `${cls} done`;
      if (idx === 2) return `${cls} awaiting`;
      return cls;
    }
    if (status === "Assigned") {
      if (idx <= 1) return `${cls} done`;
      if (idx === 2) return `${cls} current`;
      return cls;
    }
    if (status === "In Progress") {
      if (idx <= 2) return `${cls} done`;
      if (idx === 3) return `${cls} current`;
      return cls;
    }
    if (status === "Escalated") {
      if (idx <= 3) return `${cls} done`;
      if (idx === 4) return `${cls} escalated`;
      return cls;
    }
    if (status === "Resolved") {
      if (idx === 4 && !wasEscalated) return `${cls} skipped`;
      return `${cls} done`;
    }
    if (hasCategory && idx === 1) return `${cls} done`;
    return cls;
  };

  return `<div class="pipeline-3d">${steps
    .map((step, idx) => {
      const cls = getStepClass(step, idx);
      const arrow = idx < steps.length - 1 ? `<span class="step-arrow">→</span>` : "";
      return `<span class="${cls}"><span class="step-num">${idx + 1}</span>${escapeHtml(step)}</span>${arrow}`;
    })
    .join("")}</div>`;
}

/* ==================== Modal ==================== */
function initModal() {
  const modal = document.getElementById("logs-modal");
  const closeBtn = document.getElementById("close-modal-btn");
  const backdrop = document.getElementById("close-modal-backdrop");
  if (!modal) return;

  const close = () => modal.classList.add("hidden");
  closeBtn?.addEventListener("click", close);
  backdrop?.addEventListener("click", close);
}

async function openLogsModal(complaintId) {
  const modal = document.getElementById("logs-modal");
  const title = document.getElementById("modal-title");
  const body = document.getElementById("modal-logs-body");
  if (!modal || !body) return;

  title.textContent = `Complaint #${complaintId} — Audit Trail`;
  body.innerHTML = `<div class="empty-state">Loading logs...</div>`;
  modal.classList.remove("hidden");

  try {
    const logs = await apiFetch(`/complaints/${complaintId}/logs`);
    if (!logs.length) {
      body.innerHTML = `<div class="empty-state">No audit logs recorded yet.</div>`;
      return;
    }
    body.innerHTML = logs
      .map(
        (log) => `
      <div class="timeline-item">
        <strong>${escapeHtml(log.action)}</strong>
        <div class="muted">${escapeHtml(log.actor)} • ${escapeHtml(formatDateTime(log.created_at))}</div>
        <div>${escapeHtml(log.details || "")}</div>
      </div>`
      )
      .join("");
  } catch (err) {
    body.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

/* ==================== Login Page ==================== */
function initLoginPage() {
  const existingUser = getUser();
  if (getToken() && existingUser?.role) {
    redirectByRole(existingUser.role);
    return;
  }

  const tabLogin = document.getElementById("tab-login");
  const tabRegister = document.getElementById("tab-register");
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");

  tabLogin?.addEventListener("click", () => {
    tabLogin.classList.add("active");
    tabRegister.classList.remove("active");
    loginForm.classList.remove("hidden");
    registerForm.classList.add("hidden");
    hideAlert("auth-alert");
  });

  tabRegister?.addEventListener("click", () => {
    tabRegister.classList.add("active");
    tabLogin.classList.remove("active");
    registerForm.classList.remove("hidden");
    loginForm.classList.add("hidden");
    hideAlert("auth-alert");
  });

  document.getElementById("fill-student")?.addEventListener("click", () => {
    document.getElementById("login-email").value = "student@hostel.edu";
    document.getElementById("login-password").value = "StudentPassword123!";
  });

  document.getElementById("fill-warden")?.addEventListener("click", () => {
    document.getElementById("login-email").value = "warden@hostel.edu";
    document.getElementById("login-password").value = "WardenPassword123!";
  });

  loginForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    hideAlert("auth-alert");
    const email = document.getElementById("login-email").value.trim();
    const password = document.getElementById("login-password").value;
    try {
      const data = await apiFetch("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      saveSession(data.access_token, data.user);
      redirectByRole(data.user.role);
    } catch (err) {
      showAlert("auth-alert", err.message, "error");
    }
  });

  const regRoleEl = document.getElementById("reg-role");
  const regInviteGroup = document.getElementById("reg-invite-group");
  regRoleEl?.addEventListener("change", () => {
    if (!regInviteGroup) return;
    if (regRoleEl.value === "warden") {
      regInviteGroup.classList.remove("hidden");
    } else {
      regInviteGroup.classList.add("hidden");
    }
  });

  registerForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    hideAlert("auth-alert");
    const role = document.getElementById("reg-role").value;
    const inviteCode = document.getElementById("reg-invite-code")?.value.trim() || null;
    const payload = {
      name: document.getElementById("reg-name").value.trim(),
      email: document.getElementById("reg-email").value.trim(),
      role,
      invite_code: role === "warden" ? inviteCode : null,
      password: document.getElementById("reg-password").value,
      hostel_block: document.getElementById("reg-block").value.trim() || null,
      room_number: document.getElementById("reg-room").value.trim() || null,
    };
    try {
      const data = await apiFetch("/auth/register", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      saveSession(data.access_token, data.user);
      redirectByRole(data.user.role);
    } catch (err) {
      showAlert("auth-alert", err.message, "error");
    }
  });
}

/* ==================== Student Dashboard ==================== */
async function loadStudentData() {
  const listEl = document.getElementById("student-complaints-list");
  const countEl = document.getElementById("student-ticket-count");
  const notifEl = document.getElementById("notifications-list");

  const [complaints, notifications] = await Promise.all([
    apiFetch("/complaints"),
    apiFetch("/notifications"),
  ]);

  countEl.textContent = `${complaints.length} ticket${complaints.length === 1 ? "" : "s"}`;

  if (!complaints.length) {
    listEl.innerHTML = `<div class="empty-state">No complaints submitted yet.</div>`;
  } else {
    listEl.innerHTML = complaints
      .map(
        (c) => `
      <div class="complaint-item card-3d">
        <div class="complaint-top">
          <div>
            <strong>#${c.id} — ${escapeHtml(c.title || c.summary || "Complaint")}</strong>
            <p class="muted" style="margin:4px 0 8px">${escapeHtml(c.description)}</p>
            <div class="badges">
              <span class="badge">${escapeHtml(c.category || "Unclassified")}</span>
              <span class="badge ${priorityBadgeClass(c.priority)}">${escapeHtml(c.priority || "Pending")} Priority</span>
              <span class="badge ${statusBadgeClass(c.status)}">${escapeHtml(c.status)}</span>
              ${c.is_sensitive ? `<span class="badge badge-sensitive">Sensitive</span>` : ""}
              ${c.assigned_department ? `<span class="badge">Dept: ${escapeHtml(c.assigned_department)}</span>` : ""}
              ${c.assigned_worker_name ? `<span class="badge badge-assigned">Worker: ${escapeHtml(c.assigned_worker_name)}</span>` : ""}
            </div>
          </div>
          <div style="text-align:right">
            <div class="muted">Deadline: ${escapeHtml(formatDateTime(c.deadline_at))}</div>
            <button type="button" class="btn btn-ghost btn-sm" style="margin-top:8px" onclick="openLogsModal(${c.id})">
              View Audit Trail
            </button>
          </div>
        </div>
        ${renderTracker(c)}
      </div>`
      )
      .join("");
    bind3DTilt(listEl);
  }

  if (!notifications.length) {
    notifEl.innerHTML = `<div class="empty-state">No notifications yet.</div>`;
  } else {
    notifEl.innerHTML = notifications
      .map(
        (n) => `
      <div class="notif-item">
        <strong>${escapeHtml(n.title)}</strong>
        <p>${escapeHtml(n.message)}</p>
        <div class="notif-meta">Channel: ${escapeHtml(n.channel)} • ${escapeHtml(formatDateTime(n.created_at))}</div>
      </div>`
      )
      .join("");
  }

  const syncLabel = document.getElementById("student-sync-label");
  if (syncLabel) {
    syncLabel.textContent = `Auto-refresh: 20s • Synced ${new Date().toLocaleTimeString()}`;
  }
}

function initStudentDashboard() {
  const user = getUser();
  if (!getToken() || !user) {
    window.location.href = "/login.html";
    return;
  }
  if (user.role !== "student") {
    redirectByRole(user.role);
    return;
  }

  document.getElementById("student-meta").textContent =
    `${user.name} (${user.email}) • ${user.hostel_block || "Hostel"} ${user.room_number || ""}`;

  document.getElementById("logout-btn")?.addEventListener("click", () => {
    clearSession();
    window.location.href = "/login.html";
  });

  document.getElementById("refresh-student-btn")?.addEventListener("click", () => {
    loadStudentData().catch((err) => showAlert("student-alert", err.message, "error"));
  });

  document.getElementById("complaint-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    hideAlert("student-alert");
    const btn = document.getElementById("submit-complaint-btn");
    const title = document.getElementById("complaint-title").value.trim();
    const description = document.getElementById("complaint-description").value.trim();
    btn.disabled = true;
    btn.textContent = "Running LangGraph Agent...";
    try {
      const created = await apiFetch("/complaints", {
        method: "POST",
        body: JSON.stringify({
          title: title || null,
          description,
          source: "web",
        }),
      });
      document.getElementById("complaint-form").reset();
      const workerMsg = created.assigned_worker_name
        ? ` • Worker: ${created.assigned_worker_name}`
        : "";
      showAlert(
        "student-alert",
        `Ticket #${created.id} processed: ${created.category} / ${created.priority} → ${created.status}${workerMsg}`,
        "success"
      );
      await loadStudentData();
    } catch (err) {
      showAlert("student-alert", err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Submit & Run AI Triage";
    }
  });

  initModal();
  loadStudentData().catch((err) => showAlert("student-alert", err.message, "error"));
  startAutoRefresh(loadStudentData);
}

/* ==================== Warden Dashboard ==================== */
async function loadWardenData() {
  const category = document.getElementById("filter-category")?.value || "";
  const priority = document.getElementById("filter-priority")?.value || "";
  const statusVal = document.getElementById("filter-status")?.value || "";

  const params = new URLSearchParams();
  if (category) params.set("category", category);
  if (priority) params.set("priority", priority);
  if (statusVal) params.set("status", statusVal);

  const [stats, complaints, notifications] = await Promise.all([
    apiFetch("/complaints/stats"),
    apiFetch(`/complaints${params.toString() ? `?${params.toString()}` : ""}`),
    apiFetch("/notifications"),
  ]);

  document.getElementById("kpi-total").textContent = stats.total;
  document.getElementById("kpi-pending").textContent = stats.pending_approval;
  document.getElementById("kpi-escalated").textContent = stats.escalated;
  document.getElementById("kpi-resolved").textContent = stats.resolved;

  const alertCountEl = document.getElementById("warden-alert-count");
  const wardenAlertsCard = document.getElementById("warden-alerts-card");
  const wardenNotifEl = document.getElementById("warden-notifications-list");
  const unreadCount = notifications.filter((n) => !n.is_read).length;
  if (alertCountEl) {
    alertCountEl.textContent = `🔔 ${unreadCount} unread • ${notifications.length} total`;
    alertCountEl.className = `badge ${unreadCount > 0 ? "badge-escalated alert-pulse" : "badge-assigned"}`;
  }
  if (wardenAlertsCard) {
    wardenAlertsCard.classList.toggle("alert-pulse", unreadCount > 0);
  }
  if (wardenNotifEl) {
    if (!notifications.length) {
      wardenNotifEl.innerHTML = `<div class="empty-state">No warden alerts yet.</div>`;
    } else {
      wardenNotifEl.innerHTML = notifications
        .map(
          (n) => `
        <div class="notif-item ${n.is_read ? "" : "notif-unread"}">
          <div class="notif-header">
            <strong>${n.is_read ? "" : "● "}${escapeHtml(n.title)}</strong>
            ${
              n.is_read
                ? `<span class="muted">Read</span>`
                : `<button type="button" class="btn btn-ghost btn-sm" onclick="markNotificationRead(${n.id})">Mark Read</button>`
            }
          </div>
          <p>${escapeHtml(n.message)}</p>
          <div class="notif-meta">Channel: ${escapeHtml(n.channel)} • ${escapeHtml(formatDateTime(n.created_at))}</div>
        </div>`
        )
        .join("");
    }
  }

  const syncLabel = document.getElementById("warden-sync-label");
  if (syncLabel) {
    syncLabel.textContent = `Auto-refresh: 20s • Synced ${new Date().toLocaleTimeString()}`;
  }

  const tbody = document.getElementById("warden-complaints-tbody");
  if (!complaints.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="empty-state">No complaints match the current filters.</td></tr>`;
    return;
  }

  tbody.innerHTML = complaints
    .map((c, idx) => {
      const approveBtn =
        c.status === "Awaiting Warden Approval"
          ? `<button type="button" class="btn btn-amber btn-sm" onclick="approveComplaint(${c.id})">Approve &amp; Route</button>`
          : "";
      const progressBtn =
        c.status === "Assigned" || c.status === "Escalated"
          ? `<button type="button" class="btn btn-primary btn-sm" onclick="updateStatus(${c.id}, 'In Progress')">In Progress</button>`
          : "";
      const resolveBtn =
        c.status !== "Resolved" && c.status !== "Awaiting Warden Approval"
          ? `<button type="button" class="btn btn-success btn-sm" onclick="updateStatus(${c.id}, 'Resolved')">Mark Resolved</button>`
          : "";

      return `
      <tr style="animation-delay:${Math.min(idx * 35, 350)}ms">
        <td><strong>#${c.id}</strong><div class="muted">${escapeHtml(c.source)}</div></td>
        <td>
          <strong>${escapeHtml(c.student_name)}</strong>
          <div class="muted">${escapeHtml(c.hostel_block || "")} ${escapeHtml(c.room_number || "")}</div>
        </td>
        <td>
          <strong>${escapeHtml(c.summary || c.title || "")}</strong>
          <div class="muted">${escapeHtml(c.description)}</div>
        </td>
        <td>
          <div class="badges">
            <span class="badge">${escapeHtml(c.category || "—")}</span>
            <span class="badge ${priorityBadgeClass(c.priority)}">${escapeHtml(c.priority || "—")}</span>
            ${c.is_sensitive ? `<span class="badge badge-sensitive">Sensitive</span>` : ""}
          </div>
        </td>
        <td>
          <div>${escapeHtml(c.assigned_department || "Pending Approval")}</div>
          <div class="muted">Worker: ${escapeHtml(c.assigned_worker_name || (c.status === "Awaiting Warden Approval" ? "Pending Approval" : "Unassigned"))}</div>
          <div class="muted">SLA: ${escapeHtml(formatDateTime(c.deadline_at))}</div>
        </td>
        <td>
          <span class="badge ${statusBadgeClass(c.status)}">${escapeHtml(c.status)}</span>
        </td>
        <td>
          <div class="action-group">
            ${approveBtn}
            ${progressBtn}
            ${resolveBtn}
            <button type="button" class="btn btn-ghost btn-sm" onclick="openLogsModal(${c.id})">Logs</button>
          </div>
        </td>
      </tr>`;
    })
    .join("");
}

window.approveComplaint = async function approveComplaint(id) {
  hideAlert("warden-alert");
  try {
    const updated = await apiFetch(`/complaints/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ approved: true }),
    });
    showAlert(
      "warden-alert",
      `Complaint #${id} approved and routed to ${updated.assigned_department}.`,
      "success"
    );
    await loadWardenData();
  } catch (err) {
    showAlert("warden-alert", err.message, "error");
  }
};

window.updateStatus = async function updateStatus(id, newStatus) {
  hideAlert("warden-alert");
  try {
    await apiFetch(`/complaints/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: newStatus }),
    });
    showAlert("warden-alert", `Complaint #${id} marked as ${newStatus}.`, "success");
    await loadWardenData();
  } catch (err) {
    showAlert("warden-alert", err.message, "error");
  }
};

window.openLogsModal = openLogsModal;

window.markNotificationRead = async function markNotificationRead(id) {
  try {
    await apiFetch(`/notifications/${id}/read`, { method: "PATCH" });
    await loadWardenData();
  } catch (err) {
    showAlert("warden-alert", err.message, "error");
  }
};

function initWardenDashboard() {
  const user = getUser();
  if (!getToken() || !user) {
    window.location.href = "/login.html";
    return;
  }
  if (user.role !== "warden") {
    redirectByRole(user.role);
    return;
  }

  document.getElementById("warden-meta").textContent = `${user.name} (${user.email})`;

  document.getElementById("logout-btn")?.addEventListener("click", () => {
    clearSession();
    window.location.href = "/login.html";
  });

  document.getElementById("refresh-warden-btn")?.addEventListener("click", () => {
    loadWardenData().catch((err) => showAlert("warden-alert", err.message, "error"));
  });

  document.getElementById("demo-escalate-btn")?.addEventListener("click", async () => {
    hideAlert("warden-alert");
    const btn = document.getElementById("demo-escalate-btn");
    btn.disabled = true;
    try {
      const escalated = await apiFetch("/demo/trigger-escalation", {
        method: "POST",
        body: JSON.stringify({}),
      });
      showAlert(
        "warden-alert",
        `Demo Escalation Triggered: Complaint #${escalated.id} (${escalated.category}) missed SLA → Escalated to Warden!`,
        "success"
      );
      await loadWardenData();
    } catch (err) {
      showAlert("warden-alert", err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("mark-all-read-btn")?.addEventListener("click", async () => {
    try {
      await apiFetch("/notifications/read-all", { method: "POST" });
      await loadWardenData();
    } catch (err) {
      showAlert("warden-alert", err.message, "error");
    }
  });

  ["filter-category", "filter-priority", "filter-status"].forEach((id) => {
    document.getElementById(id)?.addEventListener("change", () => {
      loadWardenData().catch((err) => showAlert("warden-alert", err.message, "error"));
    });
  });

  document.getElementById("clear-filters-btn")?.addEventListener("click", () => {
    document.getElementById("filter-category").value = "";
    document.getElementById("filter-priority").value = "";
    document.getElementById("filter-status").value = "";
    loadWardenData().catch((err) => showAlert("warden-alert", err.message, "error"));
  });

  initModal();
  loadWardenData().catch((err) => showAlert("warden-alert", err.message, "error"));
  startAutoRefresh(loadWardenData);
}

function startAutoRefresh(loaderFn, intervalMs = 20000) {
  let inFlight = false;
  const safeRefresh = async (force = false) => {
    const modalOpen = !document.getElementById("logs-modal")?.classList.contains("hidden");
    if ((!force && document.hidden) || modalOpen || inFlight) return;
    inFlight = true;
    try {
      await loaderFn();
    } catch {
      // Avoid interrupting the UI during transient background polling errors
    } finally {
      inFlight = false;
    }
  };

  const timerId = setInterval(() => safeRefresh(false), intervalMs);
  const onVisibility = () => {
    if (!document.hidden) safeRefresh(true);
  };
  document.addEventListener("visibilitychange", onVisibility);

  let eventSource = null;
  const token = getToken();
  if (token && typeof EventSource !== "undefined") {
    eventSource = new EventSource(`/events?token=${encodeURIComponent(token)}`);
    eventSource.addEventListener("complaint_update", () => {
      safeRefresh(true);
    });
  }

  window.addEventListener("beforeunload", () => {
    clearInterval(timerId);
    document.removeEventListener("visibilitychange", onVisibility);
    if (eventSource) eventSource.close();
  });
}

/* ==================== Bootstrap ==================== */
document.addEventListener("DOMContentLoaded", () => {
  bind3DTilt();
  const page = document.body.dataset.page;
  if (page === "student") {
    initStudentDashboard();
  } else if (page === "warden") {
    initWardenDashboard();
  } else {
    initLoginPage();
  }
});
