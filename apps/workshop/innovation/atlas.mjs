import { budget, housingOutcomes, recommendHousing, brierScore, canScore, csv } from "./model.mjs";

const byId = (id) => document.getElementById(id);
const money = (millions) => "€" + millions + "m";
const calendar = new Intl.DateTimeFormat("en", { dateStyle: "long", timeZone: "UTC" });
const outcomesTable = (rows, headings) => {
  const table = node("table");
  table.createTHead().append(node("tr", "", headings.map((heading) => {
    const cell = node("th", heading);
    cell.scope = "col";
    return cell;
  })));
  const body = table.createTBody();
  for (const [label, ...values] of rows) {
    const title = node("th", label);
    title.scope = "row";
    body.append(node("tr", "", [title, ...values.map((value) => node("td", value))]));
  }
  return table;
};

function node(tag, label = "", children = []) {
  const element = document.createElement(tag);
  element.textContent = label;
  element.append(...children);
  return element;
}

function link(label, url) {
  const anchor = node("a", label);
  anchor.href = url;
  return anchor;
}

function downloadCsv(filename, rows) {
  const url = URL.createObjectURL(new Blob([csv(rows)], { type: "text/csv;charset=utf-8" }));
  const anchor = link("", url);
  anchor.download = filename;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

byId("comparison").addEventListener("submit", (event) => {
  event.preventDefault();
  const fields = new FormData(event.currentTarget);
  const columns = [
    ["System", "system"], ["Picks per hour", "throughput"],
    ["Interventions per shift", "interventions"], ["Evidence URL", "source"]
  ];
  downloadCsv("robotics-comparison.csv", [
    ["Evidence", "Vendor A", "Vendor B"],
    ...columns.map(([label, field]) => [label, fields.get(field + "A"), fields.get(field + "B")])
  ]);
});

function renderHousing() {
  const relief = Number(byId("relief").value);
  byId("building").max = budget - relief;
  const building = Number(byId("building").value);
  const conversion = budget - relief - building;
  const pressure = Number(byId("pressure").value);
  const cost = Number(byId("capacity").value);
  const priority = byId("priority").value;
  const conditions = { pressure, cost };
  const user = housingOutcomes({ relief, building, conversion }, conditions);
  const model = recommendHousing(conditions, priority);
  for (const [id, value] of Object.entries({
    "relief-value": money(relief), "building-value": money(building), conversion: money(conversion),
    "pressure-value": pressure, "capacity-value": cost.toFixed(1) + "×"
  })) byId(id).textContent = value;
  byId("policy-results").replaceChildren(
    node("h3", "What each allocation produces"),
    outcomesTable([
      ["Rent support", money(relief), money(model.allocation.relief)],
      ["New construction", money(building), money(model.allocation.building)],
      ["Conversions", money(conversion), money(model.allocation.conversion)],
      ["At-risk households helped in year one", user.households, model.outcomes.households],
      ["Affordable homes added in five years", user.homes, model.outcomes.homes]
    ], ["Measure", "Your plan", "Model"]),
    node("p", "The model weights year-one help and five-year homes using the priority you selected.")
  );
}
byId("policy").addEventListener("input", renderHousing);
renderHousing();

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
      ["Fixed baseline", "50%", typeof outcome === "boolean" ? brierScore(50, outcome).toFixed(3) : "Pending", "Equal odds"],
      ...official.map((entry) => [entry.model, entry.p + "%",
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
      button.className = "atlas-button";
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
