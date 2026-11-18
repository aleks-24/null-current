import { node, outcomesTable, downloadCsv } from "../ui.mjs";

const form = document.querySelector("#comparison");
const output = document.querySelector("#comparison-results");
const exportButton = document.querySelector("#export-comparison");
const columns = [
  ["System", "system"],
  ["Picks per hour", "throughput"],
  ["Interventions per shift", "interventions"],
  ["Evidence link", "source"]
];
const example = {
  systemA: "Example A", throughputA: "340", interventionsA: "12",
  systemB: "Example B", throughputB: "295", interventionsB: "4"
};
let exampleMode = false;
let exportRows = [];

function compare() {
  const values = new FormData(form);
  const rows = columns.map(([label, field]) => [label, values.get(field + "A"), values.get(field + "B")]);
  exportRows = [["Evidence", "Vendor A", "Vendor B"], ...rows];
  if (exampleMode) exportRows.push(["Data status", "Illustrative example", "Illustrative example"]);
  output.replaceChildren(node("h3", exampleMode ? "Example comparison" : "Your comparison"),
    outcomesTable(rows.map(([label, a, b]) => [label, a || "Unknown", b || "Unknown"]), exportRows[0]));
  if (exampleMode) output.append(node("p", "Illustrative numbers. Example A handles more picks per hour. Example B needs fewer interventions."));
  exportButton.disabled = false;
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  compare();
});
form.addEventListener("input", () => {
  exportButton.disabled = true;
  output.replaceChildren(node("p", "Compare again to include the latest edits."));
});
document.querySelector("#load-example").addEventListener("click", loadExample);
document.querySelector("#blank-comparison").addEventListener("click", () => {
  form.reset();
  exampleMode = false;
  exportButton.disabled = true;
  output.replaceChildren();
  form.elements.systemA.focus();
});
exportButton.addEventListener("click", () => downloadCsv("robotics-comparison.csv", exportRows));

function loadExample() {
  form.reset();
  exampleMode = true;
  for (const [field, value] of Object.entries(example)) form.elements[field].value = value;
  compare();
}
loadExample();
