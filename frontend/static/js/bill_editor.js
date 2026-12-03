// Interactive 14-Column TA/DA Bill Editor, Road Distance Lookup & Live Official Preview

let configuredRates = [];
let teachersCatalog = [];
let journeysList = [];
let allowancesList = [];
let journeyModal;
let suggestTimer = null;

const HEADER_FIELDS = [
  "employee_id", "department", "institution_name", "bill_date",
  "course_title", "course_code", "head_quarters", "name_capital", "designation",
  "address", "basic_pay", "allowance", "ac_ifsc", "bank_branch",
  "performed_from_1", "performed_to_1", "performed_by_1",
  "performed_from_2", "performed_to_2", "performed_by_2",
  "will_perform_from_1", "will_perform_to_1", "will_perform_by_1",
  "will_perform_from_2", "will_perform_to_2", "will_perform_by_2",
];

document.addEventListener("DOMContentLoaded", async () => {
  journeyModal = new bootstrap.Modal(document.getElementById("journeyModal"));

  const todayStr = new Date().toISOString().slice(0, 10);
  if (!document.getElementById("bill_date").value) {
    document.getElementById("bill_date").value = todayStr;
  }

  for (const field of HEADER_FIELDS) {
    const el = document.getElementById(field);
    if (el) {
      el.addEventListener("input", () => {
        if (field === "name_capital") el.value = el.value.toUpperCase();
        syncPreview();
      });
    }
  }
  document.getElementById("basic_pay").addEventListener("change", recalculateAllJourneys);

  // Destination autocomplete suggestions & automatic distance trigger on change
  const arrInput = document.getElementById("jArrStation");
  const depInput = document.getElementById("jDepStation");

  arrInput.addEventListener("input", () => {
    clearTimeout(suggestTimer);
    const val = arrInput.value.trim();
    if (val.length < 3) return;
    suggestTimer = setTimeout(() => fetchDestinationSuggestions(val), 350);
  });

  arrInput.addEventListener("change", () => {
    if (arrInput.value.trim().length >= 3) lookupDistance();
  });
  depInput.addEventListener("change", () => {
    if (arrInput.value.trim().length >= 3) lookupDistance();
  });

  document.getElementById("jTripType").addEventListener("change", () => {
    syncOneWayToTotalKm();
    computeModalAmounts();
  });
  document.getElementById("jOneWayKm").addEventListener("input", () => {
    document.getElementById("jDistSource").value = "manual";
    syncOneWayToTotalKm();
    computeModalAmounts();
  });

  for (const id of ["jDepDate", "jDepTime", "jArrDate", "jArrTime", "jMode", "jNoJourneys", "jFare", "jIncidental", "jDa", "jFareManual", "jDaManual"]) {
    const el = document.getElementById(id);
    if (el) {
      el.addEventListener("input", computeModalAmounts);
      el.addEventListener("change", computeModalAmounts);
    }
  }

  document.getElementById("journeyForm").addEventListener("submit", saveJourneyModalRow);

  await Promise.all([loadConfiguredRates(), loadTeachersList()]);

  const billId = document.getElementById("editingBillId").value;
  if (billId) {
    await loadExistingBill(billId);
  } else {
    const preTeacherId = document.getElementById("preselectTeacherId").value;
    if (preTeacherId) {
      document.getElementById("teacherSelect").value = preTeacherId;
      applySelectedTeacher();
    }
  }
  renderEditorTable();
  renderAllowancesTable();
  syncPreview();
});

async function loadConfiguredRates() {
  try {
    const res = await apiFetch("/api/rates");
    configuredRates = res.rates || [];
    const datalist = document.getElementById("modeOptionsList");
    const fareModes = configuredRates.filter(r => r.category === "fare_per_km" && r.is_active);
    if (fareModes.length) {
      datalist.innerHTML = fareModes.map(r => `<option value="${escapeHtml(r.mode_name)}"></option>`).join("");
    }
    const approvedDefault = getApprovedDefaultRate();
    const nonZeroCount = configuredRates.filter(r => Number(r.rate_value) > 0).length;
    const banner = document.getElementById("rateStatusBanner");
    if (nonZeroCount === 0) {
      banner.innerHTML = `<i class="bi bi-exclamation-triangle text-warning me-1"></i> Configured TA/DA rates in Admin Settings are currently <strong>₹ 0.00</strong>. Admin can set official rates under <em>TA/DA Rate Settings</em>, or you may enter authorized Fare / DA manually.`;
    } else {
      banner.innerHTML = `<i class="bi bi-check-circle text-success me-1"></i> Approved Default Rate: <strong>₹ ${approvedDefault.toFixed(2)}/km</strong> &bull; Using <strong>${configuredRates.length}</strong> active rate rules from Admin Settings.`;
    }
  } catch (err) {
    showToast("Could not load TA/DA rates: " + err.message, "warning");
  }
}

