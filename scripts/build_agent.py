"""Build the public research index from the visible site and reviewed PDF notes."""
from html import escape
import json
import re
import sys
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from jinja2 import Environment, StrictUndefined
from sync_metrics import ROOT, pages

BASE = "https://" + (ROOT / "CNAME").read_text().strip() + "/"
PERSON = BASE + "#person"
METRICS = BASE + "assets/data/scholar.json"
TYPES = {"Preprints": "preprint", "Journal Articles": "journal_article",
         "Conference Papers": "conference_paper", "Dissertations": "doctoral_dissertation"}
# Full names as printed in the two papers that use initials on the website.
AUTHORS = {
    "2025-high-fidelity-modeling": ["Bo Peng", "Yang An", "Mengwei Zhang", "Zhengru Ren"],
    "2025-multi-usv-monitoring": ["Mengwei Zhang", "Zhengru Ren", "Yuqing He",
                                 "Decai Li", "Liying Yang", "Yang An"],
}
# Selected implementation languages from the linked GitHub repositories.
LANGUAGES = {"inkferry": ["Python", "JavaScript", "Java"],
             "monitor_plus": ["Rust", "TypeScript", "Python"],
             "Digitizer_Plus": ["TypeScript", "JavaScript", "Rust"],
             "flight-fare": ["Python"]}


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def soup(path):
    return BeautifulSoup(read(path), "html.parser")


def link(url):
    if url.startswith("/") and not (ROOT / urlsplit(url).path.lstrip("/")).exists():
        raise ValueError(f"Missing site resource {url}")
    return urljoin(BASE, url)


def profile():
    home, cv = soup("index.html"), soup("cv/index.html")
    interests = [{"zh": li.contents[0].strip(), "en": li.span.text} for li in home.select(".interest-list li")]
    timeline = []
    for row in cv.select(".tl-item"):
        timeline.append({"period": row.select_one(".tl-year").text, "role": row.h3.text,
                         "institution": {"zh": row.select_one("p.zh").text,
                                         "en": row.select_one("p.zh + p").text}})
    current = next(item for item in timeline if item["period"].endswith("Present"))
    return {
        "name": "Yang An", "name_zh": "安洋", "given_name": "Yang", "family_name": "An",
        "url": BASE, "position": home.select_one(".hero-meta").contents[0].strip(),
        "position_zh": current["role"].split(" · ")[0],
        "affiliation": current["institution"]["en"].split(" · ")[0],
        "affiliation_zh": current["institution"]["zh"].split(" · ")[0],
        "bio": {lang: " ".join(p.text for p in home.select(".bio-" + lang)) for lang in ("zh", "en")},
        "profiles": {a.text: a["href"] for a in home.select(".link-row a")},
        "research_interests": interests, "education_and_employment": timeline,
        "editorial_board": [i.text for i in cv.select(".dolphin-card em")],
        "reviewer": [i.text for i in cv.select(".review-journals em")],
        "cv": {a["hreflang"]: link(a["href"]) for a in cv.select("a.cv-download-link")},
        "scholar_metrics_url": METRICS,
    }


def publications():
    notes = json.loads(read("scripts/evidence.json"))
    for card in soup("publications/index.html").select("article.pub"):
        href = card.h3.a["href"]
        slug = href.strip("/").split("/")[-1]
        detail = soup(href.lstrip("/") + "index.html")
        kind = TYPES[card.parent.h2.text.split(" / ")[-1]]
        venue, year = card.select_one(".pub-venue").text.split(" · ")
        names = card.select_one(".authors").text.replace("*", "").replace(", and ", ", ")
        title = detail.h1.get_text(strip=True)
        if title != card.h3.a.text:
            raise ValueError(f"Inconsistent title for {slug}")
        paper = {
            "id": slug, "type": kind, "title": title, "year": int(year), "venue": venue,
            "authors": AUTHORS.get(slug, names.split(", ")), "url": link(href),
            "pdf_url": link(card.select_one('a[href$=".pdf"]')["href"]),
            "graphical_abstract": link(card.select_one(".diagram")["href"]),
            "summary": {"zh": card.select_one(".findings p").text,
                        "en": card.select_one(".findings p[lang=en]").text},
        }
        for a in detail.select(".pub-actions a"):
            target = a["href"]
            if target.startswith("https://doi.org/"):
                paper["doi"] = target.split("doi.org/")[1]
                paper["publisher_url"] = target
            elif target.startswith("https://github.com/"):
                paper["code_url"] = target
            elif target.startswith("https://"):
                paper["publisher_url"] = target
        if kind == "preprint" and "arXiv." in paper.get("doi", ""):
            paper["arxiv"] = paper["doi"].split("arXiv.")[1]
        if kind == "doctoral_dissertation":
            paper["institution"] = "University of Chinese Academy of Sciences"
        paper.update(notes.pop(slug))
        yield paper
    if notes:
        raise ValueError(f"Unmatched research notes: {list(notes)}")


