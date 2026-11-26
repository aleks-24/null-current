"""Build the studio and five product sites from reviewed local sources."""

import argparse
from datetime import date
from html import escape
import json
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
RELEASES = {
    "aftermarket": ("001", "AFTERMARKET", "Good things don’t stop being good.", "Find a refurbished office chair that fits your needs and budget."),
    "skilltree": ("002", "SKILLTREE", "Discover what you could become good at.", "Work through a branching practice plan for home espresso."),
    "upgrade": ("003", "UPGRADE", "Make what you already have better.", "Find the cheapest change that fixes a cramped desk setup."),
    "oddly-useful": ("004", "ODDLY USEFUL", "Things you didn’t know you needed.", "Find unusually good solutions to small, persistent problems."),
    "worth-it": ("005", "WORTH IT?", "What are you actually paying for?", "Compare the cost and adjustments of new and refurbished office chairs."),
}
SPEC_LABELS = {"back": "Backrest", "seatDepth": "Seat depth", "arms": "Armrests", "warranty": "Guarantee"}


def load_catalog():
    catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    checked = date.fromisoformat(catalog["reviewed"])
    products = {}
    for product in catalog["products"]:
        key = product["id"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key) or key in products:
            raise ValueError(f"Invalid or duplicate product ID {key}")
        if not product["sources"]:
            raise ValueError(f"Missing provenance for {key}")
        for link in product["sources"] + product.get("offers", []):
            url = urlsplit(link["url"])
            if url.scheme != "https" or not url.hostname or url.username or url.password:
                raise ValueError(f"Invalid source for {key}")
        for offer in product.get("offers", []):
            if type(offer["cents"]) is not int or offer["cents"] <= 0 or date.fromisoformat(offer["date"]) > checked:
                raise ValueError(f"Invalid offer observation for {key}")
        products[key] = product
    for product in products.values():
        if product["category"] == "office-chair":
            alternative = products.get(product["alternative"])
            if not alternative or alternative["category"] != "office-chair" or alternative is product:
                raise ValueError(f"Invalid chair alternative for {product['id']}")
    return catalog, products


def money(cents):
    return f"€{cents / 100:,.2f}" if cents % 100 else f"€{cents // 100:,}"


def release_link(slug):
    return f"/{slug}/"


def product_link(slug, product):
    return f"/{slug}/{product['id']}/"


def name(product):
    return f"{product['brand']} {product['name']}"


def sources(product):
    items = ''.join(f'<li><a href="{escape(link["url"], quote=True)}">{escape(link["title"])}</a></li>' for link in product["sources"])
    return f'<ul class="source-list">{items}</ul>'


def page(title, description, body, *, route, origin, release="", script=False):
    canonical = f'<link rel="canonical" href="{escape(origin + route, quote=True)}">' if origin else '<meta name="robots" content="noindex, nofollow">'
    section = f'<a href="/{release}/">{escape(RELEASES[release][1])}</a>' if release else '<a href="#releases">Releases</a>'
    javascript = '<script src="/assets/tools.js" type="module"></script>' if script else ''
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{escape(description, quote=True)}">
<meta property="og:title" content="{escape(title, quote=True)}">
<meta property="og:description" content="{escape(description, quote=True)}">
<meta name="theme-color" content="#062e2d">
{canonical}
<title>{escape(title)}</title>
<link rel="stylesheet" href="/assets/portfolio.css">
{javascript}
</head>
<body class="{release or 'studio'}">
<a class="skip" href="#main">Skip to content</a>
<header class="masthead"><a class="brand" href="/"><img src="/assets/wordmark.svg" alt="Null Current" width="130" height="37"></a>{section}</header>
<main id="main" tabindex="-1">{'<noscript><p class="noscript">Enable JavaScript to use the interactive tools.</p></noscript>' if script else ''}{body}</main>
<footer class="footer"><a href="/">Null Current</a><a href="/editorial/">Editorial and privacy</a></footer>
</body>
</html>
'''


def hero(slug):
    number, title, tagline, description = RELEASES[slug]
    return f'''<header class="product-hero"><p class="label">Release {number} / {title}</p>
<h1>{escape(tagline)}</h1><p class="lede">{escape(description)}</p></header>'''


def studio():
    rows = ''.join(f'''<li><a href="/{slug}/"><span class="number">{number}</span>
<span class="release-name">{escape(title)}</span><span class="release-note">{escape(description)}</span>
<span class="arrow" aria-hidden="true">↗</span></a></li>''' for slug, (number, title, _, description) in RELEASES.items())
    return f'''<section class="studio-hero" aria-labelledby="studio-title">
