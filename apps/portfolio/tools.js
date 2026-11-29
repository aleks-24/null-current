const euro = new Intl.NumberFormat('en-NL', { style: 'currency', currency: 'EUR' });
const money = cents => euro.format(cents / 100);
const cents = value => Math.round(Number(value) * 100);

function readLocal(key) {
  try {
    const values = JSON.parse(localStorage.getItem(key));
    return Array.isArray(values) ? values : [];
  } catch {
    return [];
  }
}

function writeLocal(key, values) {
  try {
    localStorage.setItem(key, JSON.stringify([...values]));
    return true;
  } catch {
    return false;
  }
}

function item(tag, content) {
  const element = document.createElement(tag);
  element.textContent = content;
  return element;
}

function chairFilter(form) {
  const rows = Array.from(document.querySelectorAll('[data-cents]'));
  const result = document.querySelector('#chair-result');
  form.addEventListener('submit', event => {
    event.preventDefault();
    const data = new FormData(form);
    const limit = cents(data.get('budget'));
    const use = data.get('use');
    const condition = data.get('condition');
    let count = 0;
    for (const row of rows) {
      const matches = Number(row.dataset.cents) <= limit &&
        (use === 'all' || row.dataset.use.split(' ').includes(use)) &&
        (condition === 'all' || row.dataset.condition === condition);
      row.hidden = !matches;
      count += Number(matches);
    }
    result.textContent = count === 0 ?
      'No match in the observed catalog for this budget and fit. Current retailer stock is unknown. Keep your budget and fit requirements when checking local used listings, and confirm the exact model and adjustments with the seller.' :
      `${count} ${count === 1 ? 'chair matches' : 'chairs match'} your shortlist criteria.`;
    result.toggleAttribute('data-empty', count === 0);
    const budgetInput = Number(data.get('budget'));
    const carried = Number.isFinite(budgetInput) && budgetInput > 0 ? String(budgetInput) : null;
    for (const row of rows) {
      const link = row.querySelector('[data-compare-link]');
      if (!link) continue;
      const query = new URLSearchParams({ chair: link.dataset.chair });
      if (carried) query.set('budget', carried);
      if (use === 'seat-depth') query.set('fit', '1');
      link.href = `/worth-it/?${query}`;
    }
  });
}

function skillTree(section) {
  const key = 'nullcurrent.espresso.v1';
  const nodes = Array.from(section.querySelectorAll('[data-skill]'), node => ({
    id: node.dataset.skill,
    parents: node.dataset.parents.split(' ').filter(Boolean),
    input: node.querySelector('input'),
  }));
  const shareBox = section.querySelector('#skill-share');
  const progress = section.querySelector('#skill-status');
  const encoded = new URLSearchParams(location.hash.slice(1)).get('skills');
  const complete = new Set(encoded === null ? readLocal(key) : encoded.split(','));
  const available = id => complete.has(id);

  function render() {
    let count = 0;
    for (const { id, parents, input } of nodes) {
      const ready = parents.every(available);
      if (!ready) complete.delete(id);
      input.disabled = !ready;
      input.checked = complete.has(id);
      count += Number(input.checked);
    }
    progress.textContent = `${count} of ${nodes.length} skills complete`;
  }

  for (const { id, input } of nodes) {
    input.addEventListener('change', () => {
      if (input.checked) complete.add(id);
      else complete.delete(id);
      render();
      if (!writeLocal(key, nodes.filter(node => available(node.id)).map(node => node.id))) {
        progress.textContent += '. This browser could not save progress.';
      }
      if (new URLSearchParams(location.hash.slice(1)).has('skills')) history.replaceState(null, '', location.pathname + location.search);
      shareBox.hidden = true;
    });
  }
  section.querySelector('#share-skills').addEventListener('click', () => {
    const url = new URL(location.href);
    url.hash = new URLSearchParams({ skills: nodes.filter(node => available(node.id)).map(node => node.id).join(',') });
    const field = shareBox.querySelector('input');
    shareBox.hidden = false;
    field.value = url.href;
    field.focus();
    field.select();
  });
  render();
}

