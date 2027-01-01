#!/usr/bin/env python3
"""Build the per-field job pages (/jobs/<field>/) from the main jobs list.

The single source of truth is jobs/index.html. Each role row there carries a
data-fields attribute listing the field slugs it belongs to, for example:

    <tr data-hi="120" data-lo="70" ... data-fields="video-editing motion-design">

Run this after adding, removing or editing roles:

    python3 scripts/build_field_pages.py

It rewrites jobs/<field>/index.html for every field below, refreshes the
"Browse by field" counts on the jobs page and homepage, updates sitemap.xml, and
rebuilds the pay page and the outside-the-US page (scripts/build_pay_page.py and
scripts/build_outside_us_page.py). Page titles carry each field's typical pay.
"""
import html
import json
import re
from pathlib import Path

import build_faq_pages
import build_outside_us_page
import build_pay_page

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://aiexpertwork.com"

FIELDS = [
    {
        "slug": "ux-design",
        "chip": "UX & product",
        "crumb": "UX & product design",
        "title": "AI Training Jobs for UX & Product Designers",
        # Four near-identical Begun listings push the typical rate up, so the title gives the role count instead.
        "title_pay": False,
        "h1": "Remote AI training jobs for UX and product designers",
        "desc": "{n} open remote AI training jobs for UX, UI and product designers, from grading AI-made interfaces to building realistic Figma and Adobe XD tasks. Pay and who can apply for each.",
        "intro": "AI labs pay UX, UI and product designers to judge AI-generated interfaces, build realistic design tasks in tools like Figma and Adobe XD, and explain what makes an experience work or fail. These are the open remote roles I'm tracking for UX and product designers, with pay and who can apply for each.",
    },
    {
        "slug": "graphic-design",
        "chip": "Graphic & brand",
        "crumb": "Graphic & brand design",
        "title": "AI Training Jobs for Graphic Designers",
        "h1": "Remote AI training jobs for graphic and brand designers",
        "desc": "{n} open remote AI training jobs for graphic, brand, editorial and presentation designers, critiquing AI-made layouts, typography and campaigns. Pay and who can apply for each.",
        "intro": "AI labs pay graphic, brand, editorial and presentation designers to critique AI-made layouts, typography, decks and campaigns, and to create the reference work models learn from. These are the open remote roles I'm tracking for graphic and brand designers, with pay and who can apply for each.",
    },
    {
        "slug": "video-editing",
        "chip": "Video & film",
        "crumb": "Video & film",
        "title": "AI Video Editor Jobs (AI Training)",
        "h1": "AI video editor jobs: remote AI training work for editors and filmmakers",
        "desc": "{n} open remote AI video editor jobs: judge AI-generated footage and edits as an editor or post-production specialist. Pay and who can apply.",
        "intro": "Most of these AI video editor jobs are about training AI, not editing with AI tools. AI labs pay video editors, post-production and video production specialists to judge generated footage, explain what's wrong with an edit and produce reference work. These are the open remote roles I'm tracking for video and film professionals, with pay and who can apply for each.",
    },
    {
        "slug": "motion-design",
        "chip": "Motion & animation",
        "crumb": "Motion & animation",
        "title": "AI Training Jobs for Motion Designers",
        "h1": "Remote AI training jobs for motion designers and animators",
        "desc": "{n} open remote AI training jobs for motion designers and animators, grading AI motion graphics and building reference animations. Pay and who can apply for each.",
        "intro": "AI labs pay motion designers and animators to grade AI-generated motion graphics and animation, and to build the reference animations models are measured against. These are the open remote roles I'm tracking for motion and animation work, with pay and who can apply for each.",
    },
    {
        "slug": "3d",
        "chip": "3D",
        "crumb": "3D",
        "title": "AI Training Jobs for 3D Artists",
        "h1": "Remote AI training jobs for 3D artists",
        "desc": "{n} open remote AI training jobs for 3D artists working in Blender, Rhino, SketchUp and visualization, from modeling tasks to judging AI renders. Pay and who can apply for each.",
        "intro": "AI labs pay 3D artists to record real modeling, texturing and rendering work in tools like Blender, Rhino and SketchUp, and to judge AI-generated 3D and architectural visualization. These are the open remote roles I'm tracking for 3D artists, with pay and who can apply for each.",
    },
    {
        "slug": "photography",
        "chip": "Photography",
        "crumb": "Photography",
        "title": "AI Image Reviewer Jobs for Photographers",
        "h1": "AI image reviewer jobs for photographers and photo editors",
        "desc": "{n} open remote AI image reviewer jobs for photographers and photo editors: judge AI-generated images against real photos. Pay and who can apply.",
        "intro": "AI image reviewer jobs, also called AI image trainer jobs, pay photographers, photo editors and image specialists to compare AI-generated images with real photos, spot what's off, and choose and correct the strongest images. These are the open remote roles I'm tracking for photography work, with pay and who can apply for each.",
    },
]

