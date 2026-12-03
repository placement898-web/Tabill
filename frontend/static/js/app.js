// Shared frontend helpers for SITTTR TA Bill Management System

function showToast(message, type = "primary") {
  let container = document.getElementById("toastContainer");
  if (!container) {
    container = document.createElement("div");
    container.id = "toastContainer";
    container.className = "toast-container position-fixed top-0 end-0 p-3 no-print";
    container.style.zIndex = "1100";
    document.body.appendChild(container);
  }
  const el = document.createElement("div");
  const bgMap = {
    success: "text-bg-success",
    danger: "text-bg-danger",
    warning: "text-bg-warning",
    primary: "text-bg-primary",
  };
  el.className = `toast align-items-center ${bgMap[type] || "text-bg-primary"} border-0`;
  el.setAttribute("role", "alert");
  el.innerHTML = `
    <div class="d-flex">
      <div class="toast-body">${escapeHtml(message)}</div>
      <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
    </div>
  `;
  container.appendChild(el);
  const toast = new bootstrap.Toast(el, { delay: 3500 });
  toast.show();
  el.addEventListener("hidden.bs.toast", () => el.remove());
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

async function apiFetch(url, options = {}) {
  const opts = {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  };
  const resp = await fetch(url, opts);
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.error || `Request failed (${resp.status})`);
  }
  return data;
}

function formatCurrency(val) {
  const num = Number(val || 0);
  return `₹ ${num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function formatDateDMY(isoDate) {
  if (!isoDate) return "";
  const parts = String(isoDate).split("-");
  if (parts.length === 3) return `${parts[2]}-${parts[1]}-${parts[0]}`;
  return isoDate;
}

function statusBadgeHtml(status) {
  const s = (status || "draft").toLowerCase();
  const labels = {
    draft: "Draft",
    submitted: "Pending Approval",
    approved: "Approved",
    rejected: "Rejected",
  };
  return `<span class="status-badge status-${escapeHtml(s)}">${escapeHtml(labels[s] || s)}</span>`;
}

function toggleSidebar() {
  const sb = document.getElementById("appSidebar");
  if (sb) sb.classList.toggle("show");
}