async function loadTeachersList() {
  try {
    const res = await apiFetch("/api/teachers");
    teachersCatalog = res.teachers || [];
    const sel = document.getElementById("teacherSelect");
    const currentVal = sel.value;
    sel.innerHTML = `<option value="">-- Select Teacher Profile (or enter manually below) --</option>` +
      teachersCatalog.map(t => `<option value="${t.id}">${escapeHtml(t.teacher_name)} (${escapeHtml(t.employee_id)} — ${escapeHtml(t.department)})</option>`).join("");
    if (currentVal) sel.value = currentVal;
  } catch (err) {
    // Optional
  }
}

function applySelectedTeacher() {
  const tid = Number(document.getElementById("teacherSelect").value || 0);
  const t = teachersCatalog.find(x => x.id === tid);
  if (!t) return;
  for (const k of ["employee_id", "department", "institution_name", "course_title", "course_code", "head_quarters", "name_capital", "designation", "address", "basic_pay", "allowance", "ac_ifsc", "bank_branch"]) {
    const el = document.getElementById(k);
    if (el && t[k] !== undefined && t[k] !== null) el.value = t[k];
  }
  recalculateAllJourneys();
  syncPreview();
}

async function loadExistingBill(billId) {
  try {
    const res = await apiFetch(`/api/bills/${billId}`);
    const b = res.bill;
    document.getElementById("billNoBadge").textContent = `${b.bill_number} (${b.status.toUpperCase()})`;
    if (b.teacher_id) document.getElementById("teacherSelect").value = b.teacher_id;
    for (const field of HEADER_FIELDS) {
      const el = document.getElementById(field);
      if (el && b[field] !== undefined && b[field] !== null) el.value = b[field];
    }
    journeysList = (b.journeys || []).map(j => ({ ...j }));
    allowancesList = (b.allowances || []).map(a => ({ ...a }));
  } catch (err) {
    showToast(err.message, "danger");
  }
}

function getApprovedDefaultRate() {
  const def = configuredRates.find(r => r.is_active && r.rate_key === "APPROVED_RATE_PER_KM");
  return def ? Number(def.rate_value || 0) : 0;
}

function matchFareRate(mode, basicPay) {
  const m = (mode || "").trim().toLowerCase();
  const active = configuredRates.filter(r =>
    r.is_active && r.category === "fare_per_km" &&
    Number(r.min_basic_pay) <= basicPay && basicPay <= Number(r.max_basic_pay)
  );
  const exact = active.find(r => (r.mode_name || "").trim().toLowerCase() === m);
  if (exact && Number(exact.rate_value) > 0) return Number(exact.rate_value);
  const partial = active.find(r => {
    const rm = (r.mode_name || "").trim().toLowerCase();
    return rm && (m.includes(rm) || rm.includes(m)) && Number(r.rate_value) > 0;
  });
  if (partial) return Number(partial.rate_value);
  return getApprovedDefaultRate();
}

function matchIncidentalRate(mode, basicPay) {
  const m = (mode || "").trim().toLowerCase();
  const active = configuredRates.filter(r =>
    r.is_active && r.category === "incidental_per_km" &&
    Number(r.min_basic_pay) <= basicPay && basicPay <= Number(r.max_basic_pay)
  );
  const exact = active.find(r => (r.mode_name || "").trim().toLowerCase() === m);
  if (exact) return Number(exact.rate_value);
  const def = active.find(r => ["all", "all modes", "default"].includes((r.mode_name || "").trim().toLowerCase()));
  if (def) return Number(def.rate_value);
  return active.length ? Number(active[0].rate_value) : 0;
}

