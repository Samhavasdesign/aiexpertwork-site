#!/usr/bin/env python3
"""Build /pay/ (pay by field, platform and location) from the main jobs list.

build_field_pages.py runs this at the end, so the numbers follow the listings.
Every figure on the page is worked out here from jobs/index.html; none is typed in.
"""
import html
import json
import re
from statistics import median

SCALE_MAX = 350  # dollars at the right end of the bars, same as the jobs table


def money(n):
    return f"${int(n + 0.5)}"


def span(lo, hi):
    return money(hi) if lo == hi else f"{money(lo)}–{money(hi)}"


def stats(jobs):
    """Typical = middle low end to middle high end. "Up to" listings give no low end, so they only count in the high."""
    lows = [j["pay"]["min"] for j in jobs if j["pay"]["min"] is not None]
    highs = [j["pay"]["max"] for j in jobs]
    s = {"n": len(jobs), "min": min(lows) if lows else None, "max": max(highs), "hi": median(highs)}
    s["lo"] = min(median(lows), s["hi"]) if lows else None
    return s


def roles(n):
    return f"{n} role" + ("" if n == 1 else "s")


def stat_row(name, s, href=None):
    label = html.escape(name)
    if href:
        label = f'<a href="{href}">{label}</a>'
    full = span(s["min"], s["max"]) if s["min"] is not None else f'Up to {money(s["max"])}'
    if s["n"] < 3:
        typical = '<span class="few">Too few roles to say</span>'
    elif s["lo"] is None:
        typical = f'<div class="pay-num">Up to {money(s["hi"])}</div>'
    else:
        left, width = s["lo"] / SCALE_MAX * 100, max((s["hi"] - s["lo"]) / SCALE_MAX * 100, 1.5)
        typical = (f'<div class="pay-num">{span(s["lo"], s["hi"])}</div>'
                   f'<div class="range" aria-hidden="true"><i style="left:{left:.1f}%;width:{width:.1f}%"></i></div>')
    return (f'<tr><th scope="row">{label}<span class="count">{roles(s["n"])}</span></th>'
            f'<td>{typical}</td><td class="num">{full}</td></tr>')


def table(first, rows, caption):
    return (f'<div class="table-wrap"><table class="paytable"><caption class="sr-only">{caption}</caption>'
            f'<thead><tr><th scope="col">{first}</th><th scope="col">Typical pay per hour</th><th scope="col">Lowest to highest</th></tr></thead>'
            f'<tbody>\n' + "\n".join(rows) + '\n</tbody></table></div>')


CSS = """
.block { padding-block: 44px 0; scroll-margin-top: 48px; }
.block h2 { font-size: clamp(24px, 3.4vw, 32px); }
.block > p { max-width: 42em; margin-top: 12px; color: var(--muted); }
.block > p b { color: var(--ink); font-weight: 600; }
.block .table-wrap { margin-top: 22px; }
.answer { font-size: 20px; line-height: 1.5; color: var(--ink); max-width: 36em; margin-top: 18px; }
.paytable { border-collapse: collapse; width: 100%; font-size: 15px; }
.paytable th, .paytable td { text-align: left; padding: 14px 16px; border-bottom: 1px solid var(--rule); vertical-align: top; }
.paytable tbody tr:last-child > * { border-bottom: 0; }
.paytable thead th { font-family: var(--font-mono); font-size: 11.5px; letter-spacing: 0.07em; text-transform: uppercase; color: var(--muted); font-weight: 500; background: var(--paper); vertical-align: bottom; }
.paytable thead th:first-child { border-top-left-radius: 11px; }
.paytable thead th:last-child { border-top-right-radius: 11px; }
.paytable tbody th { font-weight: 600; font-size: 16px; width: 34%; }
.paytable .count { display: block; font-weight: 400; font-size: 13.5px; color: var(--muted); }
.paytable .few { color: var(--muted); font-size: 14px; }
.paytable td:last-child { width: 24%; }
.notes { max-width: 42em; margin: 16px 0 0; padding-left: 20px; color: var(--muted); }
.notes li + li { margin-top: 10px; }
.notes b { color: var(--ink); font-weight: 600; }
@media (max-width: 600px) {
  .paytable th, .paytable td { padding: 12px 10px; }
  .paytable tbody th { font-size: 15px; }
  .paytable .pay-num { font-size: 14px; }
}
"""


