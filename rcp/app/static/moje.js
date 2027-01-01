"use strict";
const $ = (selector) => document.querySelector(selector);
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const hhmm = (minutes) => `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
const MONTHS = ["Styczeń", "Luty", "Marzec", "Kwiecień", "Maj", "Czerwiec", "Lipiec", "Sierpień", "Wrzesień", "Październik", "Listopad", "Grudzień"];
const now = new Date();
let month = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;

async function api(path, body) {
  let response;
  try {
    response = await fetch(`/api/moje/${path}`, body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("Brak połączenia. Sprawdź Wi-Fi.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error(typeof data?.detail === "string" ? data.detail : "Coś poszło nie tak");
    error.status = response.status;
    throw error;
  }
  return data;
}

function shiftMonth(step) {
  const [year, number] = month.split("-").map(Number);
  const date = new Date(year, number - 1 + step, 1);
  month = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
  show();
}

function time(punch, day) {
  if (!punch) return '<span class="text-amber-800">brak</span>';
  return punch.timestamp.slice(11, 16) + (punch.timestamp.slice(0, 10) === day ? "" : "<sup>+1</sup>") + (punch.manual ? "*" : "");
}

function dayRow(d) {
  const spans = d.pairs.map((p) => `${time(p.start, d.date)} – ${d.status === "in_progress" && !p.end ? "trwa" : time(p.end, d.date)}`).join("<br>");
  const plan = d.shift ? (d.shift.absent ? "nieobecność" : `grafik: ${d.shift.label}`) + (d.shift.note ? `, ${esc(d.shift.note)}` : "") : "";
  return `<li class="flex items-start gap-4 px-4 py-3 ${d.status === "review" ? "bg-amber-50" : d.weekend ? "bg-stone-50" : ""}">
    <span class="w-20 shrink-0 tabular-nums">${d.date.slice(8)}.${d.date.slice(5, 7)} <span class="text-stone-600">${d.weekday}</span></span>
    <span class="grow tabular-nums">${spans}${plan ? `<span class="block text-sm text-stone-600">${plan}</span>` : ""}
      ${d.status === "review" ? '<span class="block text-sm text-amber-900">Brakuje odbicia. Zgłoś to kierownikowi.</span>' : ""}</span>
    <span class="font-medium tabular-nums">${d.pairs.length ? hhmm(d.worked_minutes) : ""}</span></li>`;
}

async function show() {
  const wanted = month;
  try {
    const r = await api(`godziny?month=${wanted}`);
    if (wanted !== month) return;
    const days = r.days.filter((d) => d.pairs.length || d.shift || d.status === "review");
    $("#hours").innerHTML = `
      <h1>${esc(r.name)}</h1>
      <div class="mt-4 flex items-center justify-between">
        <button class="btn" data-step="-1" aria-label="Poprzedni miesiąc">←</button>
        <h2 class="text-lg">${MONTHS[Number(r.month.slice(5)) - 1]} ${r.month.slice(0, 4)}</h2>
        <button class="btn" data-step="1" aria-label="Następny miesiąc">→</button>
      </div>
      <div class="panel mt-4 p-5"><p class="text-stone-600">Przepracowane godziny</p>
        <p class="text-4xl font-semibold tabular-nums">${hhmm(r.totals.worked_minutes)}</p>
        <p class="mt-1 text-sm text-stone-600">Dni w pracy: ${r.totals.days_worked}${r.totals.days_to_review ? `, do wyjaśnienia: ${r.totals.days_to_review}` : ""}</p></div>
      ${days.length ? `<ul class="panel mt-4 divide-y divide-stone-200 overflow-hidden">${days.map(dayRow).join("")}</ul>
      <p class="mt-2 text-sm text-stone-600">* godzina wpisana ręcznie. Ostatnie odbicia mogą pojawić się z opóźnieniem.</p>`
        : '<p class="panel mt-4 p-5 text-sm">Brak odbić i grafiku w tym miesiącu.</p>'}`;
    visible(true);
  } catch (error) {
    if (error.status === 401) return visible(false);
    visible(true);
    $("#hours").innerHTML = `<div class="panel p-5"><p class="text-red-800">${esc(error.message)}</p><button class="btn mt-3" data-step="0">Spróbuj ponownie</button></div>`;
  }
}

function visible(loggedIn) {
  $("#login").hidden = loggedIn;
  $("#hours").hidden = $("#logout").hidden = !loggedIn;
  if (!loggedIn) $("#hours").innerHTML = "";
}

$("#hours").addEventListener("click", (event) => {
  const button = event.target.closest("[data-step]");
  if (button) shiftMonth(Number(button.dataset.step));
});
$("#login").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("#error").textContent = "";
  try {
    await api("login", { number: $("#number").value, pin: $("#pin").value });
    await show();
  } catch (error) {
    $("#error").textContent = error.message;
  }
  $("#pin").value = "";
});
$("#logout").addEventListener("click", async () => {
  try { await api("logout", {}); visible(false); } catch (error) { alert(error.message); }
});
show();
