"""Build the portable HTML edition and the GitHub index using Python 3 and Pandoc."""

import posixpath
import re
import subprocess
from html import escape
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
REVIEWED = "6 December 2026"
SECTIONS = ("curriculum", "assessment", "relationships", "inclusion", "professional", "school")
FIELDS = ("Cue", "Source type", "What it says", "In practice", "What to check", "Interview question", "Spoken answer")
GUIDES = (
    ("junior-cycle", "Junior Cycle", "Framework, all subjects and short courses, Maths outcomes, CBAs, reporting, inclusion and past papers."),
    ("laos", "Looking at Our School (LAOS)", "Eight domains, 32 standards, examples of classroom evidence and the current arrangements for school self-evaluation."),
    ("national-policy", "National policy and curriculum", "Transition Year, Senior Cycle, DEIS, inclusion, behaviour, safeguarding, data protection, coding and professional practice."),
    ("schools/st-caimins", "St Caimin’s Community School, Shannon", "The school’s ratified policy register, improvement plan, educational supports and TY programme."),
)
SHORTLIST = (
    ("transition-year", "Transition Year"),
    ("junior-cycle", "Junior Cycle reform"),
    ("behaviour", "Code of Behaviour"),
    ("deis", "DEIS"),
    ("safeguarding", "Child protection"),
    ("st-caimins-behaviour", "St Caimin’s"),
)


def read_section(slug):
    source = (ROOT / "topics" / f"{slug}.md").read_text(encoding="utf-8").strip()
    heading, *blocks = re.split(r'^<a name="([a-z0-9-]+)"></a>\s*\n', source, flags=re.MULTILINE)
    if not heading.startswith("# ") or not blocks or len(blocks) % 2:
        raise ValueError(f"Missing section title or topic anchor in {slug}")
    topics = []
    for anchor, body in zip(blocks[::2], blocks[1::2]):
        parts = [part.strip() for part in body.strip().split("\n\n") if part.strip()]
        by_field = {}
        if not parts[0].startswith("## "):
            raise ValueError(f"Missing title in {slug}/{anchor}")
        for field in FIELDS:
            prefix = f"**{field}** "
            values = [p[len(prefix):] for p in parts if p.startswith(prefix)]
            if len(values) != 1 or not values[0]:
                raise ValueError(f"Expected one '{field}' in {slug}/{anchor}")
            by_field[field] = values[0]
        links = []
        for line in "\n".join(parts[parts.index("**Sources**") + 1:]).splitlines():
            match = re.fullmatch(r"- \[([^\]]+)\]\((.+)\)", line)
            if not match or urlsplit(match[2]).scheme != "https":
                raise ValueError(f"Invalid source in {slug}/{anchor}: {line}")
            links.append(match.groups())
        if not links:
            raise ValueError(f"Missing sources for {slug}/{anchor}")
        topics.append(dict(id=anchor, title=parts[0][3:], sources=links, **by_field))
    return heading.strip()[2:], topics


def topic_html(topic):
    anchor = topic["id"]
    title = escape(topic["title"])
    question = escape(topic["Interview question"])
    cue = escape(topic["Cue"])
    facts = "\n".join(
        f'<div><h4>{label}</h4><p>{escape(topic[label])}</p></div>'
        for label in ("What it says", "In practice", "What to check")
    )
    links = "\n".join(
        f'<li><a href="{escape(url, quote=True)}">{escape(label)}</a></li>'
        for label, url in topic["sources"]
    )
    return f'''<details class="topic" id="{anchor}">
<summary><span class="summary-copy"><span class="topic-title">{title}</span><span class="topic-question">{question}</span></span><span class="cue">{cue}</span><span class="chevron" aria-hidden="true"></span></summary>
<div class="detail-body">
<div class="type-row"><span>{escape(topic["Source type"])}</span><a href="#{anchor}" aria-label="Direct link to {title}">Topic link</a></div>
<div class="analysis">{facts}</div>
<div class="spoken"><h4>Interview answer</h4><p class="question-repeat">{question}</p><p>{escape(topic["Spoken answer"])}</p></div>
<div class="sources"><h4>Sources and reading</h4><ul>{links}</ul></div>
</div></details>'''