function deskPlanner(form) {
  const result = document.querySelector('#desk-result');
  form.addEventListener('submit', event => {
    event.preventDefault();
    const data = new FormData(form);
    const depth = Number(data.get('depth'));
    const current = Number(data.get('distance'));
    const space = Number(data.get('clearance'));
    const compatible = data.get('mount');
    const price = cents(data.get('quote'));
    const budget = cents(data.get('budget'));
    const target = 50;
    if (space > depth) {
      result.replaceChildren(item('h3', 'Check the measurements'), item('p', 'Space behind the screen should fit within the usable desk depth.'));
      return;
    }
    const rearranged = current + space;
    const paths = document.createElement('ul');
    let verdict = 'Try a free adjustment first';
    if (current >= target) {
      verdict = 'Keep your current setup';
      paths.append(item('li', `Your current ${current} cm reaches the 50 cm reference. Check whether text is readable in your usual posture.`));
    } else if (rearranged >= target) {
      paths.append(item('li', `Move the screen back ${target - current} cm on its existing stand to reach 50 cm. Cost €0.`));
    } else {
      paths.append(item('li', `Moving the current stand back gets you from ${current} to ${rearranged} cm. Try moving the desk or changing the layout for the remaining ${target - rearranged} cm.`));
      if (compatible === 'yes' && price <= budget) {
        paths.append(item('li', `The ${money(price)} arm is within budget. Verify it can place the screen ${target - current} cm farther away before buying.`));
      } else if (compatible === 'yes') {
        paths.append(item('li', `The arm is ${money(price - budget)} over budget.`));
      } else {
        paths.append(item('li', compatible === 'no' ? 'The arm was ruled out by your compatibility check.' : 'Check the mount pattern, weight and desk before considering an arm.'));
      }
    }
    result.replaceChildren(item('h3', verdict), paths);
  });
}

