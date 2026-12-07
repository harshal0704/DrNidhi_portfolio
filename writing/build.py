# -*- coding: utf-8 -*-
"""
Builds the "Publications & Academic Works" section of www.drnidhi.net
from writing/catalog.py.

Outputs
  writing/index.html            landing page + search/filter
  writing/<slug>.html           one page per work
  writing/library.json          machine-readable catalog
  writing/print/<slug>.html     print templates (PDF source)
  writing/files/                the original documents + generated PDFs
"""
import os, re, json, shutil, html, subprocess, sys, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from catalog import WORKS, AUTHOR

ROOT = r"C:\Users\nidhi\harshal\DrNidhi_portfolio"
NEW = os.path.join(ROOT, "newdata")
PUB = os.path.join(ROOT, "writing")
FILES = os.path.join(PUB, "files")
PRINT = os.path.join(PUB, "print")
# The canonical public address of the site. www.drnidhi.net is the custom domain
# served by Vercel, which auto-deploys from this repository. Override with the
# SITE_URL environment variable if the primary host changes.
SITE = os.environ.get("SITE_URL", "https://www.drnidhi.net").rstrip("/")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
TODAY = datetime.date.today().isoformat()

for d in (PUB, FILES, PRINT):
    os.makedirs(d, exist_ok=True)


def esc(s):
    if s is None:
        return ""
    if not isinstance(s, str):
        s = str(s)
    return html.escape(s, quote=True)


def slugify(s):
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s


def clean_inline(s):
    """Plain text safe for embedding in a single HTML line."""
    s = re.sub(r"\s+", " ", s or "").strip()
    return s


# ---------------------------------------------------------------- citations
def cite_apa(w):
    authors = [AUTHOR["name"]] + list(w.get("coauthors", []))
    auth = ", ".join(authors)
    year = w.get("year", "n.d.")
    if w["type"] == "Thesis":
        text = (f"{auth} ({year}). {w['title']} [Unpublished master\u2019s dissertation]. "
                f"{w.get('venue', '')}. {w.get('institution', '')}.")
    elif w["type"] == "Article":
        text = f"{auth} ({year}). {w['title']}. {w.get('venue', '')}."
    elif w["type"] == "Abstract":
        text = f"{auth} ({year}). {w['title']} [Conference abstract]. {w.get('venue', '')}."
    else:
        text = f"{auth} ({year}). {w['title']} [Seminar presentation]. {w.get('venue', '')}."
    return f"{text} https://doi.org/{w['doi']}" if w.get("doi") else text


def cite_vancouver(w):
    authors = [AUTHOR["name"]] + list(w.get("coauthors", []))
    numbered = "; ".join(f"{i+1}. {a}" for i, a in enumerate(authors))
    year = w.get("year", "n.d.")
    if w["type"] == "Thesis":
        text = f"{numbered}. {w['title']} [dissertation]. {w.get('venue','')}; {year}."
    elif w["type"] == "Article":
        text = f"{numbered}. {w['title']}. {w.get('venue','')}; {year}."
    elif w["type"] == "Abstract":
        text = f"{numbered}. {w['title']} [abstract]. {w.get('venue','')}; {year}."
    else:
        text = f"{numbered}. {w['title']} [seminar presentation]; {year}; {w.get('venue','')}."
    return f"{text} doi:{w['doi']}." if w.get("doi") else text


def cite_bibtex(w):
    key = slugify(w["title"])[:40]
    auth = " and ".join([AUTHOR["name"]] + list(w.get("coauthors", [])))
    if w["type"] == "Thesis":
        etype, school = "phdthesis", w.get("venue", "")
    elif w["type"] == "Article":
        etype, school = "article", w.get("venue", "")
    else:
        etype, school = "misc", w.get("venue", "")
    kw = ", ".join(w.get("keywords", [])[:5])
    doi = f"\n  doi = {{{w['doi']}}}," if w.get("doi") else ""
    return (f"@{etype}{{{key},\n  author = {{{auth}}},\n  title = {{{w['title']}}},\n"
            f"  year = {{{w.get('year','')}}},\n  school = {{{school}}},{doi}\n"
            f"  keywords = {{{kw}}}\n}}")


# ---------------------------------------------------------------- json-ld
def scholarly_jsonld(w):
    url = f"{SITE}/writing/{w['slug']}.html"
    authors = [{"@type": "Person", "name": AUTHOR["name"],
                "affiliation": {"@type": "Organization", "name": AUTHOR["affiliation"]}}]
    for c in w.get("coauthors", []):
        authors.append({"@type": "Person", "name": c})
    data = {
        "@context": "https://schema.org",
        "@type": "ScholarlyArticle",
        "@id": url + "#article",
        "headline": w["title"],
        "name": w["title"],
        "description": clean_inline(w["abstract"])[:300],
        "url": url,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "datePublished": str(w.get("year", "")),
        "inLanguage": "en",
        "isAccessibleForFree": True,
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "author": authors,
        "keywords": ", ".join(w.get("keywords", [])),
        "articleSection": w.get("type_label", w["type"]),
        "genre": w.get("type", ""),
        "publisher": {"@type": "Organization", "name": "Dr. Nidhi Patel"},
        "about": [{"@type": "MedicalEntity", "name": k} for k in w.get("keywords", [])[:5]],
    }
    if w.get("venue"):
        data["publisher"] = {"@type": "Organization", "name": w["venue"]}
        data["isPartOf"] = {"@type": "PublicationIssue", "name": w["venue"]}
    if w.get("guide"):
        data["editor"] = {"@type": "Person", "name": w["guide"]}
    if w.get("reg_no"):
        data["identifier"] = w["reg_no"]
    if w.get("degree"):
        data["educationalLevel"] = w["degree"]
    if w.get("institution"):
        data["publisher"] = {"@type": "Organization", "name": w["institution"]}
    # citation_* fields — the classic Google Scholar / Scholar-compatible markup
    data["citation_title"] = w["title"]
    data["citation_author"] = [AUTHOR["name"]] + list(w.get("coauthors", []))
    data["citation_publication_date"] = str(w.get("year", ""))
    if w.get("venue"):
        data["citation_journal_title"] = w["venue"]
        data["citation_conference_title"] = w["venue"]
    data["citation_pdf_url"] = f"{SITE}/writing/files/{w['slug']}.pdf"
    data["citation_abstract"] = clean_inline(w["abstract"])
    data["citation_keywords"] = "; ".join(w.get("keywords", []))
    if w.get("doi"):
        data["citation_doi"] = w["doi"]
        data["sameAs"] = [f"https://doi.org/{w['doi']}"]
    return json.dumps(data, indent=2, ensure_ascii=False)


