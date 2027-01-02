"use strict";

// ---------------------------------------------------------------- narzędzia
const $ = (selector, root = document) => root.querySelector(selector);
const view = $("#view");
const dialog = $("#dialog");

// Nazwiska pochodzą z terminala, więc wszystko wstawiane do HTML przechodzi przez esc().
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const hhmm = (minutes) => `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
const zl = (grosze) => (grosze === null ? "" : `${(grosze / 100).toLocaleString("pl-PL", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} zł`);
const clock = (iso) => iso.slice(11, 16);
const plDate = (iso) => `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}`;
const stamp = (iso) => (iso ? `${plDate(iso)}, ${clock(iso)}` : "brak");

async function api(path, { method = "GET", body } = {}) {
  let response;
  try {
    response = await fetch(path, {
      method,
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("Brak połączenia z serwerem aplikacji");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(Array.isArray(detail)
      ? detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join("; ")
      : detail || `Błąd serwera (${response.status})`);
  }
  return data;
}

const box = $("#toast"); // stała referencja: przebudowa okna modalnego może odpiąć element
let toastTimer;
function toast(message, error = false) {
  // Element spoza <dialog> byłby zasłonięty przez okno modalne.
  (dialog.open ? dialog : document.body).append(box);
  box.textContent = message;
  box.classList.toggle("bg-red-800", error);
  box.classList.toggle("bg-stone-900", !error);
  box.classList.remove("opacity-0");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.classList.add("opacity-0"), error ? 8000 : 4000);
}

async function busy(button, label, task) {
  const original = button.textContent;
  button.disabled = true;
  button.textContent = label;
  try {
    return await task();
  } catch (error) {
    toast(error.message, true);
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

const statusTag = (status) => ({
  ok: '<span class="tag tag-ok">OK</span>',
  review: '<span class="tag tag-review">Do weryfikacji</span>',
  in_progress: '<span class="tag tag-progress">W pracy</span>',
}[status] || "");

// Akcje przycisków: data-action="nazwa" → actions.nazwa(element)
const actions = {};
document.addEventListener("click", (event) => {
  const element = event.target.closest("[data-action]");
  if (element) actions[element.dataset.action]?.(element);
});

// ---------------------------------------------------------------- pulpit
async function renderDashboard() {
  const d = await api("/api/dashboard");
  const { online, info, error, checked_at: checked } = d.device;
  const label = online === null ? "Nie sprawdzono" : online ? "Online" : "Offline";
  const dot = online === null ? "bg-stone-400" : online ? "bg-emerald-600" : "bg-red-600";
  return `
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1>Pulpit</h1>
      <button class="btn btn-primary" data-action="syncNow">Synchronizuj teraz</button>
    </div>
    ${d.warnings.map((w) => `<p class="mt-4 rounded-md bg-amber-100 px-4 py-3 text-sm text-amber-950">${esc(w)}</p>`).join("")}

    <div class="mt-5 grid gap-5 lg:grid-cols-3">
      <section class="panel p-5 lg:col-span-2">
        <h2>Obecni dzisiaj</h2>
        <p class="mt-1 text-stone-600">
          <span class="text-3xl font-semibold tabular-nums text-stone-900">${d.present_count}</span>
          z ${d.active_employees} pracowników, teraz w pracy: ${d.at_work_count}
        </p>
        ${d.present.length ? `
        <div class="mt-3 overflow-x-auto"><table class="w-full text-sm">
          <thead><tr class="border-b border-stone-200"><th>Pracownik</th><th>Pierwsze</th><th>Ostatnie</th><th>Stan</th></tr></thead>
          <tbody>${d.present.map((p) => `
            <tr class="border-b border-stone-100">
              <td><a class="text-brand-800 underline" href="#raport?pracownik=${p.employee_id}">${esc(p.name)}</a></td>
              <td class="tabular-nums">${clock(p.first)}</td><td class="tabular-nums">${clock(p.last)}</td>
              <td>${p.status === "review" ? statusTag("review") : p.at_work ? statusTag("in_progress") : '<span class="tag tag-muted">Po pracy</span>'}</td>
            </tr>`).join("")}</tbody>
        </table></div>` : '<p class="mt-4 text-sm text-stone-600">Nikt jeszcze się dziś nie odbił.</p>'}
        ${d.scheduled.length ? `<h2 class="mt-6">Dziś w grafiku</h2>
        <ul class="mt-2 divide-y divide-stone-100 text-sm">${d.scheduled.map((s) => `<li class="flex items-center justify-between gap-3 py-2">
          <span><span class="tabular-nums">${s.hours}</span> ${esc(s.name)}${s.note ? `<span class="text-stone-600">, ${esc(s.note)}</span>` : ""}</span>
          ${{ present: '<span class="tag tag-ok">Odbity</span>', missing: '<span class="tag tag-review">Brak odbicia</span>', waiting: '<span class="tag tag-muted">Czeka</span>' }[s.state]}</li>`).join("")}</ul>` : ""}
      </section>

      <section class="panel p-5">
        <h2>Terminal</h2>
        <p class="mt-2 flex items-center gap-2 text-lg font-medium">
          <span class="h-3 w-3 rounded-full ${dot}"></span>${label}
        </p>
        ${online === false ? `<p class="mt-2 break-words text-sm text-red-800">${esc(error)}</p>` : ""}
        <dl class="mt-3 space-y-1 text-sm">
          ${row("Sprawdzono", stamp(checked))}
          ${row("Ostatnia udana synchronizacja", d.last_ok_sync ? stamp(d.last_ok_sync.finished_at) : "jeszcze nie było")}
          ${row("Automatycznie", d.sync_interval_minutes ? `co ${d.sync_interval_minutes} min` : "wyłączona")}
          ${info ? deviceRows(info) : ""}
        </dl>
        <button class="btn mt-4 w-full" data-action="testSaved">Sprawdź połączenie</button>
      </section>
    </div>

    <section class="panel mt-5 p-5">
      <h2>Ostatnie synchronizacje</h2>
      ${d.sync_logs.length ? `<div class="mt-2 overflow-x-auto"><table class="w-full text-sm">
        <thead><tr class="border-b border-stone-200"><th>Czas</th><th>Tryb</th><th>Wynik</th><th class="num">Nowe odbicia</th><th>Informacje</th></tr></thead>
        <tbody>${d.sync_logs.map((l) => `<tr class="border-b border-stone-100">
          <td class="whitespace-nowrap tabular-nums">${stamp(l.finished_at)}</td>
          <td>${l.trigger === "auto" ? "automatyczna" : "ręczna"}</td>
          <td>${l.ok ? '<span class="tag tag-ok">OK</span>' : '<span class="tag bg-red-100 text-red-900">Błąd</span>'}</td>
          <td class="num">${l.ok ? l.new_punches : ""}</td>
          <td class="break-words">${esc(l.message)}</td></tr>`).join("")}</tbody>
      </table></div>` : '<p class="mt-2 text-sm text-stone-600">Brak wpisów.</p>'}
    </section>`;
}

const row = (name, value) =>
  `<div class="flex justify-between gap-4"><dt class="text-stone-600">${name}</dt><dd class="min-w-0 break-words text-right">${esc(value)}</dd></div>`;
const deviceRows = (i) => [
  row("Urządzenie", i.name), row("Numer seryjny", i.serial || "brak"),
  row("Firmware", i.firmware || "brak"), row("Protokół", i.protocol),
  row("Użytkownicy", i.users),
  row("Zapisane logi", i.logs_capacity ? `${i.logs} z ${i.logs_capacity}` : i.logs),
].join("");

actions.syncNow = (button) => busy(button, "Synchronizuję…", async () => {
  try {
    const result = await api("/api/sync", { method: "POST" });
    toast(`Zsynchronizowano. Nowe odbicia: ${result.new_punches}`);
  } finally {
    await refresh();
  }
});
actions.testSaved = (button) => busy(button, "Łączę…", async () => {
  try {
    await api("/api/device/test", { method: "POST" });
    toast("Terminal odpowiada");
  } finally {
    await refresh();
  }
});

// ---------------------------------------------------------------- pracownicy
async function renderEmployees() {
  const list = await api("/api/employees");
  return `
    <h1>Pracownicy</h1>
    <p class="mt-1 text-sm text-stone-600">Lista pochodzi z terminala. Dane wpisane tutaj nie są nadpisywane przy synchronizacji.</p>
    ${list.length ? `<div class="panel mt-5 overflow-x-auto"><table class="w-full text-sm">
      <thead><tr class="border-b border-stone-200"><th>ID</th><th>Imię i nazwisko</th><th>Karta</th><th class="num">Stawka za godz.</th><th>Stan</th><th></th></tr></thead>
      <tbody>${list.map((e) => `<tr class="border-b border-stone-100 ${e.active ? "" : "text-stone-500"}">
        <td class="tabular-nums">${esc(e.device_user_id)}</td>
        <td class="font-medium">${esc(e.name)}${e.custom_name && e.device_name && e.custom_name !== e.device_name ? `<div class="font-normal text-stone-600">w terminalu: ${esc(e.device_name)}</div>` : ""}</td>
        <td class="tabular-nums">${esc(e.card_number || "")}</td>
        <td class="num whitespace-nowrap">${zl(e.rate_grosze) || '<span class="text-stone-600">brak</span>'}</td>
        <td>${e.active ? '<span class="tag tag-ok">Aktywny</span>' : '<span class="tag tag-muted">Nieaktywny</span>'}
            ${e.on_device ? "" : '<span class="tag tag-muted">Brak w terminalu</span>'}</td>
        <td class="whitespace-nowrap text-right">
          <a class="btn btn-small" href="#raport?pracownik=${e.id}">Raport</a>
          <button class="btn btn-small" data-action="editEmployee" data-id="${e.id}">Edytuj</button></td>
      </tr>`).join("")}</tbody></table></div>`
      : '<div class="panel mt-5 p-6 text-sm">Nie ma jeszcze żadnych pracowników. Ustaw adres terminala w Ustawieniach i uruchom synchronizację na Pulpicie.</div>'}`;
}

actions.editEmployee = async (button) => {
  const employee = (await api("/api/employees")).find((e) => e.id === Number(button.dataset.id));
  const rateText = employee.rate_grosze === null ? "" : (employee.rate_grosze / 100).toFixed(2).replace(".", ",");
  const defaultFrom = `${currentMonth()}-01`;
  dialog.innerHTML = `
    <form class="space-y-4 p-6">
      <h2 class="text-lg">Pracownik nr ${esc(employee.device_user_id)}</h2>
      <div><label class="label" for="e-name">Imię i nazwisko</label>
        <input class="field" id="e-name" maxlength="128" value="${esc(employee.custom_name ?? "")}" placeholder="${esc(employee.device_name || `Pracownik ${employee.device_user_id}`)}">
        <p class="hint">Puste pole oznacza nazwę z terminala.</p></div>
      <fieldset class="rounded-md bg-stone-100 p-4">
        <legend class="sr-only">Stawka godzinowa</legend>
        <div class="grid gap-3 sm:grid-cols-2">
          <div><label class="label" for="e-rate">Stawka za godzinę (zł)</label>
            <input class="field" id="e-rate" inputmode="decimal" autocomplete="off" placeholder="np. 31,50" value="${rateText}"></div>
          <div><label class="label" for="e-from">Obowiązuje od</label>
            <input class="field" id="e-from" type="date" value="${defaultFrom}"></div>
        </div>
        <p class="hint">Przy podwyżce wpisz nową kwotę i datę. Wcześniejsze dni zostaną ze starą stawką. Pierwsza wpisana stawka działa też wstecz. Raporty i wydruki pokazują stawki tylko po włączeniu w Ustawieniach.</p>
        ${employee.rates.length ? `<ul class="mt-3 divide-y divide-stone-300 text-sm">${employee.rates.map((r, i) => `<li class="flex items-center justify-between gap-3 py-1">
          <span>${zl(r.grosze)} ${i ? `od ${plDate(r.valid_from)}` : "(pierwsza stawka)"}</span>
          <button type="button" class="btn btn-small btn-danger" data-action="deleteRate" data-id="${employee.id}" data-rate="${r.id}">Usuń</button></li>`).join("")}</ul>` : ""}
      </fieldset>
      <div class="rounded-md bg-stone-100 p-4 text-sm">
        <p class="font-medium">Podgląd własnych godzin</p>
        <p class="hint">Pracownik wchodzi na <span class="break-all font-medium">${esc(location.origin)}/moje</span>, numer ${esc(employee.device_user_id)}. Widzi tylko swoje godziny i grafik, bez stawki i kwot.</p>
        <p id="pin-result" class="mt-2" aria-live="polite">${employee.has_pin ? "PIN jest nadany." : "Brak dostępu."}</p>
        <div class="mt-3 flex flex-wrap gap-2"><button type="button" class="btn btn-small" data-action="assignPin" data-id="${employee.id}">${employee.has_pin ? "Nadaj nowy PIN" : "Nadaj PIN"}</button>
          <button type="button" class="btn btn-small btn-danger" id="pin-revoke" data-action="revokePin" data-id="${employee.id}" ${employee.has_pin ? "" : "hidden"}>Odbierz dostęp</button></div>
      </div>
      <label class="flex items-center gap-2 text-sm"><input type="checkbox" id="e-active" ${employee.active ? "checked" : ""}> Aktywny (widoczny w zestawieniach)</label>
      <div class="flex justify-end gap-2"><button type="button" class="btn" data-action="closeDialog">Anuluj</button>
        <button class="btn btn-primary">Zapisz</button></div>
    </form>`;
  if (!dialog.open) dialog.showModal();
  $("form", dialog).onsubmit = async (event) => {
    event.preventDefault();
    const text = $("#e-rate").value.trim();
    const from = $("#e-from").value;
    const changed = text !== rateText || from !== defaultFrom;
    if (changed && text && !/^\d{1,5}([.,]\d{1,2})?$/.test(text)) return toast("Wpisz stawkę w złotych, np. 31,50", true);
    if (changed && text && !from) return toast("Podaj datę, od której obowiązuje stawka", true);
    if (!text && rateText) return toast("Żeby skasować stawkę, użyj przycisku Usuń przy niej", true);
    try {
      if (changed && text) {
        await api(`/api/employees/${employee.id}/rates`, { method: "PUT", body: {
          grosze: Math.round(Number(text.replace(",", ".")) * 100), valid_from: from,
        } });
      }
      await api(`/api/employees/${employee.id}`, { method: "PATCH", body: {
        custom_name: $("#e-name").value,
        active: $("#e-active").checked,
      } });
      dialog.close();
      toast("Zapisano pracownika");
      refresh();
    } catch (error) { toast(error.message, true); }
  };
};
actions.deleteRate = async (button) => {
  try {
    await api(`/api/employees/${button.dataset.id}/rates/${button.dataset.rate}`, { method: "DELETE" });
    await actions.editEmployee(button);
    refresh();
    toast("Usunięto stawkę");
  } catch (error) { toast(error.message, true); }
};
actions.assignPin = (button) => busy(button, "Nadaję…", async () => {
  const { pin } = await api(`/api/employees/${button.dataset.id}/pin`, { method: "POST" });
  $("#pin-result").innerHTML = `PIN: <span class="text-2xl font-semibold tabular-nums tracking-widest">${esc(pin)}</span><br>Zapisz go teraz, później nie da się go odczytać. Poprzedni PIN już nie działa.`;
  $("#pin-revoke").hidden = false;
});
actions.revokePin = (button) => busy(button, "Odbieram…", async () => {
  await api(`/api/employees/${button.dataset.id}/pin`, { method: "DELETE" });
  $("#pin-result").textContent = "Brak dostępu.";
  button.hidden = true;
});
actions.closeDialog = () => dialog.close();

// ---------------------------------------------------------------- raport
let report = null; // ostatnio pokazany raport pracownika

function currentMonth() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

async function renderReport(params) {
  const employees = await api("/api/employees");
  const month = params.get("miesiac") || currentMonth();
  const employeeId = params.get("pracownik") || "";
  const csv = `/api/reports/monthly.csv?month=${encodeURIComponent(month)}${employeeId ? `&employee_id=${encodeURIComponent(employeeId)}` : ""}`;
  const body = employeeId ? await reportForEmployee(month, employeeId) : await reportSummary(month);
  return `
    <div class="flex flex-wrap items-end justify-between gap-3">
      <h1>Zestawienie miesięczne</h1>
      <div class="flex flex-wrap items-end gap-3 print:hidden">
        <div><label class="label" for="r-month">Miesiąc</label>
          <input class="field" type="month" id="r-month" value="${esc(month)}" pattern="\\d{4}-\\d{2}" placeholder="RRRR-MM"></div>
        <div><label class="label" for="r-employee">Pracownik</label>
          <select class="field" id="r-employee"><option value="">Wszyscy</option>
          ${employees.map((e) => `<option value="${e.id}" ${String(e.id) === employeeId ? "selected" : ""}>${esc(e.name)}${e.active ? "" : " (nieaktywny)"}</option>`).join("")}</select></div>
        <a class="btn btn-primary" href="${esc(csv.replace("monthly.csv", "monthly.xlsx"))}" download>Pobierz Excel</a>
        <a class="btn" href="${esc(csv)}" download>CSV</a>
        <button class="btn" data-action="print">Drukuj</button>
      </div>
    </div>${body}`;
}
actions.print = () => window.print();

async function reportSummary(month) {
  report = null;
  const rows = await api(`/api/reports/summary?month=${encodeURIComponent(month)}`);
  const paid = rows.some((r) => r.totals.amount_grosze !== null);
  const sum = (key) => rows.reduce((total, r) => total + r.totals[key], 0);
  if (!rows.length) return '<div class="panel mt-5 p-6 text-sm">Brak pracowników do pokazania. Najpierw uruchom synchronizację.</div>';
  return `<div class="panel mt-5 overflow-x-auto"><table class="w-full text-sm">
    <thead><tr class="border-b border-stone-200"><th>Pracownik</th><th class="num">Dni</th><th class="num">Czas pracy</th>${paid ? '<th class="num">Stawka</th><th class="num">Kwota</th>' : ""}<th class="num">Do weryfikacji</th></tr></thead>
    <tbody>${rows.map((r) => `<tr class="border-b border-stone-100">
      <td><a class="text-brand-800 underline" href="#raport?miesiac=${esc(month)}&pracownik=${r.employee.id}">${esc(r.employee.name)}</a></td>
      <td class="num">${r.totals.days_worked}</td><td class="num font-medium">${hhmm(r.totals.worked_minutes)}</td>
      ${paid ? `<td class="num">${r.month_rates.map(zl).join(" / ")}</td><td class="num whitespace-nowrap font-medium">${zl(r.totals.amount_grosze)}</td>` : ""}
      <td class="num">${r.totals.days_to_review ? `<span class="tag tag-review">${r.totals.days_to_review}</span>` : "0"}</td></tr>`).join("")}</tbody>
    <tfoot><tr class="border-t-2 border-stone-300 font-semibold"><td>Razem</td><td class="num">${sum("days_worked")}</td><td class="num">${hhmm(sum("worked_minutes"))}</td>${paid ? `<td></td><td class="num whitespace-nowrap">${zl(sum("amount_grosze"))}</td>` : ""}<td class="num">${sum("days_to_review")}</td></tr></tfoot>
  </table></div>`;
}

function punchTime(punch, day) {
  if (!punch) return '<span class="font-medium text-amber-800">brak</span>';
  const nextDay = punch.timestamp.slice(0, 10) === day ? "" : '<sup title="następny dzień">+1</sup>';
  const manual = punch.edited || punch.source === "manual" ? '<abbr class="no-underline text-brand-800" title="wpisane lub poprawione ręcznie">*</abbr>' : "";
  return clock(punch.timestamp) + nextDay + manual;
}

async function reportForEmployee(month, employeeId) {
  report = await api(`/api/reports/monthly?month=${encodeURIComponent(month)}&employee_id=${encodeURIComponent(employeeId)}`);
  const t = report.totals;
  const paid = t.amount_grosze !== null;
  return `
    <p class="mt-1 text-stone-600">${esc(report.employee.name)}${report.month_rates.length ? `, stawka ${report.month_rates.map(zl).join(" / ")} za godzinę` : ""}</p>
    ${t.days_to_review ? `<p class="mt-4 rounded-md bg-amber-100 px-4 py-3 text-sm text-amber-950">Dni do weryfikacji: ${t.days_to_review}. Suma obejmuje tylko kompletne pary odbić, więc może się jeszcze zmienić.</p>` : ""}
    <div class="panel mt-5 overflow-x-auto"><table class="w-full text-sm">
      <thead><tr class="border-b border-stone-200"><th>Dzień</th><th>Wejście – wyjście</th><th class="num">Czas pracy</th>${paid ? '<th class="num">Kwota</th>' : ""}<th>Status</th><th class="print:hidden"></th></tr></thead>
      <tbody>${report.days.map((d) => `<tr class="border-b border-stone-100 ${d.status === "review" ? "bg-amber-50" : d.weekend ? "bg-stone-50" : ""}">
        <td class="whitespace-nowrap tabular-nums">${d.date.slice(8)}.${d.date.slice(5, 7)} <span class="text-stone-600">${d.weekday}</span></td>
        <td class="tabular-nums">${d.pairs.map((p) => `<div class="whitespace-nowrap">${punchTime(p.start, d.date)} – ${d.status === "in_progress" && !p.end ? "trwa" : punchTime(p.end, d.date)}</div>`).join("")}</td>
        <td class="num font-medium">${d.status === "empty" ? "" : hhmm(d.worked_minutes)}</td>
        ${paid ? `<td class="num whitespace-nowrap">${zl(d.amount_grosze)}</td>` : ""}
        <td>${statusTag(d.status)}${d.shift?.absent ? '<span class="tag tag-muted">Nieobecność</span>' : d.shift ? `<div class="text-stone-600">grafik: ${d.shift.label}</div>` : ""}${d.alerts.map((a) => `<div class="mt-1 text-amber-900">${esc(a)}</div>`).join("")}</td>
        <td class="text-right print:hidden"><button class="btn btn-small" data-action="openDay" data-day="${d.date}" aria-label="Odbicia z dnia ${plDate(d.date)}">${d.status === "review" ? "Popraw" : "Odbicia"}</button></td>
      </tr>`).join("")}</tbody>
      <tfoot><tr class="border-t-2 border-stone-300 font-semibold"><td>Razem</td><td>Dni z odbiciami: ${t.days_worked}</td><td class="num">${hhmm(t.worked_minutes)}</td>${paid ? `<td class="num whitespace-nowrap">${zl(t.amount_grosze)}</td>` : ""}<td colspan="2">${t.days_to_review ? `Do weryfikacji: ${t.days_to_review}` : ""}</td></tr></tfoot>
    </table></div>
    <p class="mt-2 text-sm text-stone-600">* godzina wpisana lub poprawiona ręcznie</p>`;
}

view.addEventListener("change", (event) => {
  if (!["r-month", "r-employee"].includes(event.target.id)) return;
  const month = $("#r-month").value;
  if (!/^\d{4}-\d{2}$/.test(month)) return;
  const employee = $("#r-employee").value;
  location.hash = `raport?miesiac=${month}${employee ? `&pracownik=${employee}` : ""}`;
});

// ---------------------------------------------------------------- korekta dnia
const CODES = { 0: "wejście", 1: "wyjście", 2: "wyjście na przerwę", 3: "powrót z przerwy", 4: "wejście dodatkowe", 5: "wyjście dodatkowe" };
const AUDIT = { create: "Dodano", edit: "Zmieniono", delete: "Usunięto", restore: "Przywrócono" };
const DIRECTIONS = { in: "wejście", out: "wyjście" };
let openDate = null;
let statusMode = false;

const directionSelect = (id, value) => `
  <select class="field" id="${id}" aria-label="Kierunek">
    <option value="">Kierunek z terminala</option>
    ${Object.entries(DIRECTIONS).map(([k, v]) => `<option value="${k}" ${value === k ? "selected" : ""}>${v}</option>`).join("")}
  </select>`;

function describePunch(p) {
  const parts = [p.source === "manual" ? "wpis ręczny" : "z terminala"];
  if (p.source === "device" && CODES[p.punch_code]) parts.push(`klawisz: ${CODES[p.punch_code]}`);
  if (p.direction) parts.push(`ustawiono: ${DIRECTIONS[p.direction]}`);
  if (p.edited && p.device_timestamp && p.device_timestamp !== p.timestamp) parts.push(`oryginał ${stamp(p.device_timestamp)}`);
  if (p.ignored) parts.push("pominięte jako podwójne odbicie");
  return parts.join(", ");
}

function auditLine(a) {
  const when = (ts, dir) => `${stamp(ts)}${dir ? ` (${DIRECTIONS[dir]})` : ""}`;
  const change = a.action === "edit"
    ? `${when(a.old_timestamp, a.old_direction)} na ${when(a.new_timestamp, a.new_direction)}`
    : when(a.new_timestamp || a.old_timestamp, a.new_direction || a.old_direction);
  return `<li>${AUDIT[a.action]}: ${change}. ${esc(a.author)}, ${stamp(a.created_at)}${a.note ? `. Powód: ${esc(a.note)}` : ""}</li>`;
}

async function showDay() {
  const day = report.days.find((d) => d.date === openDate);
  const [settings, audit] = await Promise.all([
    api("/api/settings"), api(`/api/employees/${report.employee.id}/audit?day=${openDate}`),
  ]);
  statusMode = settings.pairing_mode === "status";
  dialog.innerHTML = `<div class="p-6">
    <div class="flex items-start justify-between gap-4">
      <div><h2 class="text-lg">${plDate(day.date)}, ${day.weekday}</h2><p class="text-sm text-stone-600">${esc(report.employee.name)}</p></div>
      <button class="btn btn-small" data-action="closeDialog">Zamknij</button>
    </div>
    ${day.alerts.map((a) => `<p class="mt-3 rounded bg-amber-100 px-3 py-2 text-sm text-amber-950">${esc(a)}</p>`).join("")}
    <ul class="mt-4 divide-y divide-stone-200">
      ${day.punches.map((p) => `<li class="flex items-center justify-between gap-3 py-2 ${p.deleted || p.ignored ? "text-stone-500" : ""}">
        <div><span class="font-medium tabular-nums ${p.deleted ? "line-through" : ""}">${p.timestamp.slice(0, 10) === day.date ? "" : `${plDate(p.timestamp)}, `}${p.timestamp.slice(11, 19)}</span>
          <div class="text-sm">${p.deleted ? "usunięte, " : ""}${describePunch(p)}</div></div>
        <div class="flex shrink-0 gap-2">${p.deleted
          ? `<button class="btn btn-small" data-action="restorePunch" data-id="${p.id}">Przywróć</button>`
          : `<button class="btn btn-small" data-action="editPunch" data-id="${p.id}">Zmień</button>
             <button class="btn btn-small btn-danger" data-action="deletePunch" data-id="${p.id}">Usuń</button>`}</div>
      </li>`).join("") || '<li class="py-2 text-sm text-stone-600">Brak odbić tego dnia.</li>'}
    </ul>
    <form id="punch-form" class="mt-4 space-y-3 rounded-md bg-stone-100 p-4"></form>
    ${audit.length ? `<h3 class="mt-5 text-sm font-semibold">Historia zmian</h3><ul class="mt-1 list-disc space-y-1 pl-5 text-sm text-stone-700">${audit.map(auditLine).join("")}</ul>` : ""}
  </div>`;
  punchForm(null);
  if (!dialog.open) dialog.showModal();
}

function punchForm(punch) {
  const form = $("#punch-form");
  const value = punch ? punch.timestamp.slice(0, 19) : "";
  form.innerHTML = `
    <h3 class="text-sm font-semibold">${punch ? `Zmiana odbicia z ${punch.timestamp.slice(11, 19)}` : "Dodaj brakujące odbicie"}</h3>
    <div class="grid gap-3 sm:grid-cols-2">
      <div><label class="label" for="p-date">Data</label><input class="field" type="date" id="p-date" required value="${value.slice(0, 10) || openDate}"></div>
      <div><label class="label" for="p-time">Godzina</label><input class="field" type="time" id="p-time" step="${punch && value.slice(17) !== "00" ? 1 : 60}" required value="${value.slice(11)}"></div>
    </div>
    ${statusMode ? directionSelect("p-direction", punch?.direction) : ""}
    <div><label class="label" for="p-note">Powód (opcjonalnie)</label><input class="field" id="p-note" maxlength="500" placeholder="np. zapomniana karta"></div>
    <div class="flex justify-end gap-2">${punch ? '<button type="button" class="btn" data-action="cancelEdit">Anuluj</button>' : ""}
      <button class="btn btn-primary">${punch ? "Zapisz zmianę" : "Dodaj odbicie"}</button></div>`;
  form.onsubmit = async (event) => {
    event.preventDefault();
    const time = $("#p-time").value;
    const body = {
      timestamp: `${$("#p-date").value}T${time.length === 5 ? `${time}:00` : time.slice(0, 8)}`,
      direction: statusMode ? $("#p-direction").value || null : punch?.direction ?? null,
      note: $("#p-note").value,
    };
    if (statusMode && !punch && !body.direction) return toast("Wybierz kierunek: wejście albo wyjście", true);
    await changePunch(() => punch
      ? api(`/api/punches/${punch.id}`, { method: "PATCH", body })
      : api("/api/punches", { method: "POST", body: { ...body, employee_id: report.employee.id } }),
    punch ? "Zmieniono odbicie" : "Dodano odbicie");
  };
  if (punch) $("#p-time").focus();
}

async function changePunch(request, message) {
  try {
    await request();
    await refresh();
    await showDay();
    toast(message);
  } catch (error) { toast(error.message, true); }
}

const findPunch = (id) => report.days.flatMap((d) => d.punches).find((p) => p.id === Number(id));
actions.openDay = (button) => {
  openDate = button.dataset.day;
  showDay().catch((error) => toast(error.message, true));
};
actions.editPunch = (button) => punchForm(findPunch(button.dataset.id));
actions.cancelEdit = () => punchForm(null);
actions.deletePunch = (button) => changePunch(
  () => api(`/api/punches/${button.dataset.id}?note=${encodeURIComponent($("#p-note").value)}`, { method: "DELETE" }),
  "Usunięto odbicie. Możesz je przywrócić.");
actions.restorePunch = (button) => changePunch(
  () => api(`/api/punches/${button.dataset.id}/restore`, { method: "POST" }), "Przywrócono odbicie");

// ---------------------------------------------------------------- grafik
let plan = null; // ostatnio pokazany tydzień
let lastHours = { start: null, end: null }; // podpowiedź dla kolejnej zmiany
const WEEK = ["pn", "wt", "śr", "cz", "pt", "so", "nd"];
const localToday = () => {
  const now = new Date();
  return `${currentMonth()}-${String(now.getDate()).padStart(2, "0")}`;
};

async function renderSchedule(params) {
  const day = params.get("tydzien") || localToday();
  plan = await api(`/api/schedule?day=${encodeURIComponent(day)}`);
  const today = localToday();
  const cell = (e, d, i) => {
    const s = e.shifts[d];
    const look = !s ? "text-stone-500 hover:bg-stone-100"
      : s.absent ? "bg-stone-200 text-stone-700" : "bg-brand-100 font-medium text-brand-900";
    return `<td class="p-1 ${i > 4 ? "bg-stone-50" : ""}"><button class="min-h-12 w-full rounded px-1 py-2 text-center tabular-nums ${look}"
      data-action="editShift" data-id="${e.id}" data-day="${d}" aria-label="${esc(e.name)}, ${plDate(d)}">${!s ? '<span class="print:hidden">+</span>'
      : s.absent ? "nieob." : s.label}${s?.note ? `<span class="block text-xs font-normal">${esc(s.note)}</span>` : ""}</button></td>`;
  };
  return `
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div><h1>Grafik</h1><p class="mt-1 text-stone-600">${plDate(plan.days[0])} – ${plDate(plan.days[6])}</p></div>
      <div class="flex flex-wrap gap-2 print:hidden">
        <a class="btn" href="#grafik?tydzien=${plan.previous}">Poprzedni</a>
        <a class="btn" href="#grafik">Dziś</a>
        <a class="btn" href="#grafik?tydzien=${plan.next}">Następny</a>
        <button class="btn" data-action="copyWeek">Kopiuj poprzedni tydzień</button>
        <a class="btn btn-primary" href="/api/schedule.xlsx?day=${plan.start}" download>Pobierz Excel</a>
      </div>
    </div>
    ${plan.employees.length ? `<div class="panel mt-5 overflow-x-auto"><table class="w-full min-w-[56rem] table-fixed text-sm">
      <thead><tr class="border-b border-stone-200"><th class="w-40">Pracownik</th>${plan.days.map((d, i) => `<th class="text-center ${d === today ? "bg-orange-100 text-stone-900" : ""}">${WEEK[i]} ${d.slice(8)}.${d.slice(5, 7)}</th>`).join("")}<th class="num w-16">Dni</th></tr></thead>
      <tbody>${plan.employees.map((e) => `<tr class="border-b border-stone-100"><td class="break-words align-middle font-medium">${esc(e.name)}</td>
        ${plan.days.map((d, i) => cell(e, d, i)).join("")}<td class="num align-middle">${e.days_planned || ""}</td></tr>`).join("")}</tbody>
      <tfoot><tr class="border-t-2 border-stone-300 font-semibold"><td>Osób na zmianie</td>${plan.people.map((n) => `<td class="text-center">${n || ""}</td>`).join("")}<td class="num">${plan.people.reduce((a, b) => a + b, 0)}</td></tr></tfoot>
    </table></div>
    <p class="mt-2 text-sm text-stone-600 print:hidden">Dotknij pola, żeby zaznaczyć dzień pracy. Godziny są opcjonalne. Gdy ktoś miał pracować i nie odbije się ani razu, dzień trafi w raporcie do weryfikacji.</p>`
    : '<div class="panel mt-5 p-6 text-sm">Brak pracowników. Najpierw uruchom synchronizację na Pulpicie.</div>'}`;
}

actions.copyWeek = (button) => busy(button, "Kopiuję…", async () => {
  const { added } = await api(`/api/schedule/copy?day=${plan.start}`, { method: "POST" });
  await refresh();
  toast(added ? `Skopiowano dni: ${added}. Wcześniejsze wpisy zostały.` : "Nie było czego kopiować");
});

actions.editShift = (button) => {
  const employee = plan.employees.find((e) => e.id === Number(button.dataset.id));
  const day = button.dataset.day;
  const shift = employee.shifts[day];
  const hours = shift && !shift.absent ? shift : lastHours;
  const mode = !hours.start ? "flex" : hours.end ? "range" : "from";
  dialog.innerHTML = `
    <form class="space-y-4 p-6">
      <div><h2 class="text-lg">${esc(employee.name)}</h2><p class="text-sm text-stone-600">${WEEK[plan.days.indexOf(day)]}, ${plDate(day)}</p></div>
      <div id="g-hours" class="grid grid-cols-2 gap-3">
        <div class="col-span-2"><label class="label" for="g-mode">Godziny</label><select class="field" id="g-mode">
          ${[["flex", "Elastyczne (sam dzień)"], ["from", "Od godziny"], ["range", "Od – do"]].map(([v, t]) => `<option value="${v}" ${v === mode ? "selected" : ""}>${t}</option>`).join("")}</select></div>
        <div id="g-start-box"><label class="label" for="g-start">Od</label><input class="field" type="time" id="g-start" value="${hours.start || "10:00"}"></div>
        <div id="g-end-box"><label class="label" for="g-end">Do</label><input class="field" type="time" id="g-end" value="${hours.end || "18:00"}"></div>
        <p id="g-hint" class="hint col-span-2">Koniec po północy wpisz normalnie, np. 16:00 do 01:00.</p>
      </div>
      <label class="flex items-center gap-2 text-sm"><input type="checkbox" id="g-absent" ${shift?.absent ? "checked" : ""}> Nieobecność (bez ostrzeżenia o braku odbić)</label>
      <div><label class="label" for="g-note">Notatka (opcjonalnie)</label><input class="field" id="g-note" maxlength="60" placeholder="np. kuchnia" value="${esc(shift?.note ?? "")}"></div>
      <fieldset><legend class="label">Ustaw w dniach</legend><div class="flex flex-wrap gap-x-4 gap-y-2">
        ${plan.days.map((d, i) => `<label class="flex items-center gap-1 text-sm"><input type="checkbox" name="day" value="${d}" ${d === day ? "checked" : ""}>${WEEK[i]}${employee.shifts[d] && d !== day ? " (zajęte)" : ""}</label>`).join("")}</div></fieldset>
      <div class="flex justify-end gap-2">${shift ? '<button type="button" class="btn btn-danger mr-auto" id="g-delete">Usuń z grafiku</button>' : ""}
        <button type="button" class="btn" data-action="closeDialog">Anuluj</button><button class="btn btn-primary">Zapisz</button></div>
    </form>`;
  const finish = async (request, message) => {
    try {
      await request;
      dialog.close();
      await refresh();
      toast(message);
    } catch (error) { toast(error.message, true); }
  };
  const absent = $("#g-absent");
  const hoursMode = $("#g-mode");
  const toggle = () => {
    $("#g-hours").hidden = absent.checked;
    $("#g-start-box").hidden = hoursMode.value === "flex";
    $("#g-end-box").hidden = $("#g-hint").hidden = hoursMode.value !== "range";
  };
  absent.onchange = hoursMode.onchange = toggle;
  toggle();
  if (shift) {
    $("#g-delete").onclick = () => finish(
      api(`/api/schedule?employee_id=${employee.id}&day=${day}`, { method: "DELETE" }), "Usunięto z grafiku");
  }
  $("form", dialog).onsubmit = (event) => {
    event.preventDefault();
    const days = [...dialog.querySelectorAll("[name=day]:checked")].map((el) => el.value);
    if (!days.length) return toast("Zaznacz co najmniej jeden dzień", true);
    const start = hoursMode.value === "flex" ? null : $("#g-start").value.slice(0, 5);
    const end = hoursMode.value === "range" ? $("#g-end").value.slice(0, 5) : null;
    if (!absent.checked && (start === "" || end === "")) return toast("Wpisz godzinę", true);
    if (!absent.checked) lastHours = { start, end };
    finish(api("/api/schedule", { method: "PUT", body: {
      employee_id: employee.id, days, start, end, absent: absent.checked, note: $("#g-note").value,
    } }), "Zapisano grafik");
  };
  dialog.showModal();
};

// ---------------------------------------------------------------- ustawienia
const input = (name, label, attrs, hint = "") => `<div>
  <label class="label" for="s-${name}">${label}</label>
  <input class="field" id="s-${name}" name="${name}" ${attrs}>${hint ? `<p class="hint">${hint}</p>` : ""}</div>`;
const select = (name, label, options, current, hint = "") => `<div>
  <label class="label" for="s-${name}">${label}</label>
  <select class="field" id="s-${name}" name="${name}">${options.map(([v, t]) => `<option value="${v}" ${v === current ? "selected" : ""}>${t}</option>`).join("")}</select>
  ${hint ? `<p class="hint">${hint}</p>` : ""}</div>`;
const check = (name, label, checked, hint = "") => `<div>
  <label class="flex items-start gap-2 text-sm font-medium"><input class="mt-0.5" type="checkbox" name="${name}" ${checked ? "checked" : ""}>${label}</label>
  ${hint ? `<p class="hint pl-6">${hint}</p>` : ""}</div>`;
const number = (value, min, max) => `type="number" required step="1" min="${min}" max="${max}" value="${value}"`;

async function renderSettings() {
  const s = await api("/api/settings");
  return `
  <h1>Ustawienia</h1>
  <form id="settings-form" class="mt-5 space-y-5">
    <section class="panel p-5"><h2>Terminal</h2>
      <div class="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        ${input("device_ip", "Adres IP", `required value="${esc(s.device_ip)}"`)}
        ${input("device_port", "Port", number(s.device_port, 1, 65535))}
        ${input("comm_key", "Klucz komunikacji (Comm Key)", number(s.comm_key, 0, 999999999), "0 oznacza brak klucza.")}
        ${select("device_protocol", "Protokół", [["auto", "Automatycznie (TCP, potem UDP)"], ["tcp", "Tylko TCP"], ["udp", "Tylko UDP"]], s.device_protocol)}
        ${input("device_timeout", "Limit czasu (s)", number(s.device_timeout, 1, 120))}
        ${input("connect_retries", "Liczba prób połączenia", number(s.connect_retries, 1, 10))}
        ${select("device_encoding", "Kodowanie nazwisk", [["utf-8", "UTF-8"], ["cp1250", "Windows-1250"], ["iso-8859-2", "ISO-8859-2"]], s.device_encoding, "Zmień, jeśli z nazwisk znikają polskie litery.")}
      </div>
      <div class="mt-5 space-y-3">
        ${check("lock_device_during_read", "Blokuj terminal na czas odczytu", s.lock_device_during_read, "Na kilka sekund nie da się odbić, za to lista logów jest spójna.")}
        ${check("auto_set_device_time", "Koryguj zegar terminala podczas synchronizacji", s.auto_set_device_time, "Ustawia czas serwera, gdy różnica przekracza minutę. Obejmuje też zmianę czasu letni/zimowy.")}
        ${check("mock_mode", "Tryb symulatora", s.mock_mode, "Wygenerowane dane w osobnej bazie. Prawdziwa ewidencja pozostaje nietknięta.")}
      </div>
      <div class="mt-5 flex flex-wrap gap-2">
        <button type="button" class="btn" data-action="testForm">Testuj połączenie</button>
        <button type="button" class="btn" data-action="setTime">Ustaw zegar terminala</button>
      </div>
      <div id="test-result" class="mt-3 text-sm" aria-live="polite"></div>
    </section>

    <section class="panel p-5"><h2>Synchronizacja i czas pracy</h2>
      <div class="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        ${input("sync_interval_minutes", "Synchronizuj co (min)", number(s.sync_interval_minutes, 0, 1440), "0 wyłącza synchronizację w tle.")}
        ${select("pairing_mode", "Łączenie odbić", [["chronological", "Według kolejności"], ["status", "Według klawisza wejście/wyjście"]], s.pairing_mode, "Druga opcja działa tylko, gdy pracownicy wybierają kierunek na terminalu.")}
        ${input("duplicate_window_seconds", "Podwójne odbicie w ciągu (s)", number(s.duplicate_window_seconds, 0, 3600), "Kolejne odbicie w tym czasie jest pomijane. 0 wyłącza.")}
        ${input("day_start_hour", "Doba zaczyna się o godzinie", number(s.day_start_hour, 0, 12), "Dla zmian po północy ustaw np. 4: wyjście o 02:00 zaliczy się do poprzedniego dnia.")}
        ${input("timezone", "Strefa czasowa", `required value="${esc(s.timezone)}"`)}
      </div>
      <div class="mt-5">${check("show_amounts", "Pokazuj stawki i kwoty w raportach", s.show_amounts, "Dotyczy też wydruku, Excela i CSV. Wpisane stawki zostają zapisane także po wyłączeniu.")}</div>
      <p class="hint mt-4">Zmiana tych ustawień przelicza wszystkie raporty, także z poprzednich miesięcy.</p>
    </section>
    <button class="btn btn-primary">Zapisz ustawienia</button>
  </form>`;
}

function readSettings() {
  const form = $("#settings-form");
  if (!form.reportValidity()) return null;
  const values = {};
  for (const el of form.elements) {
    if (!el.name) continue;
    values[el.name] = el.type === "checkbox" ? el.checked : el.type === "number" ? Number(el.value) : el.value;
  }
  return values;
}

document.addEventListener("submit", async (event) => {
  if (event.target.id !== "settings-form") return;
  event.preventDefault();
  const values = readSettings();
  if (!values) return;
  try {
    const saved = await api("/api/settings", { method: "PUT", body: values });
    $("#mock-banner").hidden = !saved.mock_mode;
    toast("Zapisano ustawienia");
  } catch (error) { toast(error.message, true); }
});

actions.testForm = (button) => {
  const values = readSettings();
  if (!values) return;
  const result = $("#test-result");
  result.innerHTML = "";
  busy(button, "Łączę…", async () => {
    try {
      const info = await api("/api/device/test", { method: "POST", body: values });
      result.innerHTML = `<p class="font-medium text-emerald-800">Połączono</p>
        <dl class="mt-1 max-w-md space-y-1">${deviceRows(info)}${row("Czas w terminalu", stamp(info.device_time))}</dl>
        ${info.warnings.map((w) => `<p class="mt-1 text-amber-900">${esc(w)}</p>`).join("")}`;
    } catch (error) {
      result.innerHTML = `<p class="font-medium text-red-800">Nie udało się połączyć</p><p>${esc(error.message)}</p>`;
    }
  });
};
actions.setTime = (button) => {
  if (!confirm("Ustawić zegar zapisanego w ustawieniach terminala na czas serwera?")) return;
  busy(button, "Ustawiam…", async () => {
    const info = await api("/api/device/set-time", { method: "POST" });
    toast(`Czas w terminalu: ${stamp(info.device_time)}`);
  });
};

// ---------------------------------------------------------------- nawigacja
const pages = { pulpit: renderDashboard, raport: renderReport, grafik: renderSchedule, pracownicy: renderEmployees, ustawienia: renderSettings };
let renderId = 0;

function route() {
  const [name, query] = location.hash.slice(1).split("?");
  return { name: pages[name] ? name : "pulpit", params: new URLSearchParams(query) };
}

async function refresh() {
  const id = ++renderId;
  const { name, params } = route();
  document.querySelectorAll(".nav-link").forEach((link) => {
    if (link.hash === `#${name}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  try {
    const html = await pages[name](params);
    if (id === renderId) view.innerHTML = html; // użytkownik mógł już przejść dalej
  } catch (error) {
    if (id === renderId) view.innerHTML = `<div class="panel p-6"><p class="font-medium text-red-800">${esc(error.message)}</p><button class="btn mt-3" data-action="retry">Spróbuj ponownie</button></div>`;
  }
}
actions.retry = refresh;

window.addEventListener("hashchange", () => { dialog.close(); refresh(); });
setInterval(() => {
  const active = document.activeElement;
  if (route().name === "pulpit" && !document.hidden && !view.contains(active)) refresh();
}, 20000);

api("/api/settings").then((s) => { $("#mock-banner").hidden = !s.mock_mode; }).catch(() => {});
refresh();