ELIG = ["Most countries", "US only", "Regional", "Not listed"]
# The FAQ answers that still hold for a subset of roles (the others quote site-wide numbers).
KEEP_FAQ = ("How often is this list updated?", 'What do "Most countries"', "Do I need AI", "Is this work right for me?", "Is it free to apply?",
            "Which AI training platforms pay designers the most?", "Are AI training jobs for designers legit?",
            "Which AI training jobs are open outside the US?")


def rows_of(page):
    return re.findall(r"<tr data-hi.*?</tr>", page, re.S)


def fields_of(row):
    m = re.search(r'data-fields="([^"]*)"', row)
    return m.group(1).split() if m else []


def text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def role_name(row):
    title = text(re.search(r'class="role-link"[^>]*>(.*?)</a>', row).group(1))
    platform = text(re.search(r'<span class="meta"><b>(.*?)</b>', row).group(1))
    return f"{title} ({platform})"


def field_nav(counts, total, current=None):
    all_cur = ' aria-current="page"' if current is None else ""
    links = [f'<a class="chip" href="/jobs/"{all_cur}>All roles<span class="n">{total}</span></a>']
    for f in FIELDS:
        cur = ' aria-current="page"' if current == f["slug"] else ""
        links.append(f'<a class="chip" href="/jobs/{f["slug"]}/"{cur}>{html.escape(f["chip"])}<span class="n">{counts[f["slug"]]}</span></a>')
    return ('<nav class="fields" aria-label="Browse by field"><span class="lbl">Browse by field</span>'
            + "".join(links) + "</nav>")


def page_title(f, pay, n):
    """Search title: the field plus its typical pay, or the role count where that rate would mislead."""
    if f.get("title_pay", True) and pay["lo"] is not None:
        return f"{f['title']}: {build_pay_page.span(pay['lo'], pay['hi'])}/hr, Remote"
    return f"{f['title']}: {n} Remote Roles"


def set_counts(page, rows):
    n = len(rows)
    elig = {k: sum(f'data-elig="{k}"' in r for r in rows) for k in ELIG}
    page = re.sub(r'id="count">\d+<', f'id="count">{n}<', page)
    page = re.sub(r'(aria-pressed="true">All<span class="n">)\d+<', rf"\g<1>{n}<", page)
    for k, v in elig.items():
        page = re.sub(rf'(>{re.escape(k)}<span class="n">)\d+<', rf"\g<1>{v}<", page)
        # Hide a "Who can apply" option that would show no roles on this page.
        page = re.sub(rf'<button class="chip" type="button"( hidden)? data-elig="{re.escape(k)}"',
                      f'<button class="chip" type="button"{" hidden" if v == 0 else ""} data-elig="{k}"', page)
    outside = n - elig["US only"]
    page = re.sub(r'id="n-outside">\d+<', f'id="n-outside">{outside}<', page)
    page = re.sub(r'id="n-outside2">\d+<', f'id="n-outside2">{outside}<', page)
    page = re.sub(r'id="n-us">\d+<', f'id="n-us">{elig["US only"]}<', page)
    return page