def breadcrumb_jsonld(w):
    url = f"{SITE}/writing/{w['slug']}.html"
    return json.dumps({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Writing & Research", "item": SITE + "/writing/"},
            {"@type": "ListItem", "position": 3, "name": w["title"], "item": url},
        ]
    }, indent=2, ensure_ascii=False)


def collection_jsonld():
    return json.dumps({
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Writing & Research — Dr. Nidhi Patel (M.S.) Ayurveda",
        "url": SITE + "/writing/",
        "description": "Peer-reviewed articles, conference abstracts, seminar presentations and the M.S. (Ayurveda) dissertation of Dr. Nidhi Sanjay Patel in Prasuti Tantra & Stree Roga.",
        "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "name": "Dr. Nidhi Patel (M.S.) — Ayurvedic Women's Wellness",
                     "url": SITE + "/"},
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(WORKS),
            "itemListOrder": "https://schema.org/ItemListOrderDescending",
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "url": f"{SITE}/writing/{w['slug']}.html",
                 "name": w["title"]}
                for i, w in enumerate(sorted(WORKS, key=lambda x: (x.get("year", 0), x["title"]), reverse=True))
            ]
        }
    }, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------- shared html
HEAD_TPL = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="author" content="Dr. Nidhi Sanjay Patel">
<meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="{ogtype}">
<meta property="og:site_name" content="Dr. Nidhi Patel (M.S.) Ayurveda">
<meta property="og:locale" content="en_IN">
<meta property="og:title" content="{ogtitle}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{SITE}/dr-nidhi-patel-profile.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{ogtitle}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{SITE}/dr-nidhi-patel-profile.jpg">
<link rel="icon" type="image/png" href="{SITE}/1.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;500;600;700&family=Playfair+Display:ital,wght@0,400;0,600;0,700;1,400&family=Sacramento&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{css}">
{jsonld}
</head>
<body>
<nav class="pub-nav">
  <div class="wrap">
    <a class="pub-brand" href="{SITE}/">Dr. Nidhi <span>Patel</span></a>
    <ul>
      <li><a href="{SITE}/">Home</a></li>
      <li><a href="{SITE}/#about">About</a></li>
      <li><a href="{SITE}/#services">Services</a></li>
      <li><a href="{SITE}/writing/" aria-current="page">Writing</a></li>
      <li><a href="{SITE}/#contact">Contact</a></li>
    </ul>
  </div>
</nav>
"""

FOOT_TPL = """
<footer class="pub-footer">
  <div class="wrap footer-grid">
    <div>
      <p><strong>Dr. Nidhi Sanjay Patel</strong> — B.A.M.S., M.S. (Ayurveda), Prasuti Tantra &amp; Stree Roga.<br>
      Assistant Professor, Department of Prasuti Tantra &amp; Stree Roga, Uka Tarsadia University, Bardoli, Gujarat.</p>
      <p><a href="mailto:{email}">{email}</a> &middot; <a href="tel:{phone}">{phone}</a></p>
    </div>
    <div>
      <p><a href="{SITE}/writing/">All writing</a> &middot; <a href="{SITE}/writing/library.json">Catalogue JSON</a> &middot; <a href="{SITE}/rss.xml">RSS feed</a> &middot; <a href="#">Back to top &uarr;</a></p>
      <p>All works on this page are published by the author for open access and are free to read and share.<br>
      &copy; {year} Dr. Nidhi Patel. Content licensed CC BY 4.0 unless otherwise noted.</p>
    </div>
  </div>