<div class="studio-copy"><p class="label">Independent internet studio</p>
<h1 id="studio-title">A more useful<br>internet<span>.</span></h1>
<p class="lede">Five small sites for making better purchases, learning a skill and getting more from the things you own.</p>
<a class="button" href="#releases">Explore the releases <span aria-hidden="true">↓</span></a></div>
<div class="studio-art" aria-hidden="true"><div></div><span>NULL CURRENT</span></div></section>
<section class="section release-index" id="releases"><header><h2>Studio releases</h2><p>Five working previews</p></header><ol>{rows}</ol></section>'''


def chair_table(chairs):
    rows = []
    for product in chairs:
        offer = product["offers"][-1]
        uses = ' '.join(product['use'])
        rows.append(f'''<tr data-cents="{offer['cents']}" data-use="{uses}" data-condition="{product['condition']}">
<th scope="row"><a href="{product_link('aftermarket', product)}">{escape(name(product))}</a>
<small>{escape(product['summary'])}</small></th>
<td>{product['condition'].capitalize()}</td><td>{money(offer['cents'])}</td></tr>''')
    return f'''<div class="table-wrap"><table><thead><tr><th scope="col">Chair</th><th scope="col">Condition</th><th scope="col">Observed price</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>'''


def aftermarket(chairs, reviewed):
    return hero('aftermarket') + f'''<section class="section" aria-labelledby="shortlist"><div class="section-intro">
<p class="label">Office chairs / Netherlands</p><h2 id="shortlist">Build your shortlist.</h2></div>
<form class="controls" data-chair-filter><label>Maximum budget (€)<input name="budget" type="number" min="0" max="10000" step="0.01" value="700" required></label>
<label>What matters most?<select name="use"><option value="all">Any fit</option><option value="seat-depth">Sliding seat</option><option value="mesh">Mesh back</option><option value="upholstered">Upholstered back</option></select></label>
<label>Condition<select name="condition"><option value="all">Any condition</option><option value="refurbished">Refurbished</option><option value="new">New</option></select></label>
<button type="submit">Filter chairs</button></form>
<p class="result-note" id="chair-result" role="status">{len(chairs)} chairs in the catalog</p>
<p class="note">Dutch retailer asking prices incl. VAT, observed <time datetime="{reviewed}">{reviewed}</time>. Confirm the current price, exact version and delivery cost with the seller.</p>
{chair_table(chairs)}
<p class="crosslink"><a href="/worth-it/">Compare years of ownership in WORTH IT? ↗</a></p></section>
<section class="section inset" id="method"><h2>How we assess an older chair</h2>
<p>Filter by your budget and fit preferences, then sort by observed price. Check adjustments on the actual unit, confirm parts and seller support, and compare the total price and guarantee with a new baseline. If the fit or condition is uncertain, try the chair or choose a seller with suitable return terms.</p>
<p>We distinguish manufacturer specs from retailer descriptions and inspection advice. An asking price describes one listing. Original retail prices, failure rates and depreciation remain unknown for this shortlist. Office chairs have no software support or operating-energy requirement.</p>
<p><a href="/catalog.json">Download the catalog and source links (JSON)</a></p></section>'''


def chair_detail(product, alternative):
    specs = ''.join(f'<div><dt>{label}</dt><dd>{escape(product["specs"][key])}</dd></div>' for key, label in SPEC_LABELS.items())
    offers = ''.join(f'''<li><a href="{escape(offer['url'], quote=True)}">{escape(offer['retailer'])} ↗</a>
<p>{money(offer['cents'])} incl. VAT · {escape(offer['variant'])} · <time datetime="{offer['date']}">{offer['date']}</time></p></li>''' for offer in product['offers'])
    return f'''<article itemscope itemtype="https://schema.org/Product">
