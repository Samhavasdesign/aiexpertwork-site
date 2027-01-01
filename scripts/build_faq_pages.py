#!/usr/bin/env python3
"""Build question-style FAQ pages and /llms.txt from the main jobs list.

build_field_pages.py runs this at the end, so answers follow the listings.
Every pay figure and role count is worked out here from jobs/index.html.
"""
import html
import json
import re
from collections import Counter

from build_outside_us_page import NORTH_AMERICA
from build_pay_page import CSS, money, roles, save, shell, span, stats

PAGES = [
    {
        "slug": "which-ai-training-platforms-pay-designers-the-most",
        "title": "Which AI Training Platforms Pay Designers the Most?",
        "crumb": "Platforms that pay the most",
    },
    {
        "slug": "are-ai-training-jobs-for-designers-legit",
        "title": "Are AI Training Jobs for Designers Legit?",
        "crumb": "Are these jobs legit?",
    },
    {
        "slug": "which-ai-training-jobs-are-open-outside-the-us",
        "title": "Which AI Training Jobs Are Open Outside the US?",
        "crumb": "Jobs open outside the US",
    },
]

# Homepage referral links. Never add a plain platform URL for these.
REFERRAL = {
    "Mercor": "https://t.mercor.com/H1zFo",
    "micro1": "https://refer.micro1.ai/referral/jobs?referralCode=803d4c8c-bbab-4bff-a1a4-604319186666&utm_source=referral&utm_medium=share&utm_campaign=job_referral",
    "Begun": "https://app.begun.com/refer/kienzyh44eo2",
    "AfterQuery": "https://experts.afterquery.com/apply?ref=dtpQY7vB59fhCiUUP3ruFhwDLHI2",
    "Handshake": "https://joinhandshake.com/move-program/referral?referralCode=ABCCF6&utm_source=referral",
    "SME Careers": "https://sme.careers/apply?referral=ff26a7bc-ba83-4504-a20d-8a65589f22d3",
}

FAQ_CSS = CSS + """
.qa { max-width: 42em; }
.qa p + p, .qa ul { margin-top: 12px; }
.qa ul { padding-left: 20px; color: var(--muted); }
.qa li + li { margin-top: 8px; }
.qa b, .qa a { font-weight: 600; }
.role-list { max-width: 46em; margin: 16px 0 0; padding-left: 20px; color: var(--muted); }
.role-list li + li { margin-top: 10px; }
.role-list b { color: var(--ink); font-weight: 600; }
"""


def typical_label(s):
    if s["n"] < 3:
        return "Too few roles to say"
    if s["lo"] is None:
        return f"Up to {money(s['hi'])}"
    return span(s["lo"], s["hi"])


def range_label(s):
    if s["min"] is None:
        return f"Up to {money(s['max'])}"
    return span(s["min"], s["max"])


def plat_link(name):
    href = REFERRAL.get(name)
    label = html.escape(name)
    if not href:
        return label
    return f'<a href="{html.escape(href)}" rel="sponsored noopener" target="_blank">{label}</a>'


def hourly(feed):
    return [j for j in feed["jobs"] if j["pay"]["unit"] == "hour" and j["pay"]["currency"] == "USD" and j["pay"]["max"]]


def platform_stats(jobs):
    plats = sorted({j["platform"] for j in jobs})
    return sorted(((p, stats([j for j in jobs if j["platform"] == p])) for p in plats),
                  key=lambda x: (-(x[1]["hi"] or 0), -(x[1]["lo"] or 0), -x[1]["n"], x[0].lower()))


def faq_schema(questions):
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
        for q, a in questions]}


def finish(page, replace_once, site, url, title, desc, crumb, updated, questions):
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "@id": url + "#article", "url": url, "headline": title, "description": desc,
         "datePublished": "2027-01-01", "dateModified": updated, "inLanguage": "en", "image": f"{site}/og-image.png",
         "author": {"@type": "Person", "name": "Samantha Havas", "url": "https://samhavas.com/",
                    "sameAs": ["https://samhavas.com/", "https://www.linkedin.com/in/samanthahavas/"]}},
        faq_schema(questions),
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": site + "/"},
            {"@type": "ListItem", "position": 2, "name": crumb, "item": url}]},
    ]}
    page = replace_once(page, r'<script type="application/ld\+json">.*?</script>',
                        f'<script type="application/ld+json">{json.dumps(graph, ensure_ascii=False)}</script>', re.S)
    page = page.replace('<a href="/jobs/" aria-current="page">Jobs</a>', '<a href="/jobs/">Jobs</a>', 1)
    return page