</footer>
</body>
</html>
"""


def page_head(title, desc, canonical, ogtype="article", css="assets/writing.css", jsonld=""):
    blocks = jsonld if isinstance(jsonld, (list, tuple)) else ([jsonld] if jsonld else [])
    jl = "".join(f'\n    <script type="application/ld+json">\n{b}\n    </script>' for b in blocks)
    return HEAD_TPL.format(title=esc(title), desc=esc(desc), canonical=canonical,
                           ogtype=ogtype, ogtitle=esc(title), css=css, jsonld=jl, SITE=SITE)


# ---------------------------------------------------------------- related works
def related_for(w, limit=4):
    kw = set(k.lower() for k in w.get("keywords", []))
    scored = []
    for o in WORKS:
        if o["slug"] == w["slug"]:
            continue
        ok = set(k.lower() for k in o.get("keywords", []))
        score = len(kw & ok)
        if score:
            scored.append((score, o))
    scored.sort(key=lambda x: (-x[0], x[1]["title"]))
    return [o for _, o in scored[:limit]]


# ---------------------------------------------------------------- work page
def render_work_page(w):
    url = f"{SITE}/writing/{w['slug']}.html"
    desc = clean_inline(w["abstract"])[:300]
    keywords = "".join(f'<a href="{SITE}/writing/?q={k.replace(" ", "+")}">{esc(k)}</a>' for k in w.get("keywords", []))
    coauthor_rows = ""
    if w.get("coauthors"):
        coauthor_rows = f"<tr><th>Co-author(s)</th><td>{esc('; '.join(w['coauthors']))}</td></tr>"
    guide_row = f"<tr><th>Guide / Supervisor</th><td>{esc(w['guide'])}</td></tr>" if w.get("guide") else ""
    deg_row = f"<tr><th>Degree</th><td>{esc(w['degree'])}</td></tr>" if w.get("degree") else ""
    inst_row = f"<tr><th>Institution</th><td>{esc(w['institution'])}</td></tr>" if w.get("institution") else ""
    reg_row = f"<tr><th>Registration no.</th><td>{esc(w['reg_no'])}</td></tr>" if w.get("reg_no") else ""
    doi_row = (f'<tr><th>DOI</th><td><a href="https://doi.org/{esc(w["doi"])}" '
               f'rel="noopener">{esc(w["doi"])}</a></td></tr>') if w.get("doi") else ""

    rel = related_for(w)
    rel_html = ""
    if rel:
        items = "".join(
            f'<li><a href="{SITE}/writing/{r["slug"]}.html">{esc(r["title"])}</a> '
            f'<span style="color:var(--text-soft)"> — {esc(r.get("type_label", r["type"]))}, {r.get("year","")}</span></li>'
            for r in rel)
        rel_html = f'<section class="related"><h2>Related reading</h2><ul class="related-list">{items}</ul></section>'

    body = f"""
<main class="pub-article">
  <div class="wrap narrow">
    <nav class="breadcrumb" aria-label="Breadcrumb">
      <a href="{SITE}/">Home</a><span>/</span>
      <a href="{SITE}/writing/">Writing</a><span>/</span>
      <span>{esc(w.get('type_label', w['type']))}</span>
    </nav>

    <article>
      <header class="work-head">
        <span class="work-type">{esc(w.get('type_label', w['type']))}</span>
        <h1>{esc(w['title'])}</h1>
        {f'<p class="work-sub">{esc(w["subtitle"])}</p>' if w.get("subtitle") else ''}
        <p class="hook-line">{esc(w['hook'])}</p>
      </header>

      <div class="action-row">
        <a class="btn primary" href="files/{w['slug']}.pdf" download>Download the full text (PDF)</a>
        <a class="btn" href="files/{w['slug']}-source.{esc(w['source_ext'])}" download>Original file ({esc(w['source_ext'].upper())})</a>
        <a class="btn ghost" href="#cite">Cite this work</a>
      </div>

      <table class="meta-table">
        <tbody>
          <tr><th>Author</th><td>{esc(AUTHOR['name'])}, {esc(AUTHOR['degrees'])}</td></tr>
          {coauthor_rows}
          {guide_row}
          {deg_row}
          {inst_row}
          <tr><th>Year</th><td>{esc(w.get('year',''))}</td></tr>
          {f'<tr><th>Venue</th><td>{esc(w["venue"])}</td></tr>' if w.get('venue') else ''}
          {reg_row}
          {doi_row}
        </tbody>
      </table>

      <section class="abstract-box">
        <h2>Abstract</h2>
        <p>{esc(w['abstract'])}</p>
        <div class="keyword-row">{keywords}</div>
      </section>

      <div class="note">
        <strong>How to read this.</strong> This work is published here in full and free for clinicians, postgraduate
        students, researchers and patients. If it is useful to you, please cite it using the format below — every
        citation strengthens the reach of this research. Questions about the work can be sent directly to
        <a href="mailto:{AUTHOR['email']}">{AUTHOR['email']}</a>.
      </div>

      <section class="cite-box" id="cite">
        <h2>Cite this work</h2>
        <div class="cite-label">APA 7th</div>
        <p class="cite-text">{esc(cite_apa(w))}</p>
        <div class="cite-label">Vancouver</div>
        <p class="cite-text">{esc(cite_vancouver(w))}</p>
        <div class="cite-label">BibTeX</div>
        <p class="cite-text">{esc(cite_bibtex(w))}</p>
        {f'<div class="cite-label">DOI</div><p class="cite-text"><a href="https://doi.org/{esc(w["doi"])}" rel="noopener">https://doi.org/{esc(w["doi"])}</a></p>' if w.get("doi") else ''}
      </section>

      {rel_html}
    </article>
  </div>
</main>
"""
    foot = FOOT_TPL.format(SITE=SITE, email=AUTHOR["email"], phone=AUTHOR["phone"], year=TODAY[:4])
    head = page_head(
        f"{w['title']} — {w.get('type_label', w['type'])} | Dr. Nidhi Patel (M.S.) Ayurveda",
        desc, url, ogtype="article", css="assets/writing.css",
        jsonld=[scholarly_jsonld(w), breadcrumb_jsonld(w)])
    return head + body + foot


# ---------------------------------------------------------------- print page
def render_print_page(w, body_html="", full_text=False):
    """Clean, print-optimised sheet. With body_html the full source text follows the cover."""
    kw = "".join(f'<span class="kw">{esc(k)}</span>' for k in w.get("keywords", []))
    authors = esc(AUTHOR["name"]) + "".join(f"<br><span class='co'>{esc(c)}</span>" for c in w.get("coauthors", []))
    details = []
    if w.get("guide"):
        details.append(f"<div><b>Guide / Supervisor</b><br>{esc(w['guide'])}</div>")
    if w.get("degree"):
        details.append(f"<div><b>Degree</b><br>{esc(w['degree'])}</div>")
    if w.get("institution"):
        details.append(f"<div><b>Institution</b><br>{esc(w['institution'])}</div>")
    if w.get("venue"):
        details.append(f"<div><b>Venue</b><br>{esc(w['venue'])}</div>")
    details.append(f"<div><b>Year</b><br>{esc(w.get('year',''))}</div>")
    if w.get("reg_no"):
        details.append(f"<div><b>Registration no.</b><br>{esc(w['reg_no'])}</div>")

    body_block = ""
    if full_text and body_html:
        body_block = f"""