def us_only_page(page, n, total_outside):
    """No role here is open outside the US: drop that filter and point to the full list instead."""
    page = replace_once(page, r'<button class="chip" type="button" data-elig="outside"',
                        '<button class="chip" type="button" hidden data-elig="outside"')
    roles = f"All {n} of these roles are" if n > 1 else "This role is"
    return replace_once(page, r'<p class="where-hint".*?</p>',
                        f'<p class="where-hint" id="where-hint" hidden>Based outside the US? {roles} US-only. '
                        f'<a class="link-btn" id="where-link" href="/jobs/?where=outside">See the {total_outside} roles open to you</a></p>', re.S)


def replace_once(page, pattern, repl, flags=0):
    new, count = re.subn(pattern, lambda m: repl, page, count=1, flags=flags)
    if count != 1:
        raise SystemExit(f"pattern not found: {pattern}")
    return new


CURRENCY = {"$": "USD", "€": "EUR", "£": "GBP"}
ELIG_MEANING = {
    "Most countries": "The posting is open to applicants in most countries.",
    "US only": "The posting is limited to applicants in the US.",
    "Regional": "The posting is limited to certain countries or regions.",
    "Not listed": "The posting doesn't say who can apply. Check the platform's page before applying.",
}


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def job_entry(row):
    attr = lambda k: re.search(rf'data-{k}="([^"]*)"', row).group(1)
    title = text(re.search(r'class="role-link"[^>]*>(.*?)</a>', row).group(1))
    meta = re.search(r'<span class="meta"><b>(.*?)</b>(.*?)</span>', row, re.S)
    platform, summary = text(meta.group(1)), text(meta.group(2)).lstrip("· ").strip()
    pay_html = re.search(r'<div class="pay-num">(.*?)</div>', row, re.S).group(1)
    pay_text = text(pay_html)
    unit_m = re.search(r"<span>/(.*?)</span>", pay_html)
    # "Per project" rows publish no amount, so min and max stay empty.
    unit = {"hr": "hour", "task": "task"}.get(text(unit_m.group(1))) if unit_m else "project"
    amounts = [int(n) for n in re.findall(r"\d+", pay_text.replace(",", ""))]
    up_to = pay_text.startswith("Up to")
    sym_m = re.search(r"[$€£]", pay_text)
    sym = sym_m.group(0) if sym_m else "$"
    pay = {
        "text": pay_text,
        "currency": CURRENCY[sym],
        "min": None if up_to or not amounts else amounts[0],
        "max": amounts[-1] if amounts else None,
        "unit": unit,
    }
    if sym != "$":
        pay["approx_usd_min"] = None if up_to else int(attr("lo"))
        pay["approx_usd_max"] = int(attr("hi"))
    elig = attr("elig")
    apply_url = html.unescape(re.search(r'<a class="apply" href="([^"]+)"', row).group(1))
    # Differs from apply_url where Apply opens a platform's referral sign-up page.
    posting_url = html.unescape(re.search(r'<a class="role-link" href="([^"]+)"', row).group(1))
    # Rows with a separate application page per region list them under the summary.
    reg_m = re.search(r'<span class="regions">(.*?)</span>', row, re.S)
    region_urls = {text(name): html.unescape(url) for url, name in
                   re.findall(r'<a href="([^"]+)"[^>]*>(.*?)</a>', reg_m.group(1))} if reg_m else {}
    entry = {
        "id": slugify(f"{platform} {title}"),
        "title": title,
        "platform": platform,
        "summary": summary,
        "pay": pay,
        "who_can_apply": elig,
        "open_outside_us": elig != "US only",
        "work_type": text(re.search(r'<td class="h meta">(.*?)</td>', row).group(1)),
        "posted": attr("posted"),
        "fields": fields_of(row),
        "remote": True,
        "posting_url": posting_url,
        "apply_url": apply_url,
    }
    if region_urls:
        # apply_url covers the US and Canada; these cover everywhere else.
        entry["region_apply_urls"] = region_urls
    return entry