def pay_page(root, site, base, rows, feed, replace_once):
    jobs = hourly(feed)
    every = stats(jobs)
    ranked = platform_stats(jobs)
    enough = [(p, s) for p, s in ranked if s["n"] >= 3]
    few = [(p, s) for p, s in ranked if s["n"] < 3]
    # A wide typical range, such as $20–$150, is not a high typical rate.
    tight = [(p, s) for p, s in enough if s["lo"] is None or s["lo"] >= s["hi"] * 0.6]
    top_name, top = (tight or enough)[0]
    highest = max(jobs, key=lambda j: (j["pay"]["max"], j["pay"]["min"] or 0))
    table_order = enough + few
    updated = feed["updated"]
    time_tag = re.search(r"<time datetime=.*?</time>", base).group(0)
    url = f"{site}/faq/{PAGES[0]['slug']}/"
    title = PAGES[0]["title"]
    typical = typical_label(top)
    answer = (f"Among platforms with at least three open creative listings, <b>{html.escape(top_name)}</b> currently "
              f"has the highest typical advertised rate, at <b>{typical} an hour</b>. "
              f"The single highest listing is {html.escape(highest['title'])} on {html.escape(highest['platform'])}, "
              f"at {html.escape(highest['pay']['text'])}. These are advertised rates from public listings, not earnings.")
    desc = (f"{top_name} currently lists the highest typical pay for designers among platforms with at least three open roles, "
            f"at {typical} an hour. Compare advertised rates from {every['n']} listings.")
    plat_rows = []
    for p, s in table_order:
        typical_cell = (f'<div class="pay-num">{typical_label(s)}</div>' if s["n"] >= 3
                        else '<span class="few">Too few roles to say</span>')
        plat_rows.append(
            f'<tr><th scope="row">{html.escape(p)}<span class="count">{roles(s["n"])}</span></th>'
            f'<td>{typical_cell}</td><td class="num">{range_label(s)}</td></tr>')
    table_html = ('<div class="table-wrap"><table class="paytable"><caption class="sr-only">Advertised pay per hour by platform</caption>'
                  '<thead><tr><th scope="col">Platform</th><th scope="col">Typical pay per hour</th>'
                  '<th scope="col">Lowest to highest</th></tr></thead><tbody>\n'
                  + "\n".join(plat_rows) + "\n</tbody></table></div>")
    few_note = ""
    wide = [(p, s) for p, s in enough if s["lo"] is not None and s["lo"] < s["hi"] * 0.6]
    wide_bit = ""
    if wide:
        wide_bit = (" A wide typical range, such as "
                    + ", ".join(f"{html.escape(p)} at {typical_label(s)}" for p, s in wide)
                    + ", can mean a mix of senior work and simpler tasks, or different rates by country.")
    if few:
        names = ", ".join(f"{html.escape(p)} ({range_label(s)})" for p, s in few)
        few_note = (f"<p>These platforms have fewer than three open creative roles, so I don't give a typical rate: {names}. "
                    f"A single high listing, such as {html.escape(highest['platform'])} at {html.escape(highest['pay']['text'])}, "
                    f"does not mean that platform usually pays the most.{wide_bit}</p>")
    elif wide_bit:
        few_note = f"<p>{wide_bit.strip()}</p>"
    q_typical = (f"Among platforms with at least three open creative listings on AI Expert Work, {top_name} currently has the "
                 f"highest typical advertised rate, at {typical} an hour. Typical pay is the middle of that platform's listed rates.")
    q_highest = (f"The highest advertised rate on the board right now is {highest['pay']['text']} for {highest['title']} "
                 f"on {highest['platform']}. That is one listing, not a typical platform rate.")
    q_meaning = ("These figures are advertised hourly rates from public listings, not what people actually earn. "
                 "Hours are not guaranteed, some platforms pay different rates by country, and a wide range can mix senior work with simpler tasks.")
    main = f"""<main>
<div class="page">
<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <span aria-current="page">{html.escape(PAGES[0]['crumb'])}</span></nav>
<p class="label">Pay question</p>
<h1>{html.escape(title)}</h1>
<p class="answer">{answer}</p>
<p class="lede stats"><span>Based on <b>{every['n']}</b> open roles on {len(ranked)} platforms</span><span>Updated {time_tag}</span></p>
</div>
<section class="block" id="by-platform">
<h2>Advertised pay by platform</h2>
<p>These figures cover only the creative roles listed on AI Expert Work, not everything a platform offers. Typical pay is the middle of the list: the median low end to the median high end. I don't give a typical rate for fewer than three roles.</p>
{table_html}
{few_note}
<p class="checked">See the full <a href="/pay/">pay breakdown by field, platform and location</a>, or <a href="/jobs/">all {len(rows)} open roles</a>.</p>
</section>
<section class="block qa" id="how-to-read">
<h2>How to read "pays the most"</h2>
<ul>
<li><b>Advertised rates, not earnings.</b> I can see the public listing, not what people are paid or how many hours they get.</li>
<li><b>Typical pay ignores one-off highs.</b> A platform with one $350 listing and several $40 listings is not a high-paying platform overall.</li>
<li><b>Location can change the rate.</b> Some platforms pay different amounts by country, and the top of a wide range may be the US rate only. See <a href="/pay/">pay by who can apply</a>.</li>
<li><b>Work isn't guaranteed.</b> Getting placed can take months, and projects can pause. Read <a href="/#right-for-you">who this work suits</a> before you count on the income.</li>
</ul>
<p>The listings behind this page are available as <a href="/jobs.json">JSON</a>.</p>
</section>
{re.search(r'<section class="cta".*?</section>', base, re.S).group(0)}
</main>"""
    page = finish(shell(base, replace_once, site, title, desc, url, PAGES[0]["crumb"], updated, FAQ_CSS, main),
                  replace_once, site, url, title, desc, PAGES[0]["crumb"], updated,
                  [(title, q_typical), ("What is the highest-paying AI training listing for designers right now?", q_highest),
                   ("Are these the amounts designers actually earn?", q_meaning)])
    save(root, f"faq/{PAGES[0]['slug']}", page, url, updated)
    print(f"faq pay: {top_name} typical {typical}")
    return {"url": url, "title": title, "answer": q_typical}