<div class="pagebreak"></div>
<h2 class="fulltext-h">Full text</h2>
<p class="fulltext-note">Reproduced below is the complete text of the source document as submitted, reformatted
for reading on the web and in print. The original file is also available alongside this PDF.</p>
<div class="fulltext">{body_html}</div>"""

    doi_block = ""
    if w.get("doi"):
        doi_block = (f'<p class="doi"><b>DOI</b> '
                     f'<a href="https://doi.org/{esc(w["doi"])}">{esc(w["doi"])}</a> &middot; permanently archived '
                     f'on Zenodo &middot; also free at <a href="{SITE}/writing/{w["slug"]}.html">'
                     f'{SITE}/writing/{w["slug"]}.html</a></p>')

    # The cover is a citation sheet, not the article: keep a readable excerpt so
    # it stays on one page. The complete abstract is on the work page and in the
    # full text below.
    cover_abstract = clean_inline(w["abstract"])
    if len(cover_abstract) > 480:
        cover_abstract = cover_abstract[:480].rsplit(" ", 1)[0].rstrip(",;:.") + " \u2026"

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<title>{esc(w['title'])}</title>
<style>
  @page {{ size: A4; margin: 16mm 15mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: Georgia, 'Times New Roman', serif; color:#2b1d30; line-height:1.5; margin:0; font-size:10.3pt; }}
  .rule-top {{ height:5px; background:linear-gradient(90deg,#C5A880,#D9C2D3,#D2DBCE); margin-bottom:18px; }}
  .kicker {{ font-family:'Poppins',Arial,sans-serif; font-size:8pt; letter-spacing:.2em; text-transform:uppercase; color:#8E5572; font-weight:600; }}
  h1 {{ font-size:17pt; line-height:1.18; margin:7px 0 5px; font-weight:700; }}
  .sub {{ font-size:10.8pt; color:#6B5470; font-style:italic; margin:0 0 11px; }}
  .authors {{ border-top:1px solid #e2d7c9; border-bottom:1px solid #e2d7c9; padding:9px 0; margin:12px 0 4px; font-size:10.2pt; }}
  .authors .co {{ color:#6B5470; font-size:9.4pt; }}
  .meta {{ display:flex; flex-wrap:wrap; gap:4px 24px; font-size:9.2pt; margin:10px 0 16px; color:#4a3550; }}
  .hook {{ font-size:10.4pt; font-style:italic; color:#8E5572; border-left:3px solid #C5A880; padding:4px 0 4px 12px; margin:10px 0 13px; }}
  h2 {{ font-size:11.4pt; margin:14px 0 5px; padding-bottom:3px; border-bottom:1px solid #e2d7c9; }}
  .abstract {{ background:#FAF6F0; border:1px solid #eee2d3; padding:10px 12px; font-size:9.9pt; }}
  .kwrow {{ margin-top:11px; }}
  .kw {{ display:inline-block; font-family:'Poppins',Arial,sans-serif; font-size:7.8pt; border:1px solid #d9c9b4;
         border-radius:999px; padding:2px 9px; margin:0 4px 4px 0; color:#6B5470; }}
  .cite {{ font-size:8.8pt; background:#fff; border:1px solid #eee2d3; padding:7px 10px; margin:5px 0; }}
  .citelbl {{ font-family:'Poppins',Arial,sans-serif; font-size:7.2pt; letter-spacing:.16em; text-transform:uppercase; color:#8E5572; font-weight:600; }}
  .doi {{ font-size:9pt; color:#4a3550; margin:11px 0 0; line-height:1.5; }}
  .doi b {{ font-family:'Poppins',Arial,sans-serif; font-size:7.2pt; letter-spacing:.16em; text-transform:uppercase; color:#8E5572; }}
  .doi a {{ color:#8E5572; text-decoration:none; }}
  .foot {{ margin-top:13px; padding-top:7px; border-top:1px solid #e2d7c9; font-size:8.4pt; color:#6B5470;
           font-family:'Poppins',Arial,sans-serif; }}
  .foot a {{ color:#8E5572; }}
  .pagebreak {{ page-break-before: always; break-before: page; }}
  .fulltext-h {{ border-bottom:2px solid #C5A880; }}
  .fulltext-note {{ font-size:9.4pt; color:#6B5470; font-style:italic; margin-bottom:16px; }}
  .fulltext p {{ margin:0 0 9px; text-align:justify; hyphens:auto; }}
  .fulltext h2 {{ font-size:12pt; margin:20px 0 7px; border-bottom:none; color:#6d3f57; }}
  .fulltext h2.slide-title {{ color:#6d3f57; }}
</style></head><body>
<div class="rule-top"></div>
<div class="kicker">{esc(w.get('type_label', w['type']))}</div>
<h1>{esc(w['title'])}</h1>
{f'<p class="sub">{esc(w["subtitle"])}</p>' if w.get('subtitle') else ''}
<div class="authors">{authors}</div>
<div class="meta">{''.join(details)}</div>
<div class="hook">{esc(w['hook'])}</div>
<h2>Abstract</h2>
<div class="abstract"><p>{esc(cover_abstract)}</p>
<div class="kwrow">{kw}</div></div>
<h2>Cite this work</h2>
<div class="citelbl">APA 7th</div><div class="cite">{esc(cite_apa(w))}</div>
<div class="citelbl">Vancouver</div><div class="cite">{esc(cite_vancouver(w))}</div>
{doi_block}
{body_block}
<div class="foot">
  Open-access copy published by the author at {SITE}/writing/{w['slug']}.html<br>
  Dr. Nidhi Sanjay Patel — {AUTHOR['email']} &middot; Licensed CC BY 4.0
</div>
</body></html>
"""


