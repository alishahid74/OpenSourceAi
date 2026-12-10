"""Write one page per hand-picked entry to site/models/<slug>.html.

The text is plain English HTML so search engines can read it; site/model.js adds the
"will it run on my computer?" check and translates the labels. build_site.py calls write_pages()
and then fills the shared header, footer and sharing tags like on every other page.
"""

import html
import json
import re

# Same memory rule as memNeed() in site/app.js: chat-style models run 4-bit (~0.6 bytes per parameter).
QUANT_CATS = {"llm", "code-llm", "vision-language", "research", "security"}
# Entries the site can already run in the browser: (page, #section or ?query, i18n key of the button).
IN_BROWSER = {
    "Whisper": ("try.html", "#sttTitle", "model.try"),
    "OPUS-MT": ("try.html", "#trTitle", "model.try"),
    "Qwen": ("chat.html", "?model=qwen", "model.chat"),
    "Llama 3": ("chat.html", "?model=llama", "model.chat"),
    "SmolLM": ("chat.html", "?model=smol", "model.chat"),
}
LICENSE = {"permissive": "Free for any use", "copyleft": "Free, share changes", "restricted-open-weight": "Open, with conditions",
           "non-commercial": "Non-commercial only", "custom": "Other license"}
BUSINESS = {"permissive": "Allowed", "copyleft": "Allowed, share changes", "restricted-open-weight": "Allowed, with conditions",
            "non-commercial": "Not allowed", "custom": "Check the license"}
CAUTION = {
    "non-commercial": "This license allows personal and research use only, not business use.",
    "restricted-open-weight": "Free to use, but the license has conditions. Read it before using this in a product.",
    "custom": "This project uses its own license. Read it before using this in a product.",
    "copyleft": "If you change this and share it, or run it as a service, you must share your changes under the same license.",
}
HARDWARE = {"cpu": ("Any computer", "Even old laptops, Raspberry Pi"), "laptop": ("Modern laptop", "8–16 GB of memory"),
            "gpu": ("Gaming GPU", "Consumer graphics card"), "datacenter": ("Server / cloud", "Multiple big GPUs")}
GITHUB_STEPS = ["Read the project's setup guide: {url}#readme", "Or download the code with Git:"]
HF_STEP = "Open the model page and click \"Use this model\" for ready-made code and apps: {url}"
OPEN_STEP = "Open the project page and follow its instructions: {url}"


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def esc(s):
    return html.escape(str(s or ""), quote=True)


def mem_gb(e):
    if not e.get("params"):
        return None
    quant = e.get("library") == "gguf" or "gguf" in e["name"].lower() or e["category"] in QUANT_CATS
    return e["params"] * (0.6 if quant else 2) / 1e9 + (1 if quant else 0.5)


def size_text(gb):
    return "under 1 GB" if gb < 1 else f"about {gb:.1f} GB".replace(".0 GB", " GB") if gb < 10 else f"about {gb:.0f} GB"


def params_text(n):
    for div, word in ((1e12, "trillion"), (1e9, "billion"), (1e6, "million")):
        if n >= div:
            return f"{n / div:.1f}".rstrip("0").rstrip(".") + f" {word} parameters"
    return f"{n:,} parameters"


def hf_model(url):
    """The Hugging Face model id when the link is to one model (not an organisation or dataset)."""
    m = re.match(r"^https://huggingface\.co/([^/]+/[^/]+)$", url)
    return m.group(1) if m and not url.startswith("https://huggingface.co/datasets/") else None


def steps_for(e):
    """Hand-written steps, or the same generic ones the finder shows (autoHowto in site/app.js, for hand-picked links)."""
    if e.get("howto"):
        return e["howto"]
    if "github.com/" in e["url"]:
        steps = [{"t": GITHUB_STEPS[0].format(url=e["url"])}, {"t": GITHUB_STEPS[1]}, {"cmd": f"git clone {e['url']}.git"}]
        if e.get("language"):
            steps.append({"t": f"It's written mainly in {e['language']}, so you'll need that installed."})
        return steps
    if "huggingface.co/" in e["url"]:
        return [{"t": HF_STEP.format(url=e["url"])}]
    return [{"t": OPEN_STEP.format(url=e["url"])}]


def linkify(text):
    return re.sub(r"https?://[^\s)]+[^\s).,]", lambda m: f'<a href="{m.group(0)}" target="_blank" rel="noopener">{m.group(0)}</a>', esc(text))