def legit_page(root, site, base, rows, feed, replace_once):
    jobs = feed["jobs"]
    counts = Counter(j["platform"] for j in jobs)
    updated = feed["updated"]
    time_tag = re.search(r"<time datetime=.*?</time>", base).group(0)
    url = f"{site}/faq/{PAGES[1]['slug']}/"
    title = PAGES[1]["title"]
    n = len(jobs)
    plats = ", ".join(f"{html.escape(p)} ({c})" for p, c in counts.most_common())
    mercor_n = counts.get("Mercor", 0)
    micro_n = counts.get("micro1", 0)
    answer = (f"<b>Yes.</b> AI training work for designers is legitimate contract work: platforms pay designers and creatives "
              f"to evaluate AI-generated interfaces, images, video and 3D. AI Expert Work currently lists <b>{n} open remote roles</b> "
              f"from {len(counts)} platforms, checked every day. The legitimate platforms never charge you to apply.")
    desc = (f"Yes. AI training jobs for designers are legitimate paid contract work. This board lists {n} open remote roles, "
            f"and legitimate platforms never charge you to apply.")
    listed = []
    for name in ("Mercor", "micro1", "Handshake", "AfterQuery", "Begun", "SME Careers"):
        if counts.get(name):
            listed.append(f"<li>{plat_link(name)}: {roles(counts[name])} on this board right now.</li>")
    others = [p for p in counts if p not in REFERRAL]
    other_bit = ""
    if others:
        other_bit = (" Other platforms with open creative roles here: "
                     + ", ".join(f"{html.escape(p)} ({counts[p]})" for p in sorted(others, key=lambda p: (-counts[p], p)))
                     + ".")
    q_yes = (f"Yes. Platforms pay contractors to evaluate model output for AI labs. AI Expert Work lists {n} open remote roles "
             f"for designers and creatives, checked every day. Legitimate platforms never charge you to apply.")
    q_mercor = (f"Mercor is one of the platforms this board tracks. It currently has {roles(mercor_n)} open for designers and creatives. "
                f"The curator, Samantha Havas, works at both Mercor and micro1. Mercor pays contractors, usually weekly, and does not charge applicants to apply. "
                f"Screening is careful, and some designers wait between projects.")
    q_scam = ("Treat a listing as suspect if it asks you to pay to apply, buy a course before you can start, or share bank details before any screening. "
              "The roles on this board apply on the platform's own site, and applying is free.")
    q_catch = ("The work is real, but it is not a steady salary. Most roles are part-time contracts, clients are often unnamed until you sign an NDA, "
               "and projects can pause. Some designers wait a while between projects.")
    main = f"""<main>
<div class="page">
<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <span aria-current="page">{html.escape(PAGES[1]['crumb'])}</span></nav>
<p class="label">Hiring question</p>
<h1>{html.escape(title)}</h1>
<p class="answer">{answer}</p>
<p class="lede stats"><span><b>{n}</b> open roles</span><span>Updated {time_tag}</span><span>All remote</span></p>
</div>
<section class="block qa" id="what-the-work-is">
<h2>What the work actually is</h2>
<p>AI labs pay experienced designers to judge model output: scoring interfaces, grading layouts and images, and explaining what makes a design work or fail. This is contract work, usually part-time, and most of it is remote. You are paid for design judgment. You do not need a machine-learning background.</p>
<p>Clients are often unnamed until you sign an NDA. Many are frontier AI labs. That can sound odd, but it is how this industry usually works. See <a href="/#the-work">what the work involves</a> and <a href="/#hiring">how hiring works</a>.</p>
</section>
<section class="block" id="platforms">
<h2>Platforms on this board</h2>
<p>Right now the open creative roles are on: {plats}. Each Apply button on the <a href="/jobs/">jobs list</a> goes to the platform's own site. AI Expert Work does not hire anyone itself.</p>
<ul class="notes">
{''.join(listed)}
</ul>
<p>{other_bit} Handshake Apply buttons open its sign-up page, so use the role title to read the posting itself.</p>
</section>
<section class="block qa" id="mercor">
<h2>Is Mercor legit for designers?</h2>
<p>Yes. Mercor is a contractor platform that places specialists, including designers, on AI training and evaluation projects. This board currently lists <b>{roles(mercor_n)}</b> from Mercor, with advertised rates taken from each public posting. {plat_link("Mercor")} does not charge you to apply. The curator of this site works at Mercor and micro1, which currently has {roles(micro_n)} on the board.</p>
<p>That does not mean every project is a fit. Screening is careful, hours are not guaranteed, and some designers wait between projects. Read the posting for who can apply and what the work involves. <a href="/jobs/">See the open Mercor and other roles</a>.</p>
</section>
<section class="block qa" id="red-flags">
<h2>How to spot a scam</h2>
<ul>
<li><b>You should never pay to apply.</b> If a listing asks for money, a paid course, or equipment fees before you can start, it is not one of the roles on this board.</li>
<li><b>Apply on the platform's own site.</b> The jobs list links to the posting or the platform sign-up page.</li>
<li><b>Check who can apply.</b> Some roles are US-only, some are regional, and some postings don't say. "Not listed" is not a promise that you can apply from anywhere.</li>
<li><b>Don't count on the income.</b> Pay figures are advertised rates. Projects can pause, and placement can take time. Read <a href="/#right-for-you">who this work suits</a>.</li>
</ul>
<p>More answers are on the <a href="/#faq">homepage FAQ</a>. Open roles: <a href="/jobs/">all {n} listings</a>, <a href="/pay/">pay by field and platform</a>, <a href="/jobs/outside-us/">roles open outside the US</a>.</p>
</section>
{re.search(r'<section class="cta".*?</section>', base, re.S).group(0)}
</main>"""
    page = finish(shell(base, replace_once, site, title, desc, url, PAGES[1]["crumb"], updated, FAQ_CSS, main),
                  replace_once, site, url, title, desc, PAGES[1]["crumb"], updated,
                  [(title, q_yes), ("Is Mercor legit for designers?", q_mercor),
                   ("How can I tell an AI training job scam from a real listing?", q_scam),
                   ("If the work is legit, what's the catch?", q_catch)])
    save(root, f"faq/{PAGES[1]['slug']}", page, url, updated)
    print(f"faq legit: {n} roles, Mercor {mercor_n}")
    return {"url": url, "title": title, "answer": q_yes}


