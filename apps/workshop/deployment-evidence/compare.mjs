import { node, outcomesTable, downloadCsv } from "../ui.mjs";

const form = document.querySelector("#comparison");
const output = document.querySelector("#comparison-results");
const exportButton = document.querySelector("#export-comparison");
const fromCase = new URLSearchParams(location.search).get("case") === "fleet-feet";
const example = {
  systemA: "Example: mobile arm", hoursA: "4", picksA: "1360", interventionsA: "12",
  systemB: "Example: gantry picker", hoursB: "4", picksB: "1180", interventionsB: "4",
  conditions: "matched",
};
let exampleMode = false;
let exportRows = [];

function rate(count, hours) {
  if (count === "" || Number(hours) <= 0) return "";
  const result = Number(count) / Number(hours);
  return Number.isFinite(result) ? Number(result.toFixed(2)) : "";
}

function assess(values, hasAllRates) {
  const a = values.get("hoursA");
  const b = values.get("hoursB");
  const conditions = values.get("conditions");
  if (conditions === "different" || (a && b && Number(a) !== Number(b))) {
    return "Trial conditions differ. Use these rates as observations and repeat the trial under matching conditions before attributing any gain.";
  }
  if (conditions !== "matched" || !hasAllRates) {
    return "Some evidence is missing. Confirm the trial conditions and record hours, picks and interventions for both setups.";
  }
  return "The recorded trial conditions match. Check the source records and repeat on a typical shift before making a buying decision.";
}

function compare() {
  const values = new FormData(form);
  const picks = ["A", "B"].map((side) => rate(values.get("picks" + side), values.get("hours" + side)));
  const interventions = ["A", "B"].map((side) => rate(values.get("interventions" + side), values.get("hours" + side)));
  const assessment = assess(values, [...picks, ...interventions].every((value) => value !== ""));
  const headings = ["Evidence", "Trial A", "Trial B"];
  const rows = [
    ...[
      ["Setup", "system"], ["Trial hours", "hours"], ["Accepted picks", "picks"],
      ["Staff interventions", "interventions"], ["Source link", "source"],
    ].map(([label, field]) => [label, values.get(field + "A"), values.get(field + "B")]),
    ["Picks per hour", ...picks],
    ["Interventions per hour", ...interventions],
  ];
  const label = exampleMode ? "Illustrative example" : "User-entered observations";
  const conditionLabel = form.elements.conditions.selectedOptions[0].textContent;
  exportRows = [headings, ...rows, ["Conditions reported", conditionLabel, ""],
    ["Data status", label, ""], ["Assessment", assessment, ""]];
  if (fromCase) exportRows.push(["Case reference", "Fleet Feet warehouse rollout", ""]);
  const displayRows = rows.map(([name, a, b]) => [name, a === "" ? "Unknown" : a, b === "" ? "Unknown" : b]);
  output.replaceChildren(node("h3", exampleMode ? "Illustrative comparison" : "Your trial comparison"),
    node("p", assessment), outcomesTable(displayRows, headings));
  exportButton.disabled = [...picks, ...interventions].every((value) => value === "");
}

function loadExample() {
  form.reset();
  exampleMode = true;
  for (const [field, value] of Object.entries(example)) form.elements[field].value = value;
  compare();
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  compare();
});
form.addEventListener("input", () => {
  exportButton.disabled = true;
  output.replaceChildren(node("p", "Compare trials again to include your latest edits."));
});
document.querySelector("#load-example").addEventListener("click", loadExample);
document.querySelector("#blank-comparison").addEventListener("click", () => {
  form.reset();
  exampleMode = false;
  exportButton.disabled = true;
  output.replaceChildren();
  form.elements.systemA.focus();
});
exportButton.addEventListener("click", () => downloadCsv("picking-trial-comparison.csv", exportRows));

document.getElementById("fleet-feet-context").hidden = !fromCase;
if (!fromCase) loadExample();