function computeDurationHours(depDate, depTime, arrDate, arrTime) {
  if (!depDate || !depTime || !arrDate || !arrTime) return 0;
  const start = new Date(`${depDate}T${depTime.slice(0, 5)}:00`);
  const end = new Date(`${arrDate}T${arrTime.slice(0, 5)}:00`);
  const diff = (end - start) / 3600000;
  return isNaN(diff) || diff < 0 ? 0 : diff;
}

function computeDaFromRates(durationHours, basicPay) {
  if (durationHours <= 0) return 0;
  const slabs = configuredRates.filter(r =>
    r.is_active && r.category === "da_slab" &&
    Number(r.min_basic_pay) <= basicPay && basicPay <= Number(r.max_basic_pay)
  );
  if (!slabs.length) return 0;
  const fullSlabs = slabs.filter(s => Number(s.max_hours) >= 24);
  const fullRate = fullSlabs.length ? Math.max(...fullSlabs.map(s => Number(s.rate_value))) : 0;

  const slabForHours = (hrs) => {
    const matched = slabs.filter(s => Number(s.min_hours) <= hrs && hrs <= Number(s.max_hours));
    return matched.length ? Math.max(...matched.map(s => Number(s.rate_value))) : 0;
  };

  if (durationHours <= 24) return round2(slabForHours(durationHours));
  const days = Math.floor(durationHours / 24);
  const rem = durationHours % 24;
  return round2(days * fullRate + slabForHours(rem));
}

function round2(n) {
  return Math.round((Number(n || 0) + Number.EPSILON) * 100) / 100;
}

function syncOneWayToTotalKm() {
  const oneWay = Math.max(0, Number(document.getElementById("jOneWayKm").value || 0));
  const trip = document.getElementById("jTripType").value;
  const totalKm = trip === "round_trip" ? round2(oneWay * 2) : round2(oneWay);
  document.getElementById("jDistance").value = totalKm.toFixed(2);
}

async function fetchDestinationSuggestions(q) {
  try {
    const res = await apiFetch(`/api/geocode/suggest?q=${encodeURIComponent(q)}`);
    const dl = document.getElementById("destSuggestionsList");
    dl.innerHTML = (res.suggestions || []).map(s => `<option value="${escapeHtml(s)}"></option>`).join("");
  } catch (err) {
    // Silent fallback when offline
  }
}

function openJourneyModal(index = -1) {
  document.getElementById("jEditIndex").value = index;
  document.getElementById("journeyModalTitle").textContent = index >= 0 ? `Edit Journey #${index + 1}` : "Add Journey Entry";
  const msgEl = document.getElementById("distanceMsg");
  msgEl.className = "small px-2 py-1 rounded bg-light border text-muted";
  msgEl.textContent = "Enter destination to automatically calculate actual road distance (or enter One-Way KM manually).";

  const defaultOrigin = document.getElementById("defaultOriginVal").value;

  if (index >= 0 && journeysList[index]) {
    const j = journeysList[index];
    document.getElementById("jDepStation").value = j.departure_station || defaultOrigin;
    document.getElementById("jDepDate").value = j.departure_date || "";
    document.getElementById("jDepTime").value = j.departure_time || "";
    document.getElementById("jArrStation").value = j.arrival_station || "";
    document.getElementById("jArrDate").value = j.arrival_date || "";
    document.getElementById("jArrTime").value = j.arrival_time || "";
    document.getElementById("jTripType").value = j.trip_type || "one_way";
    const ow = j.one_way_km !== undefined ? Number(j.one_way_km) : Number(j.distance_km || 0);
    document.getElementById("jOneWayKm").value = ow.toFixed(2);
    document.getElementById("jDistSource").value = j.distance_source || "manual";
    syncOneWayToTotalKm();
    document.getElementById("jMode").value = j.mode_of_journey || "Road (Bus)";
    document.getElementById("jNoJourneys").value = Number(j.no_of_journeys || 1);
    document.getElementById("jFareManual").checked = !!j.fare_manual_override;
    document.getElementById("jFare").value = Number(j.fare_amount || 0).toFixed(2);
    document.getElementById("jIncidental").value = Number(j.incidental_expenses || 0).toFixed(2);
    document.getElementById("jDaManual").checked = !!j.da_manual_override;
    document.getElementById("jDa").value = Number(j.da_for_halt || 0).toFixed(2);
    document.getElementById("jPurpose").value = j.purpose_of_journey || "";
    document.getElementById("jRemarks").value = j.remarks || "";
  } else {
    document.getElementById("journeyForm").reset();
    document.getElementById("jEditIndex").value = -1;
    document.getElementById("jDepStation").value = defaultOrigin;
    document.getElementById("jTripType").value = "one_way";
    document.getElementById("jOneWayKm").value = "0.00";
    document.getElementById("jDistance").value = "0.00";
    document.getElementById("jDistSource").value = "manual";
    document.getElementById("jNoJourneys").value = "1";
    document.getElementById("jFare").value = "0.00";
    document.getElementById("jIncidental").value = "0.00";
    document.getElementById("jDa").value = "0.00";
    document.getElementById("jMode").value = "Road (Bus)";
  }
  computeModalAmounts();
  journeyModal.show();
}