def outside_page(root, site, base, rows, feed, replace_once):
    jobs = feed["jobs"]
    most = [j for j in jobs if j["who_can_apply"] == "Most countries"]
    canada = [j for j in jobs if j["who_can_apply"] == "Regional" and NORTH_AMERICA.search(j["summary"])]
    some = [j for j in jobs if j["who_can_apply"] == "Regional" and not NORTH_AMERICA.search(j["summary"])]
    unknown = [j for j in jobs if j["who_can_apply"] == "Not listed"]
    n_us = sum(j["who_can_apply"] == "US only" for j in jobs)
    confirmed = most + some + canada
    abroad = most + some
    updated = feed["updated"]
    time_tag = re.search(r"<time datetime=.*?</time>", base).group(0)
    url = f"{site}/faq/{PAGES[2]['slug']}/"
    title = PAGES[2]["title"]
    n = len(jobs)
    answer = (f"<b>Yes, some of them.</b> Of the {n} creative roles on this board, <b>{len(confirmed)} confirm they take people outside the US</b>, "
              f"and {len(abroad)} of those are open beyond the US and Canada. Another {n_us} are US-only. "
              f"{len(unknown)} postings don't say who can apply, so don't assume those are open abroad.")
    desc = (f"{len(confirmed)} of {n} remote AI training jobs for designers confirm they take people outside the US, "
            f"including {len(most)} open in most countries. See which roles those are.")

    def items(group):
        if not group:
            return "<p>None on the board right now.</p>"
        lines = []
        for j in group:
            lines.append(f'<li><b>{html.escape(j["title"])}</b> ({html.escape(j["platform"])}): '
                         f'{html.escape(j["pay"]["text"])}, {html.escape(j["who_can_apply"])}. {html.escape(j["summary"])}</li>')
        return '<ul class="role-list">\n' + "\n".join(lines) + "\n</ul>"

    q_yes = (f"Yes, some AI training jobs for designers are open outside the US. Of {n} creative roles on AI Expert Work, "
             f"{len(confirmed)} confirm they take people outside the US, including {len(most)} open in most countries. "
             f"{n_us} roles are US-only.")
    q_most = ("The roles open in most countries are: "
              + ("; ".join(f"{j['title']} ({j['platform']}, {j['pay']['text']})" for j in most) if most else "none on the board right now")
              + ". Always check the posting for your country.")
    q_unknown = (f"{len(unknown)} postings don't say who can apply. Some may be open to you, but don't assume it. "
                 f"Check the platform page before you spend time on an application.")
    q_where = ("See the full outside-the-US listings at https://aiexpertwork.com/jobs/outside-us/, "
               "or filter the jobs list with https://aiexpertwork.com/jobs/?where=outside. "
               "The jobs filter also shows roles whose location is not listed, which are not confirmed as open abroad.")
    canada_block = ""
    if canada:
        canada_block = f"""<section class="block" id="canada">
<h2>Open in the US and Canada only</h2>
<p>If you're in Canada, these are open to you as well. If you're anywhere else, skip them.</p>
{items(canada)}
</section>"""
    some_block = ""
    if some:
        some_block = f"""<section class="block" id="certain-countries">
<h2>Open in certain countries</h2>
<p>These take applicants from a set list of countries. The highest rate shown may be for the US only, so read the note under each title on the listings page.</p>
{items(some)}
</section>"""
    main = f"""<main>
<div class="page">
<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/jobs/">Jobs</a> / <span aria-current="page">{html.escape(PAGES[2]['crumb'])}</span></nav>
<p class="label">Location question</p>
<h1>{html.escape(title)}</h1>
<p class="answer">{answer}</p>
<p class="lede stats"><span>All remote</span><span>Updated {time_tag}</span></p>
</div>
<section class="block" id="most-countries">
<h2>Open in most countries</h2>
<p>These {roles(len(most))} say they accept people in most places. The rate can still depend on your country.</p>
{items(most)}
<p class="checked"><a href="/jobs/?where=outside">Filter the jobs list to roles that are not US-only</a> · <a href="/jobs/outside-us/">See pay and apply links for roles open outside the US</a></p>
</section>
{some_block}
{canada_block}
<section class="block qa" id="not-listed">
<h2>Roles that don't say</h2>
<p>Another <b>{roles(len(unknown))}</b> don't state who can apply. Some may be open to you, but don't assume it. Check the posting before you spend time on an application or interview. The <a href="/jobs/?where=outside">Outside the US filter</a> includes these roles because they are not marked US-only. The <a href="/jobs/outside-us/">outside-the-US page</a> lists only roles whose postings confirm they take people abroad.</p>
</section>
<section class="block qa" id="check-first">
<h2>What to check before you apply</h2>
<ul>
<li><b>Your country, not just "remote".</b> A remote role can still be limited to certain countries.</li>
<li><b>The rate for your country.</b> Some platforms pay less outside the US. If the posting shows one wide range, ask which part applies to you.</li>
<li><b>How you'd be paid.</b> Make sure the platform can pay out where you live.</li>
</ul>
<p>US-only roles: <a href="/jobs/">see the full list</a> and use the US only filter. Pay comparison: <a href="/pay/">pay by field, platform and location</a>.</p>
</section>
{re.search(r'<section class="cta".*?</section>', base, re.S).group(0)}
</main>"""
    page = finish(shell(base, replace_once, site, title, desc, url, PAGES[2]["crumb"], updated, FAQ_CSS, main),
                  replace_once, site, url, title, desc, PAGES[2]["crumb"], updated,
                  [(title, q_yes), ("Which AI training jobs for designers are open in most countries?", q_most),
                   ("What if a listing doesn't say who can apply?", q_unknown),
                   ("Where can I see the current outside-the-US listings?", q_where)])
    save(root, f"faq/{PAGES[2]['slug']}", page, url, updated)
    print(f"faq outside-US: {len(confirmed)} confirmed, {len(most)} most countries, {n_us} US-only")
    return {"url": url, "title": title, "answer": q_yes}