def job_feed(page, rows, counts, updated):
    # Same order as the page's default "Highest pay" sort.
    num = lambda r, k: int(re.search(rf'data-{k}="(\d+)"', r).group(1))
    jobs = [job_entry(r) for r in sorted(rows, key=lambda r: (-num(r, "hi"), -num(r, "lo")))]
    disclose = text(re.search(r'<p class="disclose">(.*?)</p>', page, re.S).group(1))
    return {
        "name": "AI Expert Work: remote AI training jobs for designers and creatives",
        "description": "Open, fully remote AI training and AI evaluation roles for designers, video, motion, 3D and photography professionals, with pay and who can apply. Hand-checked, not scraped.",
        "url": f"{SITE}/jobs/",
        "feed_url": f"{SITE}/jobs.json",
        "updated": updated,
        "count": len(jobs),
        "curator": {"name": "Samantha Havas", "url": "https://samhavas.com/"},
        "disclosure": disclose,
        "who_can_apply_values": ELIG_MEANING,
        "fields": [{"slug": f["slug"], "name": f["crumb"], "url": f"{SITE}/jobs/{f['slug']}/", "count": counts[f["slug"]]} for f in FIELDS],
        "jobs": jobs,
    }


def build():
    jobs_path = ROOT / "jobs" / "index.html"
    base = jobs_path.read_text()
    rows = rows_of(base)
    total = len(rows)
    missing = [role_name(r) for r in rows if not fields_of(r)]
    unknown = {f for r in rows for f in fields_of(r)} - {f["slug"] for f in FIELDS}
    if unknown:
        raise SystemExit(f"unknown field slugs: {sorted(unknown)}")
    counts = {f["slug"]: sum(f["slug"] in fields_of(r) for r in rows) for f in FIELDS}
    updated = re.search(r'<time datetime="([\d-]+)">', base).group(1)

    # Main jobs page: refresh the field nav, role total and "Who can apply" counts.
    base = replace_once(base, r'<nav class="fields".*?</nav>', field_nav(counts, total), re.S)
    base = set_counts(base, rows)
    feed = job_feed(base, rows, counts, updated)
    pay_of = lambda test: build_pay_page.stats([j for j in feed["jobs"] if test(j) and j["pay"]["max"] and j["pay"]["unit"] == "hour" and j["pay"]["currency"] == "USD"])
    every = pay_of(lambda j: True)
    main_title = f"AI Training Jobs for Designers: {build_pay_page.span(every['lo'], every['hi'])}/hr, Remote"
    base = replace_once(base, r"<title>.*?</title>", f"<title>{html.escape(main_title)}</title>")
    base = replace_once(base, r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{html.escape(main_title)}">')
    base = replace_once(base, r'("@type": "CollectionPage".*?"name": )"[^"]*"', f'"@type": "CollectionPage", "@id": "{SITE}/jobs/#page", "url": "{SITE}/jobs/", "name": {json.dumps(main_title)}')
    jobs_path.write_text(base)

    for f in FIELDS:
        sub = [r for r in rows if f["slug"] in fields_of(r)]
        n = len(sub)
        url = f"{SITE}/jobs/{f['slug']}/"
        desc = f["desc"].format(n=n)
        title = page_title(f, pay_of(lambda j: f["slug"] in j["fields"]), n)
        page = base
        page = replace_once(page, r"<title>.*?</title>", f"<title>{html.escape(title)}</title>")
        page = replace_once(page, r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{html.escape(desc)}">')
        page = replace_once(page, r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{html.escape(desc)}">')
        page = replace_once(page, r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{html.escape(title)}">')
        page = replace_once(page, r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">')
        page = replace_once(page, r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">')
        graph = {"@context": "https://schema.org", "@graph": [
            {"@type": "CollectionPage", "@id": url + "#page", "url": url, "name": title, "dateModified": updated,
             "inLanguage": "en", "isPartOf": {"@type": "WebSite", "name": "AI Expert Work", "url": SITE + "/"},
             "author": {"@type": "Person", "name": "Samantha Havas", "url": "https://samhavas.com/",
                        "sameAs": ["https://samhavas.com/", "https://www.linkedin.com/in/samanthahavas/"]},
             "mainEntity": {"@id": url + "#roles"}},
            {"@type": "ItemList", "@id": url + "#roles", "name": f["h1"][0].upper() + f["h1"][1:], "numberOfItems": n,
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": role_name(r)} for i, r in enumerate(sub)]},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": "Jobs", "item": SITE + "/jobs/"},
                {"@type": "ListItem", "position": 3, "name": f["crumb"], "item": url}]},
        ]}
        page = replace_once(page, r'<script type="application/ld\+json">.*?</script>',
                            f'<script type="application/ld+json">{json.dumps(graph, ensure_ascii=False)}</script>', re.S)
        page = replace_once(page, r'<nav class="crumbs".*?</nav>',
                            f'<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/jobs/">Jobs</a> / <span aria-current="page">{html.escape(f["crumb"])}</span></nav>', re.S)
        page = replace_once(page, r"<h1>.*?</h1>", f"<h1>{html.escape(f['h1'])}</h1>", re.S)
        intro = (f'{html.escape(f["intro"])} See <a href="/jobs/">all {total} roles</a>, <a href="/jobs/outside-us/">roles open outside the US</a>, <a href="/pay/">compare pay by field</a>, or start with the '
                 f'<a href="/#hiring">guide to getting hired</a>.')
        page = replace_once(page, r'<p class="lede intro">.*?</p>', f'<p class="lede intro">{intro}</p>', re.S)
        page = replace_once(page, r'<nav class="fields".*?</nav>', field_nav(counts, total, f["slug"]), re.S)
        page = re.sub(r'(<tbody id="rows">\n).*?(</tbody>)', lambda m: m.group(1) + "\n".join(sub) + "\n" + m.group(2),
                      page, count=1, flags=re.S)
        page = set_counts(page, sub)
        if not any('data-elig="US only"' not in r for r in sub):
            page = us_only_page(page, n, sum('data-elig="US only"' not in r for r in rows))
        page = re.sub(r'content="\d+ open remote[^"]*"', f'content="{html.escape(desc)}"', page)
        # Keep only the FAQ answers that are still true for this subset.
        page = re.sub(r"<details>.*?</details>\n?", lambda m: m.group(0) if any(k in m.group(0) for k in KEEP_FAQ) else "", page, flags=re.S)
        out = ROOT / "jobs" / f["slug"] / "index.html"
        out.parent.mkdir(exist_ok=True)
        out.write_text(page)

    # Homepage: browse-by-field links under the roles table.
    home_path = ROOT / "index.html"
    home = home_path.read_text()
    links = " · ".join(f'<a href="/jobs/{f["slug"]}/">{html.escape(f["chip"])} ({counts[f["slug"]]})</a>' for f in FIELDS)
    home = replace_once(home, r'<p class="checked fields-links">.*?</p>', f'<p class="checked fields-links">Browse by field: {links}</p>', re.S)
    home = replace_once(home, r'<a href="/jobs/">See all \d+ roles', f'<a href="/jobs/">See all {total} roles')
    home_path.write_text(home)

    # Sitemap: one entry per field page, dated with the jobs page.
    sm_path = ROOT / "sitemap.xml"
    sm = sm_path.read_text()
    sm = re.sub(r"\n  <url><loc>https://aiexpertwork.com/jobs/[^<]+/</loc>.*?</url>", "", sm)
    sm = re.sub(r"(<url><loc>https://aiexpertwork.com/jobs/</loc><lastmod>)[\d-]+", rf"\g<1>{updated}", sm)
    entries = "".join(f"\n  <url><loc>{SITE}/jobs/{f['slug']}/</loc><lastmod>{updated}</lastmod></url>" for f in FIELDS)
    sm = sm.replace("\n</urlset>", entries + "\n</urlset>")
    sm_path.write_text(sm)

    # Machine-readable feed of every open role, for apps and AI tools.
    (ROOT / "jobs.json").write_text(json.dumps(feed, indent=2, ensure_ascii=False) + "\n")
    build_pay_page.build(ROOT, SITE, base, rows, feed, FIELDS, replace_once)
    build_outside_us_page.build(ROOT, SITE, base, rows, feed, replace_once)
    build_faq_pages.build(ROOT, SITE, base, rows, feed, FIELDS, replace_once)

    print(f"{total} roles; " + ", ".join(f"{f['slug']}: {counts[f['slug']]}" for f in FIELDS))
    if missing:
        print("Roles with no field (shown only on /jobs/):", "; ".join(missing))


if __name__ == "__main__":
    build()