async function lookupDistance() {
  const dep = document.getElementById("jDepStation").value.trim();
  const arr = document.getElementById("jArrStation").value.trim();
  const tripType = document.getElementById("jTripType").value;
  const msgEl = document.getElementById("distanceMsg");
  if (!dep || !arr) {
    msgEl.className = "small px-2 py-1 rounded bg-warning-subtle border text-dark";
    msgEl.textContent = "Enter both starting location and destination first.";
    return;
  }
  const btn = document.getElementById("calcDistanceBtn");
  btn.disabled = true;
  msgEl.className = "small px-2 py-1 rounded bg-light border text-muted";
  msgEl.textContent = "Calculating actual road distance via routing API...";
  try {
    const res = await apiFetch("/api/calculate-distance", {
      method: "POST",
      body: JSON.stringify({
        departure_station: dep,
        arrival_station: arr,
        trip_type: tripType,
      }),
    });
    if (res.available && res.one_way_km !== null) {
      document.getElementById("jOneWayKm").value = Number(res.one_way_km).toFixed(2);
      document.getElementById("jDistSource").value = res.source || "routing_api";
      syncOneWayToTotalKm();
      msgEl.className = "small px-2 py-1 rounded bg-success-subtle border text-success";
      msgEl.textContent = res.message;
      computeModalAmounts();
    } else {
      msgEl.className = "small px-2 py-1 rounded bg-danger-subtle border text-danger";
      msgEl.textContent = res.message || "Destination could not be found or routing API unavailable. Enter One-Way KM manually.";
    }
  } catch (err) {
    msgEl.className = "small px-2 py-1 rounded bg-danger-subtle border text-danger";
    msgEl.textContent = "Road routing API unavailable. Please enter One-Way KM manually.";
  } finally {
    btn.disabled = false;
  }
}

function computeModalAmounts() {
  syncOneWayToTotalKm();
  const basicPay = Number(document.getElementById("basic_pay").value || 0);
  const dist = Math.max(0, Number(document.getElementById("jDistance").value || 0));
  const noJ = Math.max(1, Number(document.getElementById("jNoJourneys").value || 1));
  const mode = document.getElementById("jMode").value;

  const fareManual = document.getElementById("jFareManual").checked;
  const daManual = document.getElementById("jDaManual").checked;

  let fare = Number(document.getElementById("jFare").value || 0);
  if (!fareManual) {
    const rate = matchFareRate(mode, basicPay);
    fare = round2(dist * rate * noJ);
    document.getElementById("jFare").value = fare.toFixed(2);
  }

  const incInput = document.getElementById("jIncidental");
  let inc = Number(incInput.value || 0);
  if (document.activeElement !== incInput && inc === 0) {
    const incRate = matchIncidentalRate(mode, basicPay);
    if (incRate > 0) {
      inc = round2(dist * incRate * noJ);
      incInput.value = inc.toFixed(2);
    }
  }

  let da = Number(document.getElementById("jDa").value || 0);
  if (!daManual) {
    const hrs = computeDurationHours(
      document.getElementById("jDepDate").value,
      document.getElementById("jDepTime").value,
      document.getElementById("jArrDate").value,
      document.getElementById("jArrTime").value
    );
    da = computeDaFromRates(hrs, basicPay);
    document.getElementById("jDa").value = da.toFixed(2);
  }

  const total = round2(fare + inc + da);
  document.getElementById("jTotal").value = total.toFixed(2);
}

