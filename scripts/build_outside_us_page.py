#!/usr/bin/env python3
"""Build /jobs/outside-us/: the roles whose postings confirm they take people outside the US.

build_field_pages.py runs this at the end. Roles that don't say who can apply are counted
and linked, never listed as open abroad.
"""
import html
import re
from collections import Counter

from build_pay_page import CSS, roles, save, shell, span, stats

# "Regional" roles limited to these two countries are no use to someone in, say, Spain.
NORTH_AMERICA = re.compile(r"\bUS (?:and|or) Canada\b")


def for_abroad(row):
    """Where a role has region links, its title and Apply button open the US and Canada page.
    Unlink the title and label the button, so people abroad use their region's link."""
    if 'class="regions"' not in row:
        return row
    row = re.sub(r'<a class="role-link"[^>]*>(.*?)</a>', r'<span class="role-link">\1</span>', row, count=1, flags=re.S)
    return row.replace('>Apply<span class="sr-only"> to ', '>US &amp; Canada<span class="sr-only">: apply to ', 1)


def build(root, site, base, rows, feed, replace_once):
    # The feed is sorted by pay, so sort the rows the same way to pair them up.
    num = lambda r, k: int(re.search(rf'data-{k}="(\d+)"', r).group(1))
    pairs = list(zip(feed["jobs"], sorted(rows, key=lambda r: (-num(r, "hi"), -num(r, "lo")))))
    pick = lambda test: [(j, r) for j, r in pairs if test(j)]
    most = pick(lambda j: j["who_can_apply"] == "Most countries")
    canada = pick(lambda j: j["who_can_apply"] == "Regional" and NORTH_AMERICA.search(j["summary"]))
    some = pick(lambda j: j["who_can_apply"] == "Regional" and not NORTH_AMERICA.search(j["summary"]))
    unknown = pick(lambda j: j["who_can_apply"] == "Not listed")
    n_us = sum(j["who_can_apply"] == "US only" for j, _ in pairs)
    confirmed, abroad = len(most) + len(some) + len(canada), len(most) + len(some)
    pay = stats([j for j, _ in most])
    updated = feed["updated"]
    time_tag = re.search(r"<time datetime=.*?</time>", base).group(0)
    head = re.search(r'<table class="jobs">\s*(<thead>.*?</thead>)', base, re.S).group(1)
    signup = re.search(r'<section class="cta".*?</section>', base, re.S).group(0)
    table = lambda group: ('<div class="table-wrap"><table class="jobs">\n' + head + "\n<tbody>\n"
                           + "\n".join(for_abroad(r) for _, r in group) + "\n</tbody></table></div>")
    plats = ", ".join(f"{html.escape(p)} ({n})" for p, n in sorted(Counter(j["platform"] for j, _ in unknown).items(), key=lambda x: (-x[1], x[0])))

    title = "AI Training Jobs for Designers Outside the US"
    url = f"{site}/jobs/outside-us/"
    desc = (f"{confirmed} remote AI training jobs for designers and creatives that confirm they're open outside the US, "
            f"including {len(most)} open in most countries. Pay and location rules for each.")

    by_region = (" Where a role has links by region, use yours, because each region has its own application page."
                 if any('class="regions"' in r for _, r in most) else "")
    sections = [f"""<section class="block" id="most-countries">
<h2>Open in most countries</h2>
<p>These {roles(len(most))} accept people in most places and typically list <b>{span(pay['lo'], pay['hi'])} an hour</b>, though the rate can depend on your country.{by_region}</p>
{table(most)}
</section>"""]
    if some:
        sections.append(f"""<section class="block" id="certain-countries">
<h2>Open in certain countries</h2>
<p>These take applicants from a set list of countries. The highest rate shown may be for the US only, so read the note under each title before you count on it.</p>
{table(some)}
</section>""")
    if canada:
        sections.append(f"""<section class="block" id="canada">
<h2>Open in the US and Canada only</h2>
<p>If you're in Canada, these are open to you as well. If you're anywhere else, skip them.</p>
{table(canada)}
</section>""")
    if unknown:
        sections.append(f"""<section class="block" id="not-listed">
<h2>Roles that don't say</h2>
<p>Another <b>{roles(len(unknown))}</b> don't state who can apply: {plats}. Some may be open to you, but don't assume it. Check the posting before you spend time on an application or interview. <a href="/jobs/?where=outside">See them in the full list</a>.</p>
</section>""")

    main = f"""<main>
<div class="page">
<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/jobs/">Jobs</a> / <span aria-current="page">Outside the US</span></nav>
<p class="label">Current openings</p>
<h1>AI training jobs for designers outside the US</h1>
<p class="answer">Yes, you can do AI training work from outside the US. Of the {len(pairs)} creative roles I'm tracking, <b>{confirmed} confirm they take people outside the US</b>, and {abroad} of those are open beyond the US and Canada. Another {n_us} are US-only.</p>
<p class="lede stats"><span>All remote</span><span>Updated {time_tag}</span></p>
</div>
{chr(10).join(sections)}
<section class="block" id="check-first">
<h2>What to check before you apply</h2>
<ul class="notes">
<li><b>Your country, not just "remote".</b> A remote role can still be limited to certain countries. Look for a location or work authorization line in the posting.</li>
<li><b>The rate for your country.</b> Some platforms pay less outside the US. If the posting shows one wide range, ask which part applies to you.</li>
<li><b>How you'd be paid.</b> Make sure the platform can pay out where you live, and check the currency and any fees.</li>
<li><b>Your working hours.</b> Most of this work is done on your own schedule, but check for set hours or live calls in another time zone.</li>
</ul>
<p>New to this? Start with the <a href="/#hiring">guide to getting hired</a>, or <a href="/pay/">compare pay by field and platform</a>.</p>
</section>
{signup}
</main>"""
    save(root, "jobs/outside-us", shell(base, replace_once, site, title, desc, url, "Outside the US", updated, CSS, main), url, updated)
    print(f"outside-US page: {len(most)} most countries, {len(some)} certain countries, {len(canada)} US and Canada, {len(unknown)} not listed")