<header class="product-hero"><p class="label">Office chairs / {product['condition']}</p>
<h1 itemprop="name">{escape(name(product))}</h1><p class="lede" itemprop="description">{escape(product['summary'])}</p></header>
<section class="section detail"><div><h2>Fit and adjustment</h2><dl class="facts">{specs}</dl>
<h2>What to check before you buy</h2><p>{escape(product['inspection'])}</p><p>{escape(product['maintenance'])}</p>
<h2>Compare with</h2><p><a href="{product_link('aftermarket', alternative)}">{escape(name(alternative))} ↗</a> — {escape(alternative['summary'])}</p></div>
<aside class="inset"><h2>Observed offers</h2><ul class="source-list">{offers}</ul>
<p class="note">Check availability, delivery, returns and the exact warranty with the seller. These links earn no commission.</p>
<h2>Sources</h2>{sources(product)}<p><a href="/aftermarket/#method">How we assess older chairs</a></p></aside></section></article>'''


SKILLS = (
    ("measure", "Beginner", "Measure a shot", "10–15 min", "Machine, coffee and a scale or marked cup. Use a timer you already own.", "Record dose, yield and time for two shots with the same coffee.", ()),
    ("basket", "Beginner", "Repeat the same recipe", "20 min", "Same equipment. A pressurized basket can work with suitably ground coffee.", "Keep everything fixed for two shots. Write down what varied.", ("measure",)),
    ("grind", "Intermediate", "Change grind only", "20–30 min", "A grinder with fine adjustment and a compatible single-wall basket. Borrow one before buying if possible.", "Pull two shots at the same dose and yield. Change grind one step and compare time and taste.", ("basket",)),
    ("yield", "Intermediate", "Change yield only", "20 min", "Same setup. A scale makes the comparison easier.", "Hold dose and grind steady. Taste two shots with different yields and write down your preference.", ("basket",)),
    ("dial", "Advanced", "Dial in a new coffee", "30–45 min", "Use the same setup plus the adjustments you can repeat.", "Build a recipe for a new bag. Keep a short log that you can reproduce tomorrow.", ("grind", "yield")),
)


def skilltree():
    nodes = []
    for key, level, title, time, gear, project, parents in SKILLS:
        dependencies = ', '.join(next(node[2] for node in SKILLS if node[0] == parent) for parent in parents)
        prereq = f'<p class="note">Practice after {escape(dependencies)}.</p>' if parents else ''
        nodes.append(f'''<article class="skill-node" data-skill="{key}" data-parents="{' '.join(parents)}">
<p class="label">{level} / {time}</p><h3>{title}</h3><p>{gear}</p><p><strong>Try it.</strong> {project}</p>{prereq}
<label class="check"><input type="checkbox" value="{key}"> Mark {title.lower()} complete</label></article>''')
    return hero('skilltree') + f'''<section class="section" data-skill-tree><div class="section-intro"><p class="label">Espresso / Practice map</p>
<h2>Start with a repeatable shot.</h2><p>Use existing or borrowed gear for the €0 practice route. Explore either branch after you can repeat a recipe.</p></div>
<p id="skill-status" role="status">0 of {len(SKILLS)} skills complete</p>
<div class="skill-tree">{''.join(nodes)}</div>
<div class="share-row"><button type="button" id="share-skills">Create a share link</button>
<label id="skill-share" hidden>Share this progress<input readonly id="skill-link" type="url"></label></div>
<p class="note">Progress stays in this browser. The share link contains the completed skill IDs.</p>
<p><a href="https://www.baristahustle.com/wp-content/uploads/2018/09/BH-Barista-One-Syllabus.pdf">Reference material from Barista Hustle</a></p></section>'''


def upgrade():
    return hero('upgrade') + '''<section class="section" aria-labelledby="desk-tool"><div class="section-intro"><p class="label">Home office / Monitor placement</p>
<h2 id="desk-tool">Make room for your monitor.</h2><p>Measure your seated viewing distance. Check what rearranging the desk could save before pricing an arm.</p></div>
<div class="split"><form class="field-stack" id="desk-form">
<label>Usable desk depth (cm)<input name="depth" type="number" min="20" max="250" value="60" required></label>
<label>Current eye-to-screen distance (cm)<input name="distance" type="number" min="15" max="250" value="42" required></label>
<label>How far the current stand can move back (cm)<input name="clearance" type="number" min="0" max="150" value="12" required></label>
<label>Monitor arm fits the screen and desk?<select name="mount"><option value="unknown">I haven’t checked</option><option value="yes">Yes, mount, load, and desk checked</option><option value="no">No</option></select></label>
<label>Arm price (€, your quote)<input name="quote" type="number" min="0" max="1000" step="0.01" value="55" required></label>
<label>Upgrade budget (€)<input name="budget" type="number" min="0" max="1000" step="0.01" value="75" required></label>
<button type="submit">Compare paths</button></form><div class="inset" id="desk-result" aria-live="polite"><h3>Your options</h3><p>Enter your measurements and compare paths.</p></div></div>
<p class="note">The result estimates the effect of moving the display straight back. Check readable text, cable slack, the manufacturer’s mount pattern and load limits, and desk clamp clearance before mounting anything.</p>
<p><a href="https://www.osha.gov/etools/computer-workstations/components/monitors/">Monitor placement reference from OSHA</a> · <a href="/aftermarket/">Find a chair with the adjustments you need ↗</a></p></section>'''


def oddly_useful(discoveries):
    entries = ''.join(f'''<article class="discovery-row" data-discovery="{product['id']}">