function saveJourneyModalRow(e) {
  e.preventDefault();
  computeModalAmounts();
  const idx = Number(document.getElementById("jEditIndex").value);
  const row = {
    departure_station: document.getElementById("jDepStation").value.trim(),
    departure_date: document.getElementById("jDepDate").value,
    departure_time: document.getElementById("jDepTime").value,
    arrival_station: document.getElementById("jArrStation").value.trim(),
    arrival_date: document.getElementById("jArrDate").value,
    arrival_time: document.getElementById("jArrTime").value,
    trip_type: document.getElementById("jTripType").value,
    one_way_km: round2(document.getElementById("jOneWayKm").value),
    distance_km: round2(document.getElementById("jDistance").value),
    distance_source: document.getElementById("jDistSource").value || "manual",
    mode_of_journey: document.getElementById("jMode").value.trim(),
    no_of_journeys: round2(document.getElementById("jNoJourneys").value || 1),
    fare_amount: round2(document.getElementById("jFare").value),
    fare_manual_override: document.getElementById("jFareManual").checked,
    incidental_expenses: round2(document.getElementById("jIncidental").value),
    da_for_halt: round2(document.getElementById("jDa").value),
    da_manual_override: document.getElementById("jDaManual").checked,
    total_amount: round2(document.getElementById("jTotal").value),
    purpose_of_journey: document.getElementById("jPurpose").value.trim(),
    remarks: document.getElementById("jRemarks").value.trim(),
  };

  if (idx >= 0) {
    journeysList[idx] = row;
  } else {
    journeysList.push(row);
  }
  journeyModal.hide();
  renderEditorTable();
  syncPreview();
}

function deleteJourneyRow(idx) {
  if (!confirm(`Remove journey row #${idx + 1}?`)) return;
  journeysList.splice(idx, 1);
  renderEditorTable();
  syncPreview();
}

function recalculateAllJourneys() {
  const basicPay = Number(document.getElementById("basic_pay").value || 0);
  journeysList = journeysList.map(j => {
    const trip = j.trip_type === "round_trip" ? "round_trip" : "one_way";
    const oneWay = round2(j.one_way_km !== undefined ? j.one_way_km : j.distance_km);
    const dist = trip === "round_trip" ? round2(oneWay * 2) : oneWay;
    const noJ = Number(j.no_of_journeys || 1);
    let fare = Number(j.fare_amount || 0);
    if (!j.fare_manual_override) {
      fare = round2(dist * matchFareRate(j.mode_of_journey, basicPay) * noJ);
    }
    let da = Number(j.da_for_halt || 0);
    if (!j.da_manual_override) {
      const hrs = computeDurationHours(j.departure_date, j.departure_time, j.arrival_date, j.arrival_time);
      da = computeDaFromRates(hrs, basicPay);
    }
    const inc = round2(j.incidental_expenses || 0);
    return {
      ...j,
      one_way_km: oneWay,
      distance_km: dist,
      fare_amount: fare,
      da_for_halt: da,
      total_amount: round2(fare + inc + da),
    };
  });
  renderEditorTable();
  syncPreview();
}