def step_html(s):
    if "t" in s:
        return f"<li><p dir=\"auto\">{linkify(s['t'])}</p></li>"
    code = s.get("cmd") or s.get("code")
    return (f'<li><div class="codebox" dir="ltr"><pre><code>{esc(code)}</code></pre>'
            f'<button class="ghost copy" data-copy data-i18n="copy">Copy</button></div></li>')


def similar(e, curated):
    """Up to four other hand-picked entries from the same category, most popular first."""
    pool = [o for o in curated if o is not e and (o["category"] == e["category"] or e["category"] in o.get("also_in", []))]
    pool.sort(key=lambda o: -((o.get("stars") or 0) * 50 + (o.get("downloads") or 0) + (o.get("likes") or 0) * 1000))
    return pool[:4]


def page(e, curated, site_url):
    s = slug(e["name"])
    lic = e.get("license_type") if e.get("license_type") in LICENSE else "custom"
    gb = mem_gb(e)
    hw = HARDWARE.get(e.get("hardware"))
    title = f"{e['name']}: will it run on my computer? License and setup · OpenSourceAi"
    need = f" Needs {size_text(gb)} of memory." if gb else f" {hw[0]}: {hw[1]}." if hw else ""
    desc = f"{e.get('description', '').rstrip('.')}. By {e['org']}. {LICENSE[lic]} ({e['license']}).{need} Step-by-step setup."

    facts = [("model.license", "License", f"<bdi>{esc(e['license'])}</bdi>"),
             ("model.business", "Business use", f'<span data-i18n="model.biz.{lic}">{BUSINESS[lic]}</span>')]
    if e.get("params"):
        facts.append(("model.size", "Size", f'<span data-params="{e["params"]}">{params_text(e["params"])}</span>'))
    if gb:
        facts.append(("model.memory", "Memory needed", f'<span data-gb="{gb:.2f}">{size_text(gb).capitalize()}</span>'))
    if e.get("country"):
        facts.append(("model.country", "Made in", esc(e["country"])))
    if e.get("tasks"):
        facts.append(("model.tasks", "Good for", esc(", ".join(t.replace("-", " ") for t in e["tasks"][:4]))))
    facts_html = "".join(f'<div class="fact"><span class="fact-label" data-i18n="{k}">{label}</span><span class="fact-value" dir="auto">{v}</span></div>'
                         for k, label, v in facts)

    actions = []
    if e["name"] in IN_BROWSER:
        target, extra, key = IN_BROWSER[e["name"]]
        label = "Try it in your browser" if key == "model.try" else "Chat with it now"
        hash_attr = f' data-hash="{extra}"' if extra.startswith("#") else ""
        href = target + (extra if extra.startswith("?") else "")
        # chat.html takes ?model=, so it can't use data-page (which rewrites the query); model.js adds the language instead.
        attrs = f'data-page="{target}"{hash_attr}' if hash_attr else 'data-lang-link'
        actions.append(f'<a class="btn primary" href="{href}{extra if hash_attr else ""}" {attrs} data-i18n="{key}">{label}</a>')
    model_id = hf_model(e["url"])
    if model_id:
        actions.append(f'<a class="btn ghost" href="tree.html#m={esc(model_id)}" data-page="tree.html" data-hash="#m={esc(model_id)}" data-i18n="model.tree">See its family tree</a>')
    actions.append(f'<a class="btn ghost" href="{esc(e["url"])}" target="_blank" rel="noopener"><span data-i18n="model.project">Project page</span> ↗</a>')

    cautions = [CAUTION[lic]] if lic in CAUTION else []
    caution_keys = [f"caution.{lic}"] if lic in CAUTION else []
    if e["category"] == "security":
        cautions.append("Only test systems you own or have written permission to test. Attacking other people's systems is illegal in most countries.")
        caution_keys.append("caution.security")
    cautions_html = "".join(f'<p class="caution" data-i18n="{k}">{esc(c)}</p>' for k, c in zip(caution_keys, cautions))

    sims = similar(e, curated)
    sims_html = "".join(
        f'<a class="home-card" href="models/{slug(o["name"])}.html" data-page="models/{slug(o["name"])}.html">'
        f'<b>{esc(o["name"])}</b><span dir="auto">{esc(o.get("description", ""))}</span></a>' for o in sims)

    if gb:
        fit_html = (f'<section class="fit-box" id="fitBox" aria-live="polite"><p class="fit-verdict" id="fitVerdict">'
                    f'<span data-i18n="model.needs">Needs</span> {size_text(gb)}</p>'
                    f'<p class="fit-detail" id="fitDetail"></p></section>')
    elif hw:
        fit_html = (f'<section class="fit-box"><p class="fit-verdict"><span data-i18n="hw.{e["hardware"]}">{hw[0]}</span></p>'
                    f'<p class="fit-detail" data-i18n="hw.{e["hardware"]}.help">{hw[1]}</p></section>')
    else:
        fit_html = ""

    data = {"params": e.get("params"), "category": e["category"], "library": e.get("library"), "name": e["name"]}
    ld = {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": e["name"],
          "description": e.get("description", ""), "url": f"{site_url}models/{s}.html", "sameAs": e["url"],
          "license": e["license"], "applicationCategory": "DeveloperApplication", "operatingSystem": "Windows, macOS, Linux",
          "author": {"@type": "Organization", "name": e["org"]}, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}}

    return s, f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <base href="../">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700&display=swap">
  <link rel="stylesheet" href="style.css">
  <!-- site-meta -->
  <!-- /site-meta -->
  <script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
  <a class="skip" href="models/{s}.html#main" data-i18n="skip">Skip to content</a>
  <!-- site-header -->
  <!-- /site-header -->
  <main id="main" class="wrap model-page">
    <nav class="crumbs" data-i18n-aria="model.crumbs" aria-label="You are here">
      <a href="index.html" data-page="index.html" data-i18n="nav.find">Find AI</a> ›
      <a href="index.html#cat={esc(e['category'])}" data-page="index.html" data-hash="#cat={esc(e['category'])}" data-i18n="cat.{esc(e['category'])}">{esc(e['category'])}</a> ›
      <span>{esc(e['name'])}</span>
    </nav>
    <header class="model-head">
      <span class="model-mark" aria-hidden="true">{esc(e['name'][0].upper())}</span>
      <div>
        <h1>{esc(e['name'])}</h1>
        <p class="org" dir="auto">{esc(e['org'])}{' · ' + esc(e['country']) if e.get('country') else ''}</p>
        <p class="tags">
          <span class="tag lic-{lic}" title="{esc(e['license'])}" data-i18n="lic.{lic}">{LICENSE[lic]}</span>
          <span class="tag" data-i18n="cat.{esc(e['category'])}">{esc(e['category'])}</span>
          <span class="tag pick" data-i18n="card.pickTitle">Hand-picked</span>
        </p>
      </div>
    </header>
    <p class="model-desc" dir="auto">{esc(e.get('description', ''))}</p>
    {fit_html}
    <div class="model-facts">{facts_html}</div>
    <p class="model-actions">{''.join(actions)}</p>
    <section aria-labelledby="howtoTitle">
      <h2 id="howtoTitle" class="section-title" data-i18n="model.howto">How to use it</h2>
      <p class="howto-meta" id="englishNote" hidden data-i18n="howto.english">These steps are written in English.</p>
      <ol class="model-steps">{''.join(step_html(x) for x in steps_for(e))}</ol>
      {cautions_html}
    </section>
    {f'<section aria-labelledby="similarTitle"><h2 id="similarTitle" class="section-title" data-i18n="model.similar">Similar projects</h2><div class="home-cards">{sims_html}</div></section>' if sims else ''}
  </main>
  <!-- site-footer -->
  <!-- /site-footer -->
  <script type="application/json" id="modelData">{json.dumps(data, ensure_ascii=False)}</script>
  <script src="i18n.js"></script>
  <script src="model.js"></script>
</body>
</html>
"""


def write_pages(items, root, site_url):
    """Write a page for every hand-picked entry, remove pages of entries that are gone, and return their file names."""
    curated = [e for e in items if e.get("source") == "curated"]
    folder = root / "site" / "models"
    folder.mkdir(exist_ok=True)
    names = []
    for e in curated:
        s, text = page(e, curated, site_url)
        assert f"{s}.html" not in names, f"two entries share the page name {s}"
        (folder / f"{s}.html").write_text(text, encoding="utf-8")
        names.append(f"{s}.html")
    for old in folder.glob("*.html"):
        if old.name not in names:
            old.unlink()
    return [f"models/{n}" for n in names]