# ---------------------------------------------------------------- index page
def person_jsonld():
    """Person + profile + publication list for the root page."""
    data = {
        "@context": "https://schema.org",
        "@type": "Person",
        "@id": SITE + "/#person",
        "name": AUTHOR["name"],
        "alternateName": ["Dr. Nidhi Patel", "Nidhi Sanjay Patel", "N. Patel"],
        "honorificPrefix": "Dr.",
        "jobTitle": "Assistant Professor, Department of Prasuti Tantra & Stree Roga",
        "description": ("Ayurvedic physician and Assistant Professor specialising in Prasuti Tantra & Stree Roga "
                        "(Ayurvedic obstetrics and gynaecology). Clinical researcher in Uttarbasti, fertility, "
                        "Panchakarma and preventive women's health."),
        "url": SITE + "/",
        "image": SITE + "/dr-nidhi-patel-profile.jpg",
        "email": "mailto:" + AUTHOR["email"],
        "telephone": AUTHOR["phone"],
        "medicalSpecialty": "Ayurvedic Medicine",
        "knowsAbout": ["Ayurvedic Gynecology", "Prasuti Tantra", "Stree Roga", "PCOS (PCOD)",
                       "Ayurvedic Fertility Treatment", "Uttar Basti", "Panchakarma",
                       "Antenatal Care (Garbhini Paricharya)", "Menstrual Disorders"],
        "alumniOf": [
            {"@type": "CollegeOrUniversity", "name": "Dr. N.R.S. Govt. Ayurvedic College, Vijayawada"},
            {"@type": "CollegeOrUniversity", "name": "Dr. N.T.R. University of Health Sciences, Vijayawada"},
            {"@type": "CollegeOrUniversity", "name": "Parul University, Vadodara"},
        ],
        "affiliation": {"@type": "CollegeOrUniversity", "name": "Uka Tarsadia University (UTU), Bardoli"},
        "worksFor": {"@type": "CollegeOrUniversity", "name": "Uka Tarsadia University (UTU), Bardoli"},
        "hasCredential": [
            {"@type": "EducationalOccupationalCredential", "name": "M.S. (Ayurveda) — Prasuti Tantra & Stree Roga",
             "credentialCategory": "degree", "educationalLevel": "Postgraduate",
             "alumniOf": {"@type": "CollegeOrUniversity", "name": "Dr. N.T.R. University of Health Sciences, Vijayawada"}},
            {"@type": "EducationalOccupationalCredential", "name": "B.A.M.S. — Bachelor of Ayurvedic Medicine & Surgery",
             "credentialCategory": "degree", "educationalLevel": "Undergraduate",
             "alumniOf": {"@type": "CollegeOrUniversity", "name": "Parul University, Vadodara"}},
        ],
        "hasPublished": [
            {"@type": "ScholarlyArticle", "name": w["title"], "datePublished": str(w.get("year", "")),
             "url": f"{SITE}/writing/{w['slug']}.html"} for w in WORKS
        ],
    }
    return json.dumps(data, indent=2, ensure_ascii=False)


def patch_index():
    """Guarantee the root page links to /writing/.

    The landing page owns its own header, Person JSON-LD and publications
    teaser; none of that is rewritten here. The only repair this makes is
    putting the Writing nav item back if it has gone missing, because without
    it the sub-site is unreachable from the site itself.
    """
    path = os.path.join(ROOT, "index.html")
    # newline="" keeps CRLF intact - a rebuild must not churn the whole file.
    with open(path, encoding="utf-8", newline="") as f:
        html_src = f.read()
    original = html_src

    if 'href="writing/"' not in html_src:
        nl = "\r\n" if "\r\n" in html_src else "\n"
        html_src = html_src.replace(
            '<li><a href="#faq">FAQ</a></li>',
            '<li><a href="writing/" class="nav-writing">Writing</a></li>' + nl +
            '                <li><a href="#faq">FAQ</a></li>', 1)

    if html_src != original:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(html_src)
        return True
    return False