function renderEditorTable() {
  const tbody = document.getElementById("editorJourneysBody");
  if (!journeysList.length) {
    tbody.innerHTML = `<tr><td colspan="11" class="text-center text-muted py-4">No journey rows added yet. Click <strong>ADD JOURNEY</strong> to add your first destination.</td></tr>`;
    return;
  }

  tbody.innerHTML = journeysList.map((j, idx) => `
    <tr>
      <td>${idx + 1}</td>
      <td>
        <div class="fw-semibold">${escapeHtml(j.departure_station)}</div>
        <small class="text-muted">${escapeHtml(formatDateDMY(j.departure_date))} ${escapeHtml(j.departure_time)}</small>
      </td>
      <td>
        <div class="fw-semibold">${escapeHtml(j.arrival_station)}</div>
        <small class="text-muted">${escapeHtml(formatDateDMY(j.arrival_date))} ${escapeHtml(j.arrival_time)}</small>
      </td>
      <td>
        <div class="fw-semibold">${Number(j.distance_km).toFixed(2)} km</div>
        <small class="text-muted">
          ${j.trip_type === "round_trip" ? `Round Trip (${Number(j.one_way_km).toFixed(2)} × 2)` : "One-Way"}
        </small>
      </td>
      <td>${escapeHtml(j.mode_of_journey)}${Number(j.no_of_journeys) > 1 ? ` (x${j.no_of_journeys})` : ""}</td>
      <td class="text-end">${Number(j.fare_amount).toFixed(2)}</td>
      <td class="text-end">${Number(j.incidental_expenses).toFixed(2)}</td>
      <td class="text-end">${Number(j.da_for_halt).toFixed(2)}</td>
      <td class="text-end fw-bold">${Number(j.total_amount).toFixed(2)}</td>
      <td class="small">
        <div>${escapeHtml(j.purpose_of_journey)}</div>
        <div class="text-muted">${escapeHtml(j.remarks)}</div>
      </td>
      <td class="text-end text-nowrap">
        <button type="button" class="btn btn-sm btn-outline-dark" onclick="openJourneyModal(${idx})" title="Edit">
          <i class="bi bi-pencil"></i>
        </button>
        <button type="button" class="btn btn-sm btn-outline-danger" onclick="deleteJourneyRow(${idx})" title="Delete">
          <i class="bi bi-trash"></i>
        </button>
      </td>
    </tr>
  `).join("");
}

function addAllowanceRow() {
  allowancesList.push({ item_type: "allowance", title: "", amount: 0, remarks: "" });
  renderAllowancesTable();
  syncPreview();
}

function removeAllowanceRow(idx) {
  allowancesList.splice(idx, 1);
  renderAllowancesTable();
  syncPreview();
}

function updateAllowanceField(idx, field, value) {
  if (!allowancesList[idx]) return;
  allowancesList[idx][field] = field === "amount" ? Math.max(0, round2(value)) : value;
  syncPreview();
}

function renderAllowancesTable() {
  const body = document.getElementById("allowancesBody");
  if (!allowancesList.length) {
    body.innerHTML = `<tr><td colspan="5" class="text-center text-muted py-3 small">No additional allowances or deductions added.</td></tr>`;
    return;
  }
  body.innerHTML = allowancesList.map((a, idx) => `
    <tr>
      <td>
        <select class="form-select form-select-sm" onchange="updateAllowanceField(${idx}, 'item_type', this.value)">
          <option value="allowance" ${a.item_type === "allowance" ? "selected" : ""}>Allowance (+)</option>
          <option value="deduction" ${a.item_type === "deduction" ? "selected" : ""}>Deduction (-)</option>
        </select>
      </td>
      <td>
        <input type="text" class="form-control form-control-sm" value="${escapeHtml(a.title)}" placeholder="e.g., Toll / Advance / TDS"
          oninput="updateAllowanceField(${idx}, 'title', this.value)" />
      </td>
      <td>
        <input type="number" step="0.01" min="0" class="form-control form-control-sm" value="${Number(a.amount || 0).toFixed(2)}"
          oninput="updateAllowanceField(${idx}, 'amount', this.value)" />
      </td>
      <td>
        <input type="text" class="form-control form-control-sm" value="${escapeHtml(a.remarks || "")}" placeholder="Remarks"
          oninput="updateAllowanceField(${idx}, 'remarks', this.value)" />
      </td>
      <td class="text-end">
        <button type="button" class="btn btn-sm btn-outline-danger" onclick="removeAllowanceRow(${idx})">
          <i class="bi bi-trash"></i>
        </button>
      </td>
    </tr>
  `).join("");
}