<div><p class="label">{escape(product['problem'])}</p><h3><a href="{product_link('oddly-useful', product)}">{escape(name(product))}</a></h3>
<p>{escape(product['summary'])}</p></div><button type="button" data-save="{product['id']}" aria-label="Save {escape(name(product), quote=True)}" aria-pressed="false">Save</button></article>''' for product in discoveries)
    options = ''.join(f'<option value="{product["id"]}">{escape(product["problem"])}</option>' for product in discoveries)
    return hero('oddly-useful') + f'''<section class="section" data-discoveries><div class="section-intro"><p class="label">The cure for small annoyances</p><h2>Start with the problem.</h2></div>
<div class="controls"><label>Browse by problem<select id="problem"><option value="all">All problems</option>{options}</select></label>
<label class="check"><input id="saved-only" type="checkbox"> Show saved items</label>
<button type="button" id="random-discovery">Surprise me</button></div><p id="discovery-status" role="status"></p>{entries}
<p class="note">Your saved items stay in this browser.</p><p><a href="/oddly-useful/weekly/">This week’s discovery ↗</a></p>
<details><summary>Prepare a product submission</summary><form id="submission" class="field-stack">
<label>Problem it solves<input name="problem" maxlength="120" required></label><label>Product or idea<input name="product" maxlength="120" required></label>
<label>Source URL<input name="source" type="url" maxlength="500" required></label><label>What makes it useful?<textarea name="reason" maxlength="800" required></textarea></label>
<button type="submit">Download submission draft</button></form><p class="note">The draft stays on your device. Public submissions are closed during preview.</p></details></section>'''


def discovery_detail(product):
    return f'''<article itemscope itemtype="https://schema.org/Product"><header class="product-hero"><p class="label">{escape(product['problem'])}</p>
<h1 itemprop="name">{escape(name(product))}</h1><p class="lede" itemprop="description">{escape(product['summary'])}</p></header>
<section class="section detail"><div><h2>When it helps</h2><p>{escape(product['benefit'])}</p>
<h2>Try this first</h2><p>{escape(product['alternativeText'])}</p></div><aside class="inset"><h2>Sources</h2>{sources(product)}</aside></section></article>'''


def worth_it(chairs):
    snapshots = {product['id']: product['offers'][-1]['cents'] / 100 for product in chairs}
    options = ''.join(f'<option value="{product["id"]}">{escape(name(product))}</option>' for product in chairs)
    return hero('worth-it') + f'''<section class="section" aria-labelledby="cost-tool"><div class="section-intro"><p class="label">Office chairs / Ownership costs</p>