def projects():
    for card in soup("projects/index.html").select("main section:first-of-type article"):
        start, end = map(int, re.findall(r"\d{4}", card.select_one(".tag").text))
        item = {"start_year": start, "end_year": end, "source": BASE + "projects/"}
        for col in card.select(".proj-col"):
            lang = "en" if "en" in col["class"] else "zh"
            item[lang] = {"title": col.h3.text}
            for row in col.select("dl div"):
                field = {"角色": "role", "项目": "program", "委托方": "client", "经费": "funding"}
                key = field[row.dt.text] if lang == "zh" else row.dt.text.lower()
                item[lang][key] = row.dd.text
        yield item


def software():
    for card in soup("github/index.html").select("article.tool-card"):
        repo = card.h3.a["href"]
        yield {"name": card.h3.a.text.split(" — ")[0], "repository": repo,
               "languages": LANGUAGES[repo.rsplit("/", 1)[1]],
               "description": {lang: card.select_one(".tool-card__" + lang).text for lang in ("zh", "en")},
               "screenshots": [link(a["href"]) for a in card.select(".tool-card__media a")]}


def citation_tags(paper):
    tags = [("title", paper["title"])]
    tags += [("author", author) for author in paper["authors"]]
    tags += [("publication_date", str(paper["year"])), ("pdf_url", paper["pdf_url"])]
    if "doi" in paper:
        tags.append(("doi", paper["doi"]))
    if paper["type"] == "journal_article":
        tags.append(("journal_title", paper["venue"]))
    elif paper["type"] == "conference_paper":
        tags.append(("conference_title", paper["venue"]))
    elif paper["type"] == "doctoral_dissertation":
        tags.append(("dissertation_institution", paper["institution"]))
    return [f'<meta name="citation_{key}" content="{escape(value)}" />' for key, value in tags]


def article(paper):
    authors = [{"@type": "Person", "name": name, **({"@id": PERSON} if name == "Yang An" else {})}
               for name in paper["authors"]]
    result = {"@type": "ScholarlyArticle", "@id": paper["url"] + "#work",
              "url": paper["url"], "headline": paper["title"], "name": paper["title"],
              "author": authors, "datePublished": str(paper["year"]),
              "genre": paper["type"].replace("_", " "), "image": paper["graphical_abstract"],
              "description": paper["summary"]["en"], "keywords": paper["research_topics"],
              "encoding": {"@type": "MediaObject", "encodingFormat": "application/pdf",
                           "contentUrl": paper["pdf_url"]}}
    if "doi" in paper:
        result["identifier"] = {"@type": "PropertyValue", "propertyID": "DOI", "value": paper["doi"]}
    if "publisher_url" in paper:
        result["sameAs"] = paper["publisher_url"]
    if paper["type"] == "preprint":
        result["creativeWorkStatus"] = "Preprint"
    elif paper["type"] == "journal_article":
        result["isPartOf"] = {"@type": "Periodical", "name": paper["venue"]}
    elif paper["type"] == "conference_paper":
        result["isPartOf"] = {"@type": "CreativeWork", "name": paper["venue"]}
    else:
        result.update({"@type": "Thesis", "inSupportOf": "Ph.D.", "inLanguage": "zh-CN"})
    return result


def annotate(html, url, data, schema, tags=()):
    # Keep authored markup, including whitespace and inline scripts, byte-for-byte.
    ld = json.dumps({"@context": "https://schema.org", **schema}, ensure_ascii=False).replace("<", "\\u003c")
    block = "\n  ".join([
        "<!-- research metadata -->",
        f'<link rel="canonical" href="{url}" />',
        f'<link rel="describedby" type="text/plain" href="{BASE}llms.txt" />',
        f'<link rel="describedby" type="application/json" href="{BASE}data/{data}.json" />',
        f'<link rel="index" href="{BASE}agent/" title="Research index" />',
        *tags, f'<script type="application/ld+json">{ld}</script>',
        "<!-- /research metadata -->",
    ])
    html = re.sub(r"  <!-- research metadata -->.*?<!-- /research metadata -->\n", "", html, flags=re.S)
    return html.replace("</head>", "  " + block + "\n</head>", 1)