def render_index():
    ordered = sorted(WORKS, key=lambda x: (x.get("year", 0), x["slug"]), reverse=True)
    types = []
    for w in ordered:
        if w["type"] not in types:
            types.append(w["type"])

    cards = []
    for w in ordered:
        search = " ".join([w["title"], w.get("subtitle", ""), w.get("type_label", ""),
                           w.get("venue", ""), " ".join(w.get("keywords", [])), w.get("hook", "")])
        chips = "".join(f'<span class="chip">{esc(c)}</span>' for c in
                         [w.get("type_label", w["type"]), str(w.get("year", ""))])
        doi_chip = (f'<a class="chip chip-doi" href="https://doi.org/{esc(w["doi"])}" '
                    f'target="_blank" rel="noopener" '
                    f'title="DOI: {esc(w["doi"])}">DOI &nearr;</a>') if w.get("doi") else ""
        cards.append(f"""
        <article class="work-card" data-work-card data-type="{esc(w['type'])}" data-search="{esc(search)}">
          <span class="work-type">{esc(w.get('type_label', w['type']))}</span>
          <h3><a href="{w['slug']}.html">{esc(w['title'])}</a></h3>
          <p>{esc(w['hook'])}</p>
          <div class="work-meta">{chips}{doi_chip}</div>
          <a class="work-cta" href="{w['slug']}.html">Read &amp; download <span class="cta-arrow">&rarr;</span></a>
        </article>""")

    filters = ['<button class="filter-btn active" data-filter="all" aria-pressed="true">All works</button>']
    for t in types:
        n = sum(1 for w in WORKS if w["type"] == t)
        label = {"Thesis": "Thesis", "Article": "Articles", "Abstract": "Abstracts",
                 "Seminar": "Seminar talks"}.get(t, t)
        filters.append(f'<button class="filter-btn" data-filter="{esc(t)}" aria-pressed="false">{esc(label)} ({n})</button>')

    featured = [w for w in ordered if w.get("featured")]
    feat_html = ""
    if featured:
        items = "".join(
            f'<li{" class=\"featured-lead\"" if i == 0 else ""}>'
            f'<span class="feat-num" aria-hidden="true">{i + 1:02d}</span>'
            f'<a href="{w["slug"]}.html">{esc(w["title"])}</a>'
            f'<span class="feat-meta"> {esc(w.get("type_label",""))} &middot; {w.get("year","")}</span></li>'
            for i, w in enumerate(featured))
        feat_html = f"""
        <section class="pub-section">
          <div class="section-label">Featured</div>
          <h2 class="pub-h2">Start here</h2>
          <div class="rule"></div>
          <ul class="related-list featured-list">{items}</ul>
        </section>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Writing &amp; Research | Dr. Nidhi Patel (M.S.) Ayurveda</title>
<meta name="description" content="What Dr. Nidhi Patel has written and researched on Ayurvedic women's health — a clinical dissertation on Uttar Basti for scanty periods, an article on Pumsavana Karma, and notes from her seminars. Free to read, free to download, and written to be understood.">
<meta name="author" content="Dr. Nidhi Sanjay Patel">
<meta name="keywords" content="Dr Nidhi Patel, Ayurveda, Prasuti Tantra, Stree Roga, Uttarbasti, Artava Kshaya, Hypomenorrhoea, Pumsavana, Panchakarma, Vandyatwa, Preconceptional care, fertility, women's health, research publications, open access">
<meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">
<link rel="canonical" href="{SITE}/writing/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Dr. Nidhi Patel (M.S.) Ayurveda">
<meta property="og:locale" content="en_IN">
<meta property="og:title" content="Writing &amp; Research | Dr. Nidhi Patel (M.S.) Ayurveda">
<meta property="og:description" content="Research and writing on Ayurvedic women's health — a clinical dissertation, a published article, conference abstracts and seminar notes. Free to read and download.">
<meta property="og:url" content="{SITE}/writing/">
<meta property="og:image" content="{SITE}/dr-nidhi-patel-profile.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Writing &amp; Research | Dr. Nidhi Patel">
<meta name="twitter:description" content="Research and writing on Ayurvedic women's health — free to read and download.">
<meta name="twitter:image" content="{SITE}/dr-nidhi-patel-profile.jpg">
<link rel="icon" type="image/png" href="{SITE}/1.png">
<link rel="alternate" type="application/rss+xml" title="Dr. Nidhi Patel — Writing" href="{SITE}/rss.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;500;600;700&family=Playfair+Display:ital,wght@0,400;0,600;0,700;1,400&family=Sacramento&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/writing.css">
<script type="application/ld+json">
{collection_jsonld()}
</script>
</head>
<body>
<nav class="pub-nav">
  <div class="wrap">
    <a class="pub-brand" href="{SITE}/">Dr. Nidhi <span>Patel</span></a>
    <ul>
      <li><a href="{SITE}/">Home</a></li>
      <li><a href="{SITE}/#about">About</a></li>
      <li><a href="{SITE}/#services">Services</a></li>
      <li><a href="{SITE}/writing/" aria-current="page">Writing</a></li>
      <li><a href="{SITE}/#contact">Contact</a></li>
    </ul>
  </div>
</nav>

<header class="pub-hero">
  <div class="wrap">
    <span class="eyebrow">Free to read &middot; Free to download</span>
    <h1 class="pub-title">Writing &amp;<br><span class="accent">Research</span></h1>
    <p class="pub-lede">I have always believed that what I learn in the clinic should be written down and
    shared — with patients who want to understand their own bodies, and with students and researchers who
    are working on the same questions. So here is everything I have written: my M.S. (Ayurveda) dissertation on
    Uttar Basti for scanty periods, a published article on Pumsavana Karma, abstracts from conferences, and
    notes from my seminars. Read them in full, download them, and use them.</p>
    <p class="pub-sign" aria-hidden="true">Dr. Nidhi Patel</p>
    <div class="pub-stats">
      <div class="pub-stat"><b>{len(WORKS)}</b><span>Pieces</span></div>
      <div class="pub-stat"><b>{sum(1 for w in WORKS if w['type']=='Seminar')}</b><span>Seminar notes</span></div>
      <div class="pub-stat"><b>{sum(1 for w in WORKS if w['type']=='Abstract')}</b><span>Conference abstracts</span></div>
      <div class="pub-stat"><b>{sum(1 for w in WORKS if w['type']=='Article')}</b><span>Published articles</span></div>
      <div class="pub-stat"><b>1</b><span>M.S. dissertation</span></div>
    </div>
  </div>
</header>

<main class="wrap">
  {feat_html}
  <section class="pub-section">
    <div class="section-label">Everything here</div>
    <h2 class="pub-h2">Read, search, download</h2>
    <div class="rule"></div>
    <div class="filter-bar">
      <input type="search" id="pubSearch" placeholder="Search by title, topic or keyword&hellip;" aria-label="Search writing">
      {''.join(filters)}
      <span class="filter-count" id="pubCount"></span>
    </div>
    <div class="work-grid">
      {''.join(cards)}
    </div>
    <p id="pubEmpty" class="empty-state" style="display:none">Nothing matches that search. Try a broader word such as
    &ldquo;Ayurveda&rdquo;, &ldquo;fertility&rdquo;, &ldquo;labour&rdquo; or &ldquo;periods&rdquo;.</p>
  </section>

  <section class="pub-section">
    <div class="section-label">For students, doctors &amp; researchers</div>
    <h2 class="pub-h2">Please use, cite and build on this</h2>
    <div class="rule"></div>
    <p style="color:var(--text-soft); max-width:820px">Every piece here carries a ready-made citation in APA, Vancouver
    and BibTeX, so you can reference it in a thesis or a paper without hunting for details. The full catalogue is
    also available as a machine-readable file at
    <a href="library.json">writing/library.json</a> and as an <a href="{SITE}/rss.xml">RSS feed</a> of new work.</p>
    <p style="color:var(--text-soft); max-width:820px">If you are a postgraduate student or a colleague working in
    Prasuti Tantra, Stree Roga, fertility, or the Ayurvedic management of women's health, please treat these as a
    starting point rather than an end point. And if you are a patient reading this to understand your own situation
    better — that is exactly why it is here.</p>
  </section>
</main>
{FOOT_TPL.format(SITE=SITE, email=AUTHOR['email'], phone=AUTHOR['phone'], year=TODAY[:4]).replace("</body>\n</html>\n", "")}
<script src="assets/writing.js"></script>
</body>
</html>
"""