def reference_html(folder, title, description, by_id):
    """Render a guide and keep its local links usable in a single downloaded file."""
    guide_id = "ref-" + folder.split("/")[-1]
    source = (ROOT / folder / "README.md").read_text(encoding="utf-8")
    _, body = source.split("\n", 1)
    html = subprocess.run(
        ["pandoc", "--from=gfm", "--to=html5", "--wrap=none", "--shift-heading-level-by=1"],
        input=body, capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    html = re.sub(r' id="([^"]+)"', lambda m: f' id="{guide_id}--{m[1]}"', html)
    guide_paths = {f"{path}/README.md": "ref-" + path.split("/")[-1] for path, _, _ in GUIDES}

    def resolve_link(match):
        href = match[1]
        target = urlsplit(href)
        if target.scheme or target.netloc:
            return match[0]
        if not target.path:
            return f'href="#{guide_id}--{target.fragment}"'
        path = posixpath.normpath(posixpath.join(folder, target.path))
        if path == "README.md":
            dest = "top"
        elif path in guide_paths:
            dest = guide_paths[path] + ("--" + target.fragment if target.fragment else "")
        elif target.fragment in by_id and path == "topics/" + by_id[target.fragment][0] + ".md":
            dest = target.fragment
        else:
            raise ValueError(f"Unknown link {href} in {folder}")
        return f'href="#{dest}"'

    html = re.sub(r'href="([^"]+)"', resolve_link, html)
    return f'''<details class="reference" id="{guide_id}"><summary><span><strong>{escape(title)}</strong>
<span class="reference-description">{escape(description)}</span></span><span class="chevron" aria-hidden="true"></span></summary>
<div class="reference-body">{html}</div></details>'''


def main():
    sections = {slug: read_section(slug) for slug in SECTIONS}
    by_id = {}
    domains, options = [], []
    readme = [
        "# Well Connected · Policy & Practice",
        "A guide to Irish post-primary education from Well Connected. Follow a national policy into the classroom, look up what an individual school has published, or practise a short answer for a teaching interview.",
        "## Reference guides",
        "| Collection | What you will find |\n| --- | --- |\n" + "\n".join(
            f"| [{title}]({folder}/README.md) | {description} |" for folder, title, description in GUIDES
        ),
        f"Reviewed {REVIEWED}. Links go to the publisher. Classroom and interview examples illustrate how a teacher could use the material.",
        "## Start with an interview question",
    ]
    for slug, (title, topics) in sections.items():
        for t in topics:
            if t["id"] in by_id:
                raise ValueError(f"Duplicate topic ID: {t['id']}")
            by_id[t["id"]] = (slug, t)
        cards = "\n".join(topic_html(t) for t in topics)
        domains.append(f'<section class="domain" data-domain="{slug}" aria-labelledby="heading-{slug}"><div class="domain-header"><h2 id="heading-{slug}">{escape(title)}</h2><span class="domain-count">{len(topics)} topics</span></div>{cards}</section>')
        options.append(f'<option value="{slug}">{escape(title)}</option>')
    starts = []
    featured = []
    for anchor, label in SHORTLIST:
        slug, t = by_id[anchor]
        starts.append(f'<a href="#{anchor}">{escape(label)}</a>')
        featured.append(f"- [{t['Interview question']}](topics/{slug}.md#{anchor})")
    readme.append("\n".join(featured))
    readme.extend(["## Topic index", "| Domain | Topics |\n| --- | --- |\n" + "\n".join(
        f"| [{title}](topics/{slug}.md) | " + " · ".join(f"[{t['title']}](topics/{slug}.md#{t['id']})" for t in topics) + " |" for slug, (title, topics) in sections.items()
    )])
    readme.extend([
        "## Reading and rehearsal",
        "[Open the teaching reference document board](https://ronandownes.github.io/policy/). The board is maintained separately in index.html and references.html.",
        "The guides and questions open directly on GitHub. [Download the searchable edition](https://github.com/ronandownes/policy/raw/refs/heads/main/guide.html) and open it in a browser to read the guides, search the practice questions and print. The [Well Connected homepage](https://ronandownes.github.io/) has the books, apps and curriculum notes.",
        "## Updating the guide",
        "Edit a collection’s README or a question in [topics](topics/). Keep existing anchors for saved links. To add a collection, register it in [build.py](build.py). With Python 3 and Pandoc installed, run `python build.py` to rebuild this GitHub README and the printable guide (guide.html). Update the review date when you check the sources.",
    ])
    template = (ROOT / "layout.html").read_text(encoding="utf-8")
    for token, value in {"REVIEW_DATE": REVIEWED, "OPTIONS": "\n".join(options), "STARTS": "\n".join(starts),
                         "TOTAL": str(len(by_id)), "SECTIONS": "\n".join(domains),
                         "GUIDES": "\n".join(reference_html(*guide, by_id) for guide in GUIDES)}.items():
        placeholder = f"<!-- {token} -->"
        if placeholder not in template:
            raise ValueError(f"Missing template token: {token}")
        template = template.replace(placeholder, value)
    (ROOT / "guide.html").write_text(template, encoding="utf-8")
    (ROOT / "README.md").write_text("\n\n".join(readme) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