def shell(base, replace_once, site, title, desc, url, crumb, updated, css, main):
    """The jobs page's head, menu, footer and scripts around different content."""
    esc = html.escape
    page = replace_once(base, r"<title>.*?</title>", f"<title>{esc(title)}</title>")
    for attr, val in (('name="description"', desc), ('property="og:description"', desc), ('property="og:title"', title), ('property="og:url"', url)):
        page = replace_once(page, rf'<meta {attr} content="[^"]*">', f'<meta {attr} content="{esc(val)}">')
    page = replace_once(page, r'<meta property="og:type" content="[^"]*">', '<meta property="og:type" content="article">')
    page = replace_once(page, r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">')
    trail = [("Home", site + "/")] + ([("Jobs", site + "/jobs/")] if "/jobs/" in url else []) + [(crumb, url)]
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "@id": url + "#article", "url": url, "headline": title, "description": desc,
         "datePublished": "2026-12-26", "dateModified": updated, "inLanguage": "en", "image": f"{site}/og-image.png",
         "author": {"@type": "Person", "name": "Samantha Havas", "url": "https://samhavas.com/",
                    "sameAs": ["https://samhavas.com/", "https://www.linkedin.com/in/samanthahavas/"]}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": href} for i, (name, href) in enumerate(trail)]}]}
    page = replace_once(page, r'<script type="application/ld\+json">.*?</script>',
                        f'<script type="application/ld+json">{json.dumps(graph, ensure_ascii=False)}</script>', re.S)
    page = page.replace("</style>", css + "</style>", 1)
    page = replace_once(page, r"<main>.*?</main>", main, re.S)
    # The sort and filter script needs the jobs page's controls.
    return replace_once(page, r"<script>\n/\* Rows are already in the HTML.*?</script>\n", "", re.S)


def save(root, folder, page, url, updated):
    out = root / folder / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page)
    sm_path = root / "sitemap.xml"
    sm = re.sub(rf"\n  <url><loc>{re.escape(url)}</loc>.*?</url>", "", sm_path.read_text())
    sm_path.write_text(sm.replace("\n</urlset>", f"\n  <url><loc>{url}</loc><lastmod>{updated}</lastmod></url>\n</urlset>"))