# ---------------------------------------------------------------- files
def stage_files():
    """Copy the original documents into writing/files/ with clean names."""
    staged = {}
    for w in WORKS:
        src = os.path.join(NEW, w["primary"])
        ext = os.path.splitext(w["primary"])[1].lower().lstrip(".")
        dst = os.path.join(FILES, f"{w['slug']}-source.{ext}")
        shutil.copy2(src, dst)
        w["source_ext"] = ext
        staged[w["slug"]] = dst
    return staged


def build_library_json():
    data = {
        "version": "1.0",
        "generated": TODAY,
        "author": {
            "name": AUTHOR["name"], "short": AUTHOR["short"], "degrees": AUTHOR["degrees"],
            "designation": AUTHOR["designation"], "affiliation": AUTHOR["affiliation"],
            "email": AUTHOR["email"], "phone": AUTHOR["phone"], "regNo": AUTHOR["reg_no"],
            "profilePage": SITE + "/", "writingPage": SITE + "/writing/",
        },
        "license": "CC BY 4.0",
        "count": len(WORKS),
        "works": []
    }
    for w in sorted(WORKS, key=lambda x: (x.get("year", 0), x["slug"]), reverse=True):
        data["works"].append({
            "slug": w["slug"],
            "type": w["type"],
            "typeLabel": w.get("type_label", w["type"]),
            "title": w["title"],
            "subtitle": w.get("subtitle", ""),
            "hook": w["hook"],
            "abstract": w["abstract"],
            "year": w.get("year"),
            "venue": w.get("venue", ""),
            "degree": w.get("degree", ""),
            "institution": w.get("institution", ""),
            "guide": w.get("guide", ""),
            "coauthors": w.get("coauthors", []),
            "keywords": w.get("keywords", []),
            "regNo": w.get("reg_no", ""),
            "url": f"{SITE}/writing/{w['slug']}.html",
            "pdf": f"{SITE}/writing/files/{w['slug']}.pdf",
            "doi": w.get("doi", ""),
            "doiUrl": f"https://doi.org/{w['doi']}" if w.get("doi") else "",
            "source": f"{SITE}/writing/files/{w['slug']}-source.{w.get('source_ext','')}",
            "citations": {"apa": cite_apa(w), "vancouver": cite_vancouver(w), "bibtex": cite_bibtex(w)},
        })
    with open(os.path.join(PUB, "library.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return data


def finalize_pdf(path, w, cover_pages=0):
    """Give every download real metadata and bookmarks, whatever produced it.

    PDFs rendered by headless Chrome arrive with only the browser's own
    metadata: 'HeadlessChrome' as creator, no title, no author, no DOI. A file
    that leaves this site and lands in a reference manager, a repository or a
    student's downloads folder should describe itself, so the fields are
    written here for every work, merged or rendered.
    """
    from pypdf import PdfReader, PdfWriter
    reader = PdfReader(path)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    keywords = list(w.get("keywords", []))
    if w.get("doi"):
        keywords.append(f"DOI {w['doi']}")
    writer.add_metadata({
        "/Title": w["title"],
        "/Author": AUTHOR["name"],
        "/Subject": clean_inline(w["abstract"])[:250],
        "/Keywords": "; ".join(keywords),
        "/Creator": "Dr. Nidhi Patel open-access publications",
    })
    writer.add_outline_item("Cover & abstract", 0)
    if cover_pages and len(reader.pages) > cover_pages:
        writer.add_outline_item("Full text", cover_pages)
    with open(path, "wb") as f:
        writer.write(f)


def build_pdfs():
    """Render each work to a full-text open-access PDF using headless Chrome.

    For sources that are already a PDF, the printed cover sheet is merged in front of
    the original document with pypdf so the download carries both the citation-ready
    metadata and the complete original text.
    """
    import extractor
    made, failed, notes = [], [], []
    for w in WORKS:
        src_path = os.path.join(NEW, w["primary"])
        is_pdf = w["source_ext"] == "pdf"

        body_html = ""
        if not is_pdf:
            body_html, plain = extractor.extract(src_path)
            if len(plain.strip()) < 200:
                notes.append(f"{w['slug']}: little extractable text ({len(plain.strip())} chars) — cover sheet only")
                body_html = ""

        tmpl = os.path.join(PRINT, f"{w['slug']}.html")
        with open(tmpl, "w", encoding="utf-8") as f:
            f.write(render_print_page(w, body_html=body_html, full_text=not is_pdf))

        cover = os.path.join(PRINT, f"{w['slug']}-cover.pdf")
        final = os.path.join(FILES, f"{w['slug']}.pdf")
        for p in (cover, final):
            if os.path.exists(p):
                os.remove(p)

        cmd = [CHROME, "--headless", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
               f"--print-to-pdf={cover}", f"file:///{tmpl.replace(os.sep, '/')}"]
        try:
            subprocess.run(cmd, capture_output=True, timeout=180)
        except Exception as e:
            failed.append((w["slug"], str(e)[:200]))
            continue

        if not (os.path.exists(cover) and os.path.getsize(cover) > 2000):
            failed.append((w["slug"], "cover render failed"))
            continue

        try:
            cover_pages = 0
            if is_pdf:
                from pypdf import PdfReader, PdfWriter
                writer = PdfWriter()
                cover_reader = PdfReader(cover)
                for page in cover_reader.pages:
                    writer.add_page(page)
                cover_pages = len(cover_reader.pages)
                for page in PdfReader(src_path).pages:
                    writer.add_page(page)
                with open(final, "wb") as f:
                    writer.write(f)
            else:
                shutil.copy2(cover, final)
            finalize_pdf(final, w, cover_pages)
            made.append(w["slug"])
        except Exception as e:
            failed.append((w["slug"], f"merge failed: {e}"))
    return made, failed, notes


def build_sitemap():
    """sitemap.xml covering the home page, the publications index and every work."""
    urls = [(SITE + "/", TODAY, "1.0", "weekly"),
            (SITE + "/writing/", TODAY, "0.9", "weekly")]
    for w in WORKS:
        urls.append((f"{SITE}/writing/{w['slug']}.html", TODAY, "0.8", "monthly"))
    body = "\n".join(
        f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{lm}</lastmod>\n"
        f"    <changefreq>{cf}</changefreq>\n    <priority>{pr}</priority>\n  </url>"
        for loc, lm, pr, cf in urls)
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
           'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
           + body + "\n</urlset>\n")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(xml)
    return len(urls)


def build_robots():
    txt = f"""# robots.txt for {SITE}
User-agent: *
Allow: /
Disallow: /writing/print/

# Crawl the whole publication library at a gentle pace.
Crawl-delay: 1

User-agent: Googlebot
Allow: /

User-agent: Googlebot-News
Allow: /

User-agent: bingbot
Allow: /

User-agent: GPTBot
Allow: /

User-agent: CCBot
Allow: /

User-agent: SemanticScholarBot
Allow: /

User-agent: academic crawlers
Allow: /

Sitemap: {SITE}/sitemap.xml
"""
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(txt)


def build_rss():
    items = []
    for w in sorted(WORKS, key=lambda x: (-x.get("year", 0), x["title"])):
        url = f"{SITE}/writing/{w['slug']}.html"
        items.append(f"""    <item>
      <title>{esc(w['title'])}</title>
      <link>{url}</link>
      <guid isPermaLink="true">{url}</guid>
      <pubDate>{datetime.datetime(w.get('year', 2024), 1, 1).strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate>
      <category>{esc(w.get('type_label', w['type']))}</category>
      <description>{esc(clean_inline(w['abstract'])[:600])}</description>
      <dc:creator>Dr. Nidhi Sanjay Patel</dc:creator>
    </item>""")
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>Dr. Nidhi Patel (M.S.) — Writing &amp; Research</title>
    <link>{SITE}/writing/</link>
    <atom:link href="{SITE}/rss.xml" rel="self" type="application/rss+xml"/>
    <description>The writing and research of Dr. Nidhi Sanjay Patel, M.S. (Ayurveda) in Prasuti Tantra &amp; Stree Roga: dissertation, journal articles, conference abstracts and seminar notes. Free to read and download.</description>
    <language>en-in</language>
    <copyright>Dr. Nidhi Sanjay Patel</copyright>
    <lastBuildDate>{datetime.datetime.now(datetime.timezone.utc).strftime('%a, %d %b %Y %H:%M:%S +0000')}</lastBuildDate>
    <generator>DrNidhi_portfolio build pipeline</generator>
{chr(10).join(items)}
  </channel>
</rss>
"""
    with open(os.path.join(ROOT, "rss.xml"), "w", encoding="utf-8") as f:
        f.write(xml)


def main():
    print("staging source files...")
    stage_files()
    print("writing pages...")
    with open(os.path.join(PUB, "index.html"), "w", encoding="utf-8") as f:
        f.write(render_index())
    for w in WORKS:
        with open(os.path.join(PUB, f"{w['slug']}.html"), "w", encoding="utf-8") as f:
            f.write(render_work_page(w))
    build_library_json()
    print("patching root index.html...")
    print("  index patched" if patch_index() else "  index already current")
    n = build_sitemap()
    build_robots()
    build_rss()
    print(f"  sitemap: {n} urls | robots.txt + rss.xml written")
    print("rendering PDFs...")
    made, failed, notes = build_pdfs()
    print(f"  PDFs made: {len(made)} | failed: {len(failed)}")
    for s, e in failed:
        print("   FAIL", s, e.replace("\n", " ")[:200])
    for n in notes:
        print("   NOTE", n)
    print("done.")


if __name__ == "__main__":
    main()