function autoFillCertification() {
  if (!journeysList.length) {
    showToast("Add at least one journey row first.", "warning");
    return;
  }
  const first = journeysList[0];
  document.getElementById("performed_from_1").value = first.departure_station;
  document.getElementById("performed_to_1").value = first.arrival_station;
  document.getElementById("performed_by_1").value = first.mode_of_journey;
  if (first.trip_type === "round_trip") {
    document.getElementById("will_perform_from_1").value = first.arrival_station;
    document.getElementById("will_perform_to_1").value = first.departure_station;
    document.getElementById("will_perform_by_1").value = first.mode_of_journey;
  } else if (journeysList.length > 1) {
    const last = journeysList[journeysList.length - 1];
    document.getElementById("will_perform_from_1").value = last.departure_station;
    document.getElementById("will_perform_to_1").value = last.arrival_station;
    document.getElementById("will_perform_by_1").value = last.mode_of_journey;
  }
  syncPreview();
}

function numberToIndianWordsJS(amount) {
  const ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
    "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"];
  const tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"];
  const twoDigits = (n) => (n < 20 ? ones[n] : `${tens[Math.floor(n / 10)]} ${ones[n % 10]}`.trim());
  const intWords = (n) => {
    if (n === 0) return "Zero";
    const parts = [];
    const crore = Math.floor(n / 10000000); n %= 10000000;
    const lakh = Math.floor(n / 100000); n %= 100000;
    const thousand = Math.floor(n / 1000); n %= 1000;
    const hundred = Math.floor(n / 100); const rem = n % 100;
    if (crore) parts.push(`${intWords(crore)} Crore`);
    if (lakh) parts.push(`${twoDigits(lakh)} Lakh`);
    if (thousand) parts.push(`${twoDigits(thousand)} Thousand`);
    if (hundred) parts.push(`${ones[hundred]} Hundred`);
    if (rem) parts.push(twoDigits(rem));
    return parts.join(" ").trim();
  };
  const val = Math.max(0, round2(amount));
  const rupees = Math.floor(val);
  const paise = Math.round((val - rupees) * 100);
  let words = intWords(rupees);
  if (paise > 0) words += ` and ${twoDigits(paise)} Paise`;
  return words;
}