<h2 id="cost-tool">What will the extra adjustability cost?</h2><p>Compare two chairs over the same period. Use retailer observations or replace them with your own quotes.</p></div>
<form id="cost-form"><div class="comparison-inputs">
<fieldset><legend>Option A</legend><label>Chair<select name="a">{options.replace('value="ikea-markus"', 'value="ikea-markus" selected')}</select></label>
<label>Purchase price (€)<input name="priceA" type="number" min="0" max="100000" step="0.01" value="{snapshots['ikea-markus']:.2f}" required></label>
<label>Total maintenance (€)<input name="maintenanceA" type="number" min="0" max="100000" step="0.01" value="0" required></label>
<label>Expected resale (€)<input name="resaleA" type="number" min="0" max="100000" step="0.01" value="0" required></label></fieldset>
<fieldset><legend>Option B</legend><label>Chair<select name="b">{options.replace('value="steelcase-leap-v2"', 'value="steelcase-leap-v2" selected')}</select></label>
<label>Purchase price (€)<input name="priceB" type="number" min="0" max="100000" step="0.01" value="{snapshots['steelcase-leap-v2']:.2f}" required></label>
<label>Total maintenance (€)<input name="maintenanceB" type="number" min="0" max="100000" step="0.01" value="0" required></label>
<label>Expected resale (€)<input name="resaleB" type="number" min="0" max="100000" step="0.01" value="0" required></label></fieldset></div>
<div class="controls cost-controls"><label>Years of ownership<input name="years" type="number" min="1" max="40" value="5" required></label>
<label class="check"><input name="slide" type="checkbox"> I need adjustable seat depth</label><button type="submit">Compare costs</button></div></form>
<div class="inset" id="cost-result" aria-live="polite"><h3>Cost per year</h3><p>Enter your assumptions and compare costs.</p></div>
<p class="note">Annual cost = (purchase + maintenance − resale) ÷ years. Zero maintenance and resale are starting assumptions. The tool compares published adjustments and your costs. Comfort and remaining life depend on the chair and the person using it.</p>
<p><a href="/aftermarket/">Read the chair inspections and dated prices ↗</a></p></section>'''


def build(output, origin):
    catalog, products = load_catalog()
    chairs = sorted((p for p in products.values() if p['category'] == 'office-chair'), key=lambda p: p['offers'][-1]['cents'])
    discoveries = [p for p in products.values() if p['category'] == 'discovery']
    routes = []

    def write(route, title, description, body, release='', script=False):
        target = output / route.strip('/') / 'index.html'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page(title, description, body, route=route, origin=origin, release=release, script=script), encoding='utf-8')
        routes.append(route)

    write('/', 'Null Current — Independent Internet Studio', 'Five independent consumer tools from Null Current.', studio())
    bodies = (aftermarket(chairs, catalog['reviewed']), skilltree(), upgrade(), oddly_useful(discoveries), worth_it(chairs))
    for (slug, (_, title, _, description)), body in zip(RELEASES.items(), bodies):
        write(release_link(slug), f'{title} — Null Current', description, body, slug, True)
    for chair in chairs:
        write(product_link('aftermarket', chair), name(chair), chair['summary'], chair_detail(chair, products[chair['alternative']]), 'aftermarket')
    for product in discoveries:
        write(product_link('oddly-useful', product), name(product), product['summary'], discovery_detail(product), 'oddly-useful')
    featured = discoveries[0]
    stamp = catalog['reviewed']
    write('/oddly-useful/weekly/', 'This week’s discovery — Oddly Useful', featured['summary'], f'''<section class="section">
<p class="label">Weekly discovery / <time datetime="{stamp}">{stamp}</time></p><h1>{escape(name(featured))}</h1>
<p class="lede">{escape(featured['summary'])}</p><a class="button" href="{product_link('oddly-useful', featured)}">See how it works ↗</a></section>''', 'oddly-useful')
    write('/editorial/', 'Editorial and privacy — Null Current', 'How Null Current checks its data and handles browser information.', '''<section class="section inset"><h1>Editorial and privacy</h1>
<p>Null Current publishes retailer asking prices and manufacturer specifications with their sources. Shopping links currently earn no commission. We will label links that can earn commission alongside the recommendation. Compensation will have no role in product ordering.</p>
<p>These previews use no account, analytics scripts or advertising cookies. Skilltree progress and saved discoveries stay in your browser. Sharing progress adds the completed skills to the link. Retailer sites handle visits according to their own privacy terms.</p></section>''')
    assets = output / 'assets'
    assets.mkdir(exist_ok=True)
    for filename in ('portfolio.css', 'tools.js'):
        shutil.copyfile(ROOT / filename, assets / filename)
    for filename in ('wordmark.svg', 'marble.jpg', 'instrument-sans.woff2', 'InstrumentSans-OFL.txt'):
        shutil.copyfile(ROOT / 'brand' / filename, assets / filename)
    shutil.copyfile(ROOT / 'catalog.json', output / 'catalog.json')
    shutil.copyfile(ROOT / '_headers', output / '_headers')
    robots = 'User-agent: *\nAllow: /\n' if origin else 'User-agent: *\nDisallow: /\n'
    if origin:
        robots += f'Sitemap: {origin}/sitemap.xml\n'
        urls = ''.join(f'<url><loc>{escape(origin + route)}</loc></url>' for route in routes)
        (output / 'sitemap.xml').write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n', encoding='utf-8')
    (output / 'robots.txt').write_text(robots, encoding='utf-8')
    print(f'Built {len(routes)} pages in {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'dist', help='Empty generated output directory')
    parser.add_argument('--origin', default='', help='Approved https origin, enables indexing')
    args = parser.parse_args()
    if args.origin and not re.fullmatch(r'https://[a-z0-9.-]+(?::[0-9]+)?/?', args.origin):
        parser.error('--origin must be an https origin with no path')
    if args.out.exists() and (not args.out.is_dir() or any(args.out.iterdir())):
        parser.error('--out must be an empty directory; build to a new directory')
    build(args.out, args.origin.rstrip('/'))