def metadata(person, papers, grants, tools):
    identity = {"@type": "Person", "@id": PERSON, "name": person["name"],
                "givenName": person["given_name"], "familyName": person["family_name"],
                "alternateName": [person["name_zh"], "Y. An"], "url": BASE,
                "sameAs": list(person["profiles"].values()), "jobTitle": person["position"],
                "worksFor": {"@type": "Organization", "name": person["affiliation"]},
                "knowsAbout": [t["en"] for t in person["research_interests"]]}
    html = dict(pages())
    for path, pattern in [("index.html", r"(?<=<strong>)\d+(?=</strong><span>Publications</span>)"),
                          ("publications/index.html", r"(?<=<strong>)\d+(?=</strong> Publications)")]:
        html[path], count = re.subn(pattern, str(len(papers)), html[path])
        if count != 1:
            raise ValueError(f"{path}: missing publication count")
    html["index.html"] = annotate(html["index.html"], BASE, "profile",
                                  {"@type": "ProfilePage", "mainEntity": identity})
    html["cv/index.html"] = annotate(read("cv/index.html"), BASE + "cv/", "profile",
                                     {"@type": "WebPage", "about": identity})
    works = []
    for p in papers:
        article_data = article(p)
        key = f'publication/{p["id"]}/index.html'
        html[key] = annotate(read(key), p["url"], "publications", article_data, citation_tags(p))
        works.append({"@type": article_data["@type"], "@id": article_data["@id"],
                      "name": p["title"], "url": p["url"]})
    research = [{"@type": "ResearchProject", "name": g["en"]["title"],
                 "alternateName": g["zh"]["title"], "description": g["en"]["program"],
                 "member": {"@type": "OrganizationRole", "roleName": g["en"]["role"],
                            "startDate": str(g["start_year"]), "endDate": str(g["end_year"]),
                            "member": {"@type": "Person", "@id": PERSON, "name": person["name"]}}}
                for g in grants]
    software_items = [{"@type": "SoftwareSourceCode", "name": s["name"],
                       "codeRepository": s["repository"], "programmingLanguage": s["languages"],
                       "description": s["description"]["en"], "image": s["screenshots"],
                       "author": {"@type": "Person", "@id": PERSON, "name": person["name"]}}
                      for s in tools]
    for folder, data, items in [("publications", "publications", works), ("projects", "projects", research),
                                ("github", "software", software_items)]:
        path = folder + "/index.html"
        html[path] = annotate(html.get(path) or read(path), BASE + folder + "/", data,
                              {"@type": "ItemList", "numberOfItems": len(items), "itemListElement": items})
    return html


def llms(person, papers):
    lines = ["# Yang An (安洋)", "", f'> {person["position"]} at the {person["affiliation"]}. '
             'Research on autonomous sailboats, marine robotics and navigation.', "",
             f'ORCID [{person["profiles"]["ORCID"].rsplit("/", 1)[1]}]({person["profiles"]["ORCID"]}). '
             'An is the family name. Publication years follow the citation, not the URL slug.', "",
             "## Research records", "",
             f"- [Research index]({BASE}agent/): Evidence, limitations and PDF page links.",
             f"- [Profile]({BASE}data/profile.json): Identity, education, employment and bilingual CV links.",
             f"- [Publications]({BASE}data/publications.json): Bilingual summaries, methods, results and validation types. "
             "Evidence pages count from the first PDF page. Reviews synthesise previous work.",
             f"- [Projects]({BASE}data/projects.json): Roles and scheduled years. A date range alone does not establish completion.",
             f"- [Software]({BASE}data/software.json): GitHub repositories and screenshots.",
             f"- [Scholar metrics]({METRICS}): Profile totals as of the updated date. The profile and site catalogues can differ.",
             "", "## Publications", ""]
    lines += [f'- [{p["title"]}]({p["url"]}): {p["year"]}, {p["type"].replace("_", " ")}.' for p in papers]
    lines += ["", "## Optional", "", f"- [Home]({BASE})", f"- [CV]({BASE}cv/)",
              f"- [Projects and competitions]({BASE}projects/)", f"- [Lab]({BASE}github/)"]
    return "\n".join(lines) + "\n"


def build():
    person = profile()
    papers, grants, tools = list(publications()), list(projects()), list(software())
    records = dict(profile=person, publications=papers, projects=grants, software=tools)
    out = metadata(person, papers, grants, tools)
    urls = [BASE + path.removesuffix("index.html") for path in [*out, "agent/index.html"]]
    out["sitemap.xml"] = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                         + "".join(f'  <url><loc>{escape(url)}</loc></url>\n' for url in urls) + '</urlset>\n')
    out["robots.txt"] = f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n"
    out["llms.txt"] = llms(person, papers)
    for name, value in records.items():
        out[f"data/{name}.json"] = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    env = Environment(autoescape=True, undefined=StrictUndefined, keep_trailing_newline=True,
                      trim_blocks=True, lstrip_blocks=True)
    template = env.from_string(read("scripts/agent.html.j2"))
    out["agent/index.html"] = template.render(base=BASE, **records)
    return out


if __name__ == "__main__":
    changed = []
    for path, content in build().items():
        target = ROOT / path
        if not target.exists() or read(path) != content:
            changed.append(path)
            if "--check" not in sys.argv:
                target.parent.mkdir(exist_ok=True)
                target.write_text(content, encoding="utf-8", newline="\n")
    if changed and "--check" in sys.argv:
        sys.exit("Rebuild required: " + ", ".join(changed))
    print(f"{len(changed)} files updated")