def build(root, site, base, rows, feed, fields, replace_once):
    jobs = [j for j in feed["jobs"] if j["pay"]["unit"] == "hour" and j["pay"]["currency"] == "USD" and j["pay"]["max"]]
    updated = feed["updated"]
    time_tag = re.search(r"<time datetime=.*?</time>", base).group(0)
    every = stats(jobs)
    by_field = sorted(((f, stats([j for j in jobs if f["slug"] in j["fields"]])) for f in fields),
                      key=lambda x: (-x[1]["hi"], -(x[1]["lo"] or 0)))
    plats = sorted({j["platform"] for j in jobs})
    by_plat = sorted(((p, stats([j for j in jobs if j["platform"] == p])) for p in plats),
                     key=lambda x: (-x[1]["n"], x[0].lower()))
    elig = [("US only", "US only"), ("Most countries", "Open in most countries"),
            ("Regional", "Limited to certain countries"), ("Not listed", "Location not listed")]
    by_elig = [(label, stats(g)) for key, label in elig if (g := [j for j in jobs if j["who_can_apply"] == key])]

    title = "How Much Do AI Training Jobs Pay Designers?"
    desc = (f"AI training jobs for designers typically pay {span(every['lo'], every['hi'])} an hour, based on "
            f"{every['n']} open listings. Compare pay by creative field, platform and location.")
    url = f"{site}/pay/"
    top_f, low_f = by_field[0], by_field[-1]
    over100 = sum(j["pay"]["max"] >= 100 for j in jobs)
    n_upto = sum(j["pay"]["min"] is None for j in jobs)
    n_top = 5

    field_t = table("Field", [stat_row(f["crumb"], s, f"/jobs/{f['slug']}/") for f, s in by_field], "Pay per hour by creative field")
    plat_t = table("Platform", [stat_row(p, s) for p, s in by_plat], "Pay per hour by platform")
    elig_t = table("Who can apply", [stat_row(p, s) for p, s in by_elig], "Pay per hour by who can apply")
    num = lambda r, k: int(re.search(rf'data-{k}="(\d+)"', r).group(1))
    top = sorted(rows, key=lambda r: (-num(r, "hi"), -num(r, "lo")))[:n_top]
    head = re.search(r'<table class="jobs">\s*(<thead>.*?</thead>)', base, re.S).group(1)
    signup = re.search(r'<section class="cta".*?</section>', base, re.S).group(0)

    main = f"""<main>
<div class="page">
<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <span aria-current="page">Pay</span></nav>
<p class="label">Pay data</p>
<h1>How much do AI training jobs pay designers?</h1>
<p class="answer">AI training jobs for designers and creatives typically pay <b>{span(every['lo'], every['hi'])} an hour</b>. Listed rates run from {money(every['min'])} to {money(every['max'])}, and {over100} of the {every['n']} roles I'm tracking go to $100 or more.</p>
<p class="lede stats"><span>Based on <b>{every['n']}</b> open roles on {len(plats)} platforms</span><span>Updated {time_tag}</span></p>
</div>
<section class="block" id="by-field">
<h2>Pay by creative field</h2>
<p><b>{html.escape(top_f[0]['crumb'])}</b> has the highest typical top rate, at {money(top_f[1]['hi'])} an hour. <b>{html.escape(low_f[0]['crumb'])}</b> has the lowest, at {money(low_f[1]['hi'])}. Pick a field to see its open roles.</p>
{field_t}
<p class="checked">Some roles fit more than one field and are counted in each.</p>
</section>
<section class="block" id="by-platform">
<h2>Pay by platform</h2>
<p>These cover only the creative roles I list, not everything a platform offers. A wide range can mean a mix of senior work and simpler tasks, or different rates by country.</p>
{plat_t}
</section>
<section class="block" id="by-location">
<h2>Does pay depend on where you live?</h2>
<p>It can. Some platforms pay different rates in different countries, and the top of a wide range may be the US rate only. This compares roles by who the listing says can apply. <a href="/jobs/outside-us/">See the roles open outside the US</a>.</p>
{elig_t}
</section>
<section class="block" id="top-roles">
<h2>Highest-paying roles open now</h2>
<p>These have the highest listed rates today. Check each posting for the experience it asks for. <a href="/jobs/">See all {len(rows)} open roles</a>.</p>
<div class="table-wrap"><table class="jobs">
{head}
<tbody>
{chr(10).join(top)}
</tbody></table></div>
</section>
<section class="block" id="method">
<h2>How to read these numbers</h2>
<ul class="notes">
<li><b>These are advertised rates, not earnings.</b> They come from each platform's public listing. I can't see what people are actually paid, or how many hours they get.</li>
<li><b>Typical pay is the middle of the list.</b> It runs from the median low end to the median high end, so one very high listing doesn't skew it.</li>
<li><b>"Up to" listings count only toward the high end.</b> {n_upto} of the {every['n']} roles give a maximum but no minimum.</li>
<li><b>Small groups can shift quickly.</b> With only a few roles, one new listing can change the typical rate. I don't give one for fewer than three.</li>
<li><b>Work isn't guaranteed.</b> Getting placed can take months, and projects can pause or end with little notice. Read <a href="/#right-for-you">who this work suits</a> before you count on the income.</li>
</ul>
<p>The listings behind this page are available as <a href="/jobs.json">JSON</a>. If you use these figures, please link to this page.</p>
</section>
{signup}
</main>"""

    page = shell(base, replace_once, site, title, desc, url, "Pay", updated, CSS, main)
    page = page.replace('<a href="/jobs/" aria-current="page">Jobs</a>', '<a href="/jobs/">Jobs</a>', 1)
    page = page.replace('<a href="/pay/">Pay</a>', '<a href="/pay/" aria-current="page">Pay</a>', 1)
    save(root, "pay", page, url, updated)
    print(f"pay page: {every['n']} hourly roles, typical {span(every['lo'], every['hi'])}")
