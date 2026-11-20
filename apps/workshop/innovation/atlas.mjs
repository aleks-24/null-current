const tabs = [...document.querySelectorAll(".atlas-tab")];
const panels = [...document.querySelectorAll(".atlas-panel")];
const copyButton = document.getElementById("atlas-copy-button");
const copyStatus = document.getElementById("atlas-copy-status");
const copyFallback = document.getElementById("atlas-copy-fallback");

const summaries = {
  meat: "Cultivated meat — small launches are real, everyday availability is not. The FDA has completed pre-market consultations for specific products (inventory retrieved 18 November 2026), and Vow's cultivated quail is served in restaurants in Australia and Singapore. The sources cited here do not provide a series linking production volume and price over time for one product. Sources: FDA inventory of completed pre-market consultations (https://www.fda.gov/food/human-food-made-cultured-animal-cells/inventory-completed-pre-market-consultations-human-food-made-cultured-animal-cells); Australian industry department (https://www.industry.gov.au/news/getting-lab-grown-meat-market); GFI state of the industry (https://gfi.org/resource/cultivated-meat-seafood-and-ingredients-state-of-the-industry/).",
  robotics: "Warehouse automation — reported results from a single Fleet Feet deployment. The IFR counted about five million industrial robots operating in factories in 2025 (retrieved 18 November 2026); that count does not measure warehouse picking. A first-party Fleet Feet / Locus / Korber case reported 180 units/hour with 22 AMRs and five pickers at a new distribution centre, against 85 units/hour with 20-25 pickers before. Those figures are vendor-reported observations, not an independent measurement or audit. The facility move, new ERP and new warehouse management software went live with the robots, so the change cannot be attributed to robots alone; no audited ROI, payback or measurement period is published. Sources: Fleet Feet / Locus / Korber case study (https://locusrobotics.com/wp-content/uploads/2024/08/Fleet-Feet-and-Korber-Case-Study.pdf); IFR World Robotics release (https://ifr.org/ifr-press-releases/news/five-million-robots-now-operate-in-factories-globally).",
};

let active = "meat";

function show(id, moveFocus = false) {
  active = id;
  for (const tab of tabs) {
    const selected = tab.dataset.tab === id;
    tab.classList.toggle("is-selected", selected);
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    if (selected && moveFocus) tab.focus();
  }
  for (const panel of panels) {
    const selected = panel.dataset.panel === id;
    panel.classList.toggle("is-active", selected);
    panel.classList.remove("is-entering");
    if (selected) {
      void panel.offsetWidth;
      panel.classList.add("is-entering");
    }
  }
  copyStatus.textContent = "";
  copyFallback.hidden = true;
}

for (const tab of tabs) {
  tab.addEventListener("click", () => show(tab.dataset.tab));
  tab.addEventListener("keydown", (event) => {
    const index = tabs.indexOf(tab);
    let next;
    if (event.key === "ArrowRight" || event.key === "ArrowDown") next = tabs[(index + 1) % tabs.length];
    else if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = tabs[(index - 1 + tabs.length) % tabs.length];
    else if (event.key === "Home") next = tabs[0];
    else if (event.key === "End") next = tabs[tabs.length - 1];
    if (next) {
      event.preventDefault();
      show(next.dataset.tab, true);
    }
  });
}

copyButton.addEventListener("click", async () => {
  const text = summaries[active];
  try {
    await navigator.clipboard.writeText(text);
    copyStatus.textContent = "Copied a short summary with citations.";
  } catch {
    copyFallback.hidden = false;
    copyFallback.value = text;
    copyFallback.focus();
    copyFallback.select();
    copyStatus.textContent = "Select the text below and press Ctrl+C (Cmd+C on Mac).";
  }
});

function showFromLink() {
  if (location.hash === "#panel-robotics") {
    show("robotics");
    document.getElementById("panel-robotics").scrollIntoView();
  } else {
    show(active);
  }
}

addEventListener("hashchange", showFromLink);
showFromLink();
