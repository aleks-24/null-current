import { budget, housingOutcomes, recommendHousing } from "../models.mjs";
import { outcomesTable, node } from "../ui.mjs";

const byId = (id) => document.getElementById(id);
const money = (millions) => "€" + millions + "m";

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