function discovery(section) {
  const key = 'nullcurrent.discoveries.v1';
  const rows = Array.from(section.querySelectorAll('[data-discovery]'));
  const saved = new Set(readLocal(key));
  const savedOnly = section.querySelector('#saved-only');
  const problem = section.querySelector('#problem');
  const status = section.querySelector('#discovery-status');
  const random = section.querySelector('#random-discovery');

  function render() {
    for (const row of rows) {
      const id = row.dataset.discovery;
      const isSaved = saved.has(id);
      const button = row.querySelector('button');
      button.textContent = isSaved ? 'Saved' : 'Save';
      button.setAttribute('aria-pressed', String(isSaved));
      row.hidden = (savedOnly.checked && !isSaved) || (problem.value !== 'all' && problem.value !== id);
    }
    const visible = rows.filter(row => !row.hidden).length;
    random.disabled = visible === 0;
    status.textContent = visible ? `${visible} ${visible === 1 ? 'discovery' : 'discoveries'}` : 'Nothing saved for this filter.';
  }

  for (const row of rows) {
    const button = row.querySelector('button');
    button.addEventListener('click', () => {
      const id = row.dataset.discovery;
      if (saved.has(id)) saved.delete(id);
      else saved.add(id);
      render();
      if (row.hidden) savedOnly.focus();
      if (!writeLocal(key, saved)) status.textContent += '. This browser could not save changes.';
    });
  }
  problem.addEventListener('change', render);
  savedOnly.addEventListener('change', render);
  random.addEventListener('click', () => {
    const choices = rows.filter(row => !row.hidden);
    if (choices.length) location.assign(choices[Math.floor(Math.random() * choices.length)].querySelector('a').href);
  });
  section.querySelector('#submission').addEventListener('submit', event => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    const file = new Blob([JSON.stringify(data, null, 2) + '\n'], { type: 'application/json' });
    const url = URL.createObjectURL(file);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'oddly-useful-submission.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  render();
}

async function ownership(form) {
  const result = document.querySelector('#cost-result');
  let chairs;
  form.addEventListener('submit', event => {
    event.preventDefault();
    if (chairs) compare();
  });
  try {
    const response = await fetch('/catalog.json');
    if (!response.ok) throw new Error('Catalog unavailable');
    const catalog = await response.json();
    chairs = new Map(catalog.products.filter(product => product.category === 'office-chair').map(product => [product.id, product]));
  } catch {
    result.replaceChildren(item('h3', 'Could not load the chair catalog'), item('p', 'Reload the page to try again. The individual chair pages are still available in AFTERMARKET.'));
    return;
  }
  const sides = ['A', 'B'];
  const params = new URLSearchParams(location.search);
  const carried = chairs.get(params.get('chair'));
  const defaultReference = form.elements.a.value;
  const reference = carried && chairs.get(carried.id === defaultReference ? form.elements.b.value : defaultReference);
  const carryNote = document.querySelector('#carry-note');
  function selectChair(side, product) {
    form.elements[side.toLowerCase()].value = product.id;
    const latest = product.offers.at(-1);
    form.elements[`price${side}`].value = (latest.cents / 100).toFixed(2);
  }
  if (carried) {
    selectChair('A', carried);
    selectChair('B', reference);
    form.elements.slide.checked = params.get('fit') === '1';
    const latest = carried.offers.at(-1);
    const [budget, duplicate] = params.getAll('budget');
    const parts = [`From your shortlist: ${carried.brand} ${carried.name}. Asking price ${money(latest.cents)}, observed ${latest.date} at ${latest.retailer} (incl. VAT).`];
    if (duplicate === undefined && /^\d+(?:\.\d{1,2})?$/.test(budget ?? '') && Number(budget) <= 10000) {
      parts.push(`Budget from your search: ${money(cents(budget))}. Annual costs use the prices and assumptions in the comparison.`);
    }
    carryNote.textContent = parts.join(' ');
    carryNote.hidden = false;
  } else if (params.has('chair')) {
    carryNote.textContent = 'The chair in this link is missing from the observed catalog. Choose a chair in the default comparison.';
    carryNote.hidden = false;
  }
  for (const side of sides) {
    const select = form.elements[side.toLowerCase()];
    select.addEventListener('change', () => selectChair(side, chairs.get(select.value)));
  }

  function compare() {
    const data = new FormData(form);
    const years = Number(data.get('years'));
    const options = sides.map(side => {
      const product = chairs.get(data.get(side.toLowerCase()));
      const total = cents(data.get(`price${side}`)) + cents(data.get(`maintenance${side}`)) - cents(data.get(`resale${side}`));
      return { product, annual: total / years, fits: !data.has('slide') || product.use.includes('seat-depth') };
    });
    const chart = document.createElement('div');
    chart.className = 'cost-chart';
    const min = Math.min(0, ...options.map(option => option.annual));
    const max = Math.max(1, ...options.map(option => option.annual));
    for (const { product, annual, fits } of options) {
      const name = `${product.brand} ${product.name}`;
      const row = document.createElement('div');
      const bar = document.createElement('meter');
      bar.min = min;
      bar.max = max;
      bar.value = annual;
      bar.setAttribute('aria-label', `${name} relative annual cost`);
      row.append(item('strong', `${name} · ${money(annual)}/year`), bar,
        item('span', `${product.specs.seatDepth} seat depth${fits ? '' : ' · does not meet your sliding seat requirement'}`));
      chart.append(row);
    }
    const byCost = options.filter(option => option.fits).sort((a, b) => a.annual - b.annual);
    let verdict = 'Neither chair meets your seat-depth requirement.';
    if (byCost.length === 1) verdict = `Only ${byCost[0].product.name} meets your seat-depth requirement.`;
    if (byCost.length === 2) {
      const gap = Math.round(byCost[1].annual - byCost[0].annual);
      verdict = gap ? `${byCost[0].product.name} costs ${money(gap)} less per year under these assumptions.` : 'Both options cost the same per year under these assumptions.';
    }
    result.replaceChildren(item('h3', `Cost per year over ${years} ${years === 1 ? 'year' : 'years'}`), chart, item('p', verdict));
    const [first, second] = options;
    if (first.product === carried && second.product === reference && byCost.length !== 2) {
      const gap = Math.round(first.annual - second.annual);
      const firstName = `${first.product.brand} ${first.product.name}`;
      const referenceName = `${second.product.brand} ${second.product.name}`;
      const difference = gap === 0 ? `${firstName} and the price reference cost the same per year.` :
        `${firstName} costs ${money(Math.abs(gap))} ${gap > 0 ? 'more' : 'less'} per year than ${referenceName}, the price reference.`;
      result.append(item('p', difference));
    }
  }

  compare();
}

for (const [selector, initialize] of [
  ['[data-chair-filter]', chairFilter], ['[data-skill-tree]', skillTree], ['#desk-form', deskPlanner],
  ['[data-discoveries]', discovery], ['#cost-form', ownership],
]) {
  const target = document.querySelector(selector);
  if (target) initialize(target);
}
