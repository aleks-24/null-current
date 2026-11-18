export const budget = 12;
const weights = { immediate: 0.8, balanced: 0.5, "long-term": 0.2 };

export function housingOutcomes(allocation, conditions) {
  const { relief, building, conversion } = allocation;
  const { pressure, cost } = conditions;
  const households = Math.min(pressure, 70 * relief + 12 * conversion);
  const conversionCost = 1 + (cost - 1) / 3;
  const homes = 36 * building / cost + 20 * conversion / conversionCost;
  return { households: Math.round(households), homes: Math.round(homes) };
}

export function recommendHousing(conditions, priority) {
  const weight = weights[priority];
  let best;
  for (let relief = 0; relief <= budget; relief += 1) {
    for (let building = 0; building <= budget - relief; building += 1) {
      const allocation = { relief, building, conversion: budget - relief - building };
      const outcomes = housingOutcomes(allocation, conditions);
      const score = weight * outcomes.households / conditions.pressure
        + (1 - weight) * outcomes.homes / (36 * budget);
      if (!best || score > best.score) best = { allocation, outcomes, score };
    }
  }
  return best;
}

export function brierScore(probability, outcome) {
  return (probability / 100 - Number(outcome)) ** 2;
}

export function canScore(entry, question) {
  const timestamp = Date.parse(entry.at);
  return typeof entry.p === "number" && entry.p >= 0 && entry.p <= 100
    && Number.isFinite(timestamp) && timestamp < Date.parse(question.closesAt)
    && typeof question.resolution?.occurred === "boolean"
    && timestamp < Date.parse(question.resolution.at);
}

export function csv(rows) {
  return rows.map((row) => row.map((value) => {
    const original = String(value ?? "");
    const safe = /^[\s\u0000-\u001f]*[=+@-]/u.test(original) ? "'" + original : original;
    return '"' + safe.replaceAll('"', '""') + '"';
  }).join(",")).join("\r\n") + "\r\n";
}
