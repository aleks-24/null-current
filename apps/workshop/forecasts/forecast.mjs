import { brierScore, canScore } from "../models.mjs";
import { outcomesTable, node, link, downloadCsv } from "../ui.mjs";

const byId = (id) => document.getElementById(id);
const calendar = new Intl.DateTimeFormat("en", { dateStyle: "long", timeZone: "UTC" });

function forecastChance(probability) {
  const meter = node("meter");
  meter.max = 100;
  meter.value = probability;
  meter.setAttribute("aria-hidden", "true");
  const view = node("span", "", [node("span", probability + "%"), meter]);
  view.className = "chance";
  return view;
}

const storageKey = "null-current-forecasts-v1";
function readPredictions() {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    return Array.isArray(saved) ? saved.filter((entry) => entry && typeof entry.id === "string"
      && typeof entry.p === "number" && entry.p >= 0 && entry.p <= 100
      && Number.isFinite(Date.parse(entry.at))) : [];
  } catch {
    return [];
  }
}

async function loadLedger() {
  const response = await fetch("./ledger.json");
  if (!response.ok) throw new Error("Ledger request failed");
  const ledger = await response.json();
  const saved = readPredictions();
  const exportButton = byId("export-forecasts");
  const updateExport = () => { exportButton.disabled = !saved.length; };
  exportButton.addEventListener("click", () => downloadCsv("my-forecasts.csv", [
    ["Question", "Chance (%)", "Recorded UTC"],
    ...saved.map((entry) => [entry.id, entry.p, entry.at])
  ]));
  const list = byId("forecast-list");
  list.replaceChildren();
  for (const question of ledger.questions) {
    const article = node("article");
    article.className = "forecast";
    const deadline = new Date(question.closesAt);
    const description = node("p");
    description.append(question.id, " · Closes ", calendar.format(deadline), ", 23:59 UTC · ", link(question.source, question.url));
    article.append(node("h3", question.question), description, node("p", question.rule));
    const official = ledger.forecasts.filter((entry) => entry.id === question.id);
    const outcome = question.resolution?.occurred;
    if (typeof outcome === "boolean") {
      const score = outcome ? "Yes" : "No";
      article.append(node("p", score + " · ", [link("Resolution evidence", question.resolution.url)]));
    }
    article.append(outcomesTable([
      ["Fixed baseline", forecastChance(50), typeof outcome === "boolean" ? brierScore(50, outcome).toFixed(3) : "Pending", "Equal odds"],
      ...official.map((entry) => [entry.model, forecastChance(entry.p),
        canScore(entry, question) ? brierScore(entry.p, outcome).toFixed(3) : "Pending", entry.reason + " Recorded " + calendar.format(new Date(entry.at)) + "."])
    ], ["Forecaster", "Chance", "Brier error", "Reason"]));
    const feedback = node("p");
    feedback.className = "forecast-status";
    feedback.setAttribute("role", "status");
    const showEntry = (entry, suffix = "") => {
      feedback.textContent = "Your recorded forecast is " + entry.p + "% · " + new Date(entry.at).toLocaleDateString() + suffix;
    };
    const existing = saved.find((entry) => entry.id === question.id);
    if (existing) showEntry(existing);
    if (!existing && typeof outcome !== "boolean" && Date.now() < deadline.getTime()) {
      const form = node("form");
      form.className = "forecast-form";
      const probability = node("input");
      probability.type = "number";
      probability.min = "0";
      probability.max = "100";
      probability.step = "1";
      probability.required = true;
      const button = node("button", "Record forecast");
      button.className = "button";
      button.type = "submit";
      form.append(node("label", "Your chance of yes (%)", [probability]), button);
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        if (Date.now() >= deadline.getTime()) {
          feedback.textContent = "The forecast window has closed.";
          return;
        }
        if (!probability.checkValidity()) return;
        const entry = { id: question.id, p: Number(probability.value), at: new Date().toISOString() };
        const latest = readPredictions();
        const previous = latest.find((item) => item.id === question.id);
        if (previous) {
          saved.splice(0, saved.length, ...latest);
          showEntry(previous);
          probability.disabled = true;
          button.disabled = true;
          updateExport();
          return;
        }
        for (const item of latest) {
          if (!saved.some((local) => local.id === item.id)) saved.push(item);
        }
        saved.push(entry);
        let suffix = "";
        try {
          localStorage.setItem(storageKey, JSON.stringify(saved));
        } catch {
          suffix = ". Browser storage is unavailable. Download a copy before leaving.";
        }
        showEntry(entry, suffix);
        probability.disabled = true;
        button.disabled = true;
        updateExport();
      });
      article.append(form);
    }
    article.append(feedback);
    list.append(article);
  }
  updateExport();

  const forecasters = [...new Set(ledger.forecasts.map((entry) => entry.model))];
  const comparable = ledger.questions.filter((question) => forecasters.every((model) =>
    ledger.forecasts.some((entry) => entry.model === model && entry.id === question.id && canScore(entry, question)))
    && typeof question.resolution?.occurred === "boolean");
  if (comparable.length) {
    const rows = ["Fixed baseline", ...forecasters].map((model) => {
      const error = comparable.reduce((sum, question) => {
        const entry = ledger.forecasts.find((entry) => entry.model === model && entry.id === question.id);
        return sum + brierScore(entry?.p ?? 50, question.resolution.occurred);
      }, 0);
      return [model, comparable.length, (error / comparable.length).toFixed(3)];
    }).sort((a, b) => Number(a[2]) - Number(b[2]));
    byId("scoreboard").append(node("h3", "Scores on shared resolved questions"),
      outcomesTable(rows, ["Forecaster", "Scored", "Mean Brier error"]));
  } else {
    byId("scoreboard").append(node("p", "Model scores appear when the questions resolve."));
  }

  byId("citation-search").addEventListener("submit", (event) => {
    event.preventDefault();
    const query = byId("claim").value.trim().toLowerCase();
    const results = byId("citation-results");
    const matches = query ? ledger.questions.filter((question) =>
      [question.id, question.question, question.url].some((field) => field.toLowerCase().includes(query))
      || query.includes(question.id.toLowerCase()) || query.includes(question.url.toLowerCase())) : [];
    results.replaceChildren();
    if (!matches.length) {
      results.append(node("p", "No question in this ledger matches. Try its ID, title, or source link."));
    }
    for (const question of matches) {
      const card = node("article");
      card.className = "citation-card";
      card.append(node("h3", question.question),
        node("p", question.id + " · Closes " + calendar.format(new Date(question.closesAt))),
        node("p", question.rule), link(question.source, question.url));
      for (const entry of ledger.forecasts.filter((item) => item.id === question.id)) {
        card.append(node("p", entry.model + " · " + entry.p + "% · " + calendar.format(new Date(entry.at))));
      }
      results.append(card);
    }
  });
}

loadLedger().catch(() => {
  byId("forecast-list").replaceChildren(node("p", "The forecast ledger could not load. Reload the page to try again."));
});