def write_llms(root, site, feed, fields, faq_meta):
    n = feed["count"]
    updated = feed["updated"]
    field_lines = "\n".join(
        f"- [{f['name']}]({site}/jobs/{f['slug']}/): {f['count']} open roles in this field."
        for f in feed["fields"])
    faq_lines = "\n".join(f"- [{m['title']}]({m['url']}): {m['answer']}" for m in faq_meta)
    text = f"""# AI Expert Work

> AI Expert Work is a hand-checked board of remote AI training and AI expert roles for designers and creatives, covering UX and product design, graphic and brand design, video, motion, 3D and photography. Listings are checked every day. Pay ranges and who can apply come from each platform's public listing.

Base URL: {site}/

This site is for designers and creatives looking for remote AI training, AI evaluation and AI expert contract work. It is curated by Samantha Havas, a senior product designer. The board does not hire anyone itself. Some outbound links are referral links.

Last listing check: {updated}. Open roles: {n}. Pay figures are advertised rates, not earnings. "Not listed" means the posting does not say who can apply.

## Jobs

- [All open roles]({site}/jobs/): Every open remote role, with pay and who can apply. Filter with ?where=outside for roles that are not marked US-only.
{field_lines}
- [Roles open outside the US]({site}/jobs/outside-us/): Roles whose postings confirm they take people outside the US.
- [Pay by field, platform and location]({site}/pay/): Typical advertised hourly rates from the current listings.
- [jobs.json]({site}/jobs.json): Machine-readable feed of every open role.

## Questions

{faq_lines}

## Guides

- [Homepage]({site}/): What AI trainer work involves, how hiring works, and the homepage FAQ.
- [Getting hired]({site}/#hiring): How applications and AI interviews usually work.
- [Who this work suits]({site}/#right-for-you): When this contract work is a good fit, and when it isn't.
"""
    (root / "llms.txt").write_text(text)
    print(f"llms.txt: {n} roles, updated {updated}")


def build(root, site, base, rows, feed, fields, replace_once):
    (root / "faq").mkdir(exist_ok=True)
    faq_meta = [
        pay_page(root, site, base, rows, feed, replace_once),
        legit_page(root, site, base, rows, feed, replace_once),
        outside_page(root, site, base, rows, feed, replace_once),
    ]
    write_llms(root, site, feed, fields, faq_meta)