function syncPreview() {
  for (const field of HEADER_FIELDS) {
    const input = document.getElementById(field);
    const target = document.querySelector(`[data-preview="${field}"]`);
    if (!input || !target) continue;
    if (field === "basic_pay" || field === "allowance") {
      const val = Number(input.value || 0);
      target.textContent = val > 0 ? `₹ ${val.toFixed(2)}` : "";
    } else {
      target.textContent = input.value.trim();
    }
  }

  let totDist = 0, totFare = 0, totInc = 0, totDa = 0, grandTot = 0;
  let rowsHtml = journeysList.map(j => {
    totDist += Number(j.distance_km || 0);
    totFare += Number(j.fare_amount || 0);
    totInc += Number(j.incidental_expenses || 0);
    totDa += Number(j.da_for_halt || 0);
    grandTot += Number(j.total_amount || 0);
    const tripSuffix = j.trip_type === "round_trip" ? " (RT ×2)" : "";
    const modeLabel = (Number(j.no_of_journeys) > 1 ? `${j.mode_of_journey} (x${j.no_of_journeys})` : j.mode_of_journey) + tripSuffix;
    return `
      <tr>
        <td>${escapeHtml(j.departure_station)}</td>
        <td class="center-cell">${escapeHtml(formatDateDMY(j.departure_date))}</td>
        <td class="center-cell">${escapeHtml(j.departure_time)}</td>
        <td>${escapeHtml(j.arrival_station)}</td>
        <td class="center-cell">${escapeHtml(formatDateDMY(j.arrival_date))}</td>
        <td class="center-cell">${escapeHtml(j.arrival_time)}</td>
        <td class="num-cell">${Number(j.distance_km).toFixed(2)}</td>
        <td class="center-cell">${escapeHtml(modeLabel)}</td>
        <td class="num-cell">${Number(j.fare_amount).toFixed(2)}</td>
        <td class="num-cell">${Number(j.incidental_expenses).toFixed(2)}</td>
        <td class="num-cell">${Number(j.da_for_halt).toFixed(2)}</td>
        <td class="num-cell fw-bold">${Number(j.total_amount).toFixed(2)}</td>
        <td>${escapeHtml(j.purpose_of_journey)}</td>
        <td>${escapeHtml(j.remarks)}</td>
      </tr>
    `;
  }).join("");

  const padCount = Math.max(0, 10 - journeysList.length);
  for (let i = 0; i < padCount; i++) {
    rowsHtml += `<tr><td>&nbsp;</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>`;
  }

  rowsHtml += `
    <tr class="total-row">
      <td>TOTAL</td><td></td><td></td><td></td><td></td><td></td>
      <td class="num-cell">${round2(totDist).toFixed(2)}</td>
      <td></td>
      <td class="num-cell">${round2(totFare).toFixed(2)}</td>
      <td class="num-cell">${round2(totInc).toFixed(2)}</td>
      <td class="num-cell">${round2(totDa).toFixed(2)}</td>
      <td class="num-cell">${round2(grandTot).toFixed(2)}</td>
      <td></td><td></td>
    </tr>
  `;

  document.getElementById("officialBillTbody").innerHTML = rowsHtml;

  const otherAllow = round2(allowancesList.filter(a => a.item_type === "allowance").reduce((s, a) => s + Number(a.amount || 0), 0));
  const dedAmt = round2(allowancesList.filter(a => a.item_type === "deduction").reduce((s, a) => s + Number(a.amount || 0), 0));
  const finalPayable = Math.max(0, round2(grandTot + otherAllow - dedAmt));

  document.getElementById("sumTotalKm").textContent = `${round2(totDist).toFixed(2)} km`;
  document.getElementById("sumApprovedRate").textContent = `₹ ${getApprovedDefaultRate().toFixed(2)}`;
  document.getElementById("sumFare").textContent = `₹ ${round2(totFare).toFixed(2)}`;
  document.getElementById("sumIncDa").textContent = `₹ ${round2(totInc + totDa).toFixed(2)}`;
  document.getElementById("sumOtherAllow").textContent = `₹ ${otherAllow.toFixed(2)}`;
  document.getElementById("sumDeductions").textContent = `₹ ${dedAmt.toFixed(2)}`;
  document.getElementById("sumFinalPayable").textContent = `₹ ${finalPayable.toFixed(2)}`;

  const gtEl = document.querySelector(`[data-preview="grand_total"]`);
  const wordsEl = document.querySelector(`[data-preview="amount_in_words"]`);
  const extraLine = document.getElementById("previewAllowDedLine");
  if (gtEl) gtEl.textContent = finalPayable.toFixed(2);
  if (wordsEl) wordsEl.textContent = numberToIndianWordsJS(finalPayable);
  if (extraLine) {
    if (otherAllow > 0 || dedAmt > 0) {
      extraLine.style.display = "block";
      extraLine.textContent = `Travel Total: ₹ ${round2(grandTot).toFixed(2)} | Other Allowances: +₹ ${otherAllow.toFixed(2)} | Deductions: -₹ ${dedAmt.toFixed(2)} | Net Payable: ₹ ${finalPayable.toFixed(2)}`;
    } else {
      extraLine.style.display = "none";
    }
  }
}

async function saveBill(action) {
  const teacherId = document.getElementById("teacherSelect").value;
  const payload = {
    action,
    teacher_id: teacherId ? Number(teacherId) : null,
    journeys: journeysList,
    allowances: allowancesList,
  };
  for (const field of HEADER_FIELDS) {
    const el = document.getElementById(field);
    if (el) {
      payload[field] = (field === "basic_pay" || field === "allowance")
        ? Number(el.value || 0)
        : el.value.trim();
    }
  }

  const billId = document.getElementById("editingBillId").value;
  try {
    let res;
    if (billId) {
      res = await apiFetch(`/api/bills/${billId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
    } else {
      res = await apiFetch("/api/bills", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    }
    showToast(res.message, "success");
    if (action === "submit") {
      setTimeout(() => { window.location.href = `/bills/${res.bill.id}/view`; }, 600);
    } else if (!billId && res.bill?.id) {
      setTimeout(() => { window.location.href = `/bills/${res.bill.id}/edit`; }, 600);
    } else {
      await loadExistingBill(res.bill.id);
      renderEditorTable();
      renderAllowancesTable();
      syncPreview();
    }
  } catch (err) {
    showToast(err.message, "danger");
  }
}
