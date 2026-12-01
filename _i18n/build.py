"""Builds the translated pages (ar/, hi/, fr/) from the English pages plus the translation files in _i18n/<lang>/*.json.
  python3 _i18n/build.py prep                -> one-time/idempotent: language menu, hreflang and og:locale tags in the English pages
  python3 _i18n/build.py extract <lang>      -> writes _i18n/todo/<lang>/<page>.json with every English string that has no translation yet
  python3 _i18n/build.py build [lang ...]    -> writes <lang>/*.html (default: all languages); untranslated strings stay English and are listed in _i18n/missing.json
Run from the repo root. English pages are the source of truth: change the English, run prep (if the head changed), run extract, translate what is new, run build."""
import copy, glob, json, os, re, sys
from bs4 import BeautifulSoup, NavigableString, Comment

BASE = "https://getnannypal.app/"
PAGES = sorted(glob.glob("*.html"))
BLOCK = {"address","article","aside","blockquote","details","div","dl","dt","dd","fieldset","figure","figcaption","footer",
         "form","h1","h2","h3","h4","h5","h6","header","hr","li","main","nav","ol","p","section","table","thead","tbody","tr",
         "td","th","ul","summary"}
SKIP_TAGS = {"script","style","svg","head","noscript"}
CONTAINER_CLASSES = {"lang-grid"}          # recurse into children (each chip is its own string)
LATIN = re.compile(r"[A-Za-z]")

def norm(h): return re.sub(r"\s+", " ", h).strip()

def inner(el): return norm("".join(str(c) for c in el.contents))

def has_block(el):
    return any(getattr(d, "name", None) in BLOCK for d in el.descendants)

def seg_elements(soup):
    out = []
    def walk(el):
        for ch in list(el.children):
            if isinstance(ch, (Comment,)) or isinstance(ch, NavigableString): continue
            if ch.name in SKIP_TAGS: continue
            if "lang-menu" in (ch.get("class") or []): continue
            cls = set(ch.get("class") or [])
            txt = ch.get_text(" ", strip=True)
            if not txt: continue
            if ch.name in ("nav", "form") or (cls & CONTAINER_CLASSES) or has_block(ch):
                walk(ch)
            else:
                in_chips = "lang-grid" in (ch.parent.get("class") or [])
                if in_chips or LATIN.search(re.sub(r"<[^>]+>", "", inner(ch))): out.append(ch)
    walk(soup.body)
    return out

ATTRS = ["alt", "aria-label", "placeholder", "title"]
META_KEYS = [("name","description"),("property","og:title"),("property","og:description"),("property","og:image:alt"),
             ("name","twitter:title"),("name","twitter:description")]
LD_KEYS = {"name","text","description","headline","alternativeHeadline"}

def attr_targets(soup):
    out = []
    for el in soup.body.find_all(True):
        if el.name in SKIP_TAGS: continue
        for a in ATTRS:
            v = el.get(a)
            if v and LATIN.search(v) and "@" not in v: out.append((el, a, v.strip()))
            elif v and "@" in v and LATIN.search(re.sub(r"\S+@\S+", "", v)): out.append((el, a, v.strip()))
    for k, val in META_KEYS:
        m = soup.find("meta", attrs={k: val})
        if m and m.get("content"): out.append((m, "content", m["content"].strip()))
    if soup.title and soup.title.string: out.append((soup.title, None, soup.title.string.strip()))
    return out

def ld_strings(obj, acc, key=None):
    if isinstance(obj, dict):
        for k, v in obj.items(): ld_strings(v, acc, k)
    elif isinstance(obj, list):
        for v in obj: ld_strings(v, acc, key)
    elif isinstance(obj, str) and key in LD_KEYS and obj != "NannyPal" and LATIN.search(obj) and obj not in ("Home", "Guides"):
        acc.append(obj)

def fr_typo(h):
    """French typography: no-break space before : ; ! ? and inside guillemets."""
    h = re.sub(r" ([;!?])", "\u202f\\1", h)
    h = re.sub(r" :", "\u00a0:", h)
    h = h.replace("« ", "«\u00a0").replace(" »", "\u00a0»")
    return h

def load_tr(lang):
    tr = {}
    for f in sorted(glob.glob("_i18n/%s/*.json" % lang)):
        tr.update(json.load(open(f, encoding="utf-8")))
    out = {norm(k): v for k, v in tr.items()}
    if lang == "fr": out = {k: fr_typo(v) for k, v in out.items()}
    return out

def all_keys(soup):
    keys = [inner(e) for e in seg_elements(soup)]
    keys += [v for _, _, v in attr_targets(soup)]
    for s in soup.find_all("script", type="application/ld+json"):
        ld_strings(json.loads(s.string), keys)
    return keys

def extract(lang):
    tr = load_tr(lang); d = "_i18n/todo/" + lang; os.makedirs(d, exist_ok=True)
    per = {}
    for p in PAGES:
        soup = BeautifulSoup(open(p, encoding="utf-8").read(), "html.parser")
        per[p] = [k for k in dict.fromkeys(all_keys(soup)) if norm(k) not in tr]
    count = {}
    for ks in per.values():
        for k in ks: count[k] = count.get(k, 0) + 1
    shared = {k: "" for k, c in count.items() if c > 1}
    json.dump(shared, open(d + "/_shared.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("shared:", len(shared))
    for p, ks in per.items():
        own = {k: "" for k in ks if count[k] == 1}
        json.dump(own, open("%s/%s.json" % (d, p[:-5]), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(p, len(own), "strings,", sum(len(k) for k in own), "chars")

# ---------- languages ----------
GLOBE_SVG = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
             'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/>'
             '<path d="M3 12h18M12 3c2.6 2.7 3.9 5.7 3.9 9s-1.3 6.3-3.9 9c-2.6-2.7-3.9-5.7-3.9-9S9.4 5.7 12 3z"/></svg>')
LANGS = {
 "en": {"name": "English",  "locale": "en_US", "dir": "ltr", "folder": ""},
 "ar": {"name": "العربية",  "locale": "ar_AR", "dir": "rtl", "folder": "ar/"},
 "hi": {"name": "हिन्दी",     "locale": "hi_IN", "dir": "ltr", "folder": "hi/"},
 "fr": {"name": "Français", "locale": "fr_FR", "dir": "ltr", "folder": "fr/"},
}
TARGETS = [l for l in LANGS if l != "en"]

def page_url(lang, name):
    f = LANGS[lang]["folder"]
    return BASE + f if name == "index.html" else BASE + f + name

def rel_href(cur, target, name):
    return ("" if cur == "en" else "../") + LANGS[target]["folder"] + name

def menu_html(cur, name):
    links = "".join('<a href="%s" hreflang="%s" lang="%s"%s>%s</a>' % (rel_href(cur, t, name), t, t,
                    ' aria-current="true"' if t == cur else "", LANGS[t]["name"]) for t in LANGS)
    return ('<details class="lang-menu"><summary aria-label="Language">%s<span lang="%s">%s</span></summary>'
            '<div class="lang-list">%s</div></details>') % (GLOBE_SVG, cur, LANGS[cur]["name"], links)

def head_links(cur, name):
    alts = "".join('\n<link rel="alternate" hreflang="%s" href="%s">' % (l, page_url(l, name)) for l in LANGS)
    alts += '\n<link rel="alternate" hreflang="x-default" href="%s">' % page_url("en", name)
    return alts

def head_og(cur):
    return '\n<meta property="og:locale" content="%s">' % LANGS[cur]["locale"] + "".join(
        '\n<meta property="og:locale:alternate" content="%s">' % LANGS[l]["locale"] for l in LANGS if l != cur)

MENU_CSS = """.nav details.lang-menu { position: relative; border: 0; padding: 0; max-width: none; }
.lang-menu summary { list-style: none; cursor: pointer; display: inline-flex; justify-content: flex-start; align-items: center; gap: 6px; border: 1px solid var(--line); border-radius: 999px; padding: 5px 12px; font-family: var(--font-body); font-weight: 400; font-size: 0.9rem; color: var(--ink); user-select: none; }
.lang-menu summary::-webkit-details-marker { display: none; }
.lang-menu summary::after, .lang-menu[open] summary::after { content: ""; flex: none; width: 6px; height: 6px; border-inline-end: 1.5px solid currentColor; border-bottom: 1.5px solid currentColor; transform: rotate(45deg) translateY(-2px); margin-inline-start: 2px; color: inherit; font-size: 0; }
.lang-menu summary:hover, .lang-menu[open] summary { border-color: var(--lav); }
.lang-list { position: absolute; inset-inline-end: 0; top: calc(100% + 8px); z-index: 30; min-width: 150px; display: flex; flex-direction: column; padding: 6px; background: var(--surface); border: 1px solid var(--line); border-radius: 14px; box-shadow: 0 14px 30px rgba(40,30,100,.14); }
.nav .lang-list a { padding: 9px 12px; border-bottom: 0; border-radius: 9px; white-space: nowrap; }
.nav .lang-list a:hover, .nav .lang-list a[aria-current="true"] { background: var(--lav-soft); }
"""
MENU_CSS_MOBILE = """  .lang-menu summary { display: flex; border: 0; border-radius: 10px; padding: 12px 14px; font-size: inherit; }
  .lang-menu summary::after { margin-inline-start: auto; }
  .lang-list { position: static; min-width: 0; box-shadow: none; border: 0; background: transparent; padding: 0; padding-inline: 14px 0; }
  .nav .lang-list a { padding: 12px 14px; }
"""
MENU_JS = '<script>document.addEventListener("click",function(e){document.querySelectorAll(".lang-menu[open]").forEach(function(d){if(!d.contains(e.target))d.removeAttribute("open");});});</script>'

def prep():
    """English pages: swap the old one-link switch for the language menu, refresh hreflang and og:locale tags. Idempotent."""
    for p in PAGES:
        s = open(p, encoding="utf-8").read(); o = s
        # css
        s = re.sub(r"\.nav a\.lang-switch \{[^\n]*\}\n\.nav a\.lang-switch:hover \{[^\n]*\}\n", "", s)
        s = re.sub(r"  \.nav a\.lang-switch \{[^\n]*\}\n", "", s)
        s = re.sub(r"(?:\.nav details\.lang-menu|\.lang-menu) \{.*?\.nav \.lang-list a:hover[^\n]*\n", "", s, count=1, flags=re.S)
        s = re.sub(r"  \.lang-menu summary \{ display: flex[^\n]*\n  \.lang-menu summary::after[^\n]*\n  \.lang-list \{[^\n]*\n  \.nav \.lang-list a \{[^\n]*\n", "", s, count=1)
        s = s.replace(".nav .pill:hover {", MENU_CSS + ".nav .pill:hover {", 1)
        m = "  .nav a:hover, .nav a[aria-current=\"page\"] { background: var(--lav-soft); }\n"
        assert m in s, p
        s = s.replace(m, MENU_CSS_MOBILE + m, 1)
        # menu markup
        s = re.sub(r'<a class="lang-switch".*?</a>', "@@MENU@@", s, count=1, flags=re.S)
        s = re.sub(r'<details class="lang-menu">.*?</details>', "@@MENU@@", s, count=1, flags=re.S)
        assert "@@MENU@@" in s, p
        s = s.replace("@@MENU@@", menu_html("en", p))
        # head
        s = re.sub(r'\n<link rel="alternate" hreflang="[^"]*" href="[^"]*">', "", s)
        s = re.sub(r'\n<meta property="og:locale[^>]*>', "", s)
        c = '<link rel="canonical" href="%s">' % page_url("en", p); assert c in s, p
        s = s.replace(c, c + head_links("en", p), 1)
        m = '<meta property="og:site_name" content="NannyPal">'; assert m in s, p
        s = s.replace(m, m + head_og("en"), 1)
        if "lang-menu[open]" not in s:
            s = s.replace("</body>", MENU_JS + "\n</body>", 1)
        if s != o: open(p, "w", encoding="utf-8").write(s); print("updated", p)

# ---------- build ----------
ARABIC_CSS = """
/* Arabic (right-to-left) */
html[lang="ar"] { --font-display: "Noto Sans Arabic", "Segoe UI", "Geeza Pro", system-ui, sans-serif; --font-body: "Noto Sans Arabic", "Segoe UI", "Geeza Pro", system-ui, sans-serif; }
html[lang="ar"] body { line-height: 1.85; }
html[lang="ar"] h1, html[lang="ar"] h2, html[lang="ar"] h3, html[lang="ar"] h4, html[lang="ar"] .brand { letter-spacing: 0; line-height: 1.4; }
html[lang="ar"] .eyebrow, html[lang="ar"] .who-tag, html[lang="ar"] footer h4 { letter-spacing: 0; text-transform: none; }
html[lang="ar"] .step-text[dir="rtl"] { font-size: 1.15rem; }
html[lang="ar"] .lead, html[lang="ar"] p.lead { line-height: 1.8; }
"""
HINDI_CSS = """
/* Hindi (Devanagari) */
html[lang="hi"] { --font-display: "Bricolage Grotesque", "Noto Sans Devanagari", "Kohinoor Devanagari", "Mukta", system-ui, sans-serif; --font-body: "Figtree", "Noto Sans Devanagari", "Kohinoor Devanagari", "Mukta", system-ui, sans-serif; }
html[lang="hi"] body { line-height: 1.75; }
html[lang="hi"] h1, html[lang="hi"] h2, html[lang="hi"] h3, html[lang="hi"] h4 { letter-spacing: 0; line-height: 1.35; }
html[lang="hi"] .eyebrow, html[lang="hi"] .who-tag, html[lang="hi"] footer h4 { letter-spacing: 0; text-transform: none; }
html[lang="hi"] .lead, html[lang="hi"] p.lead { line-height: 1.75; }
"""
FRENCH_CSS = """
/* French: longer words, so allow hyphenation on narrow screens only */
html[lang="fr"] body { overflow-wrap: break-word; }
@media (max-width: 640px) { html[lang="fr"] p, html[lang="fr"] li { hyphens: auto; -webkit-hyphens: auto; } }
"""
LANG_CSS = {"ar": ARABIC_CSS, "hi": HINDI_CSS, "fr": FRENCH_CSS}
FONT_SWAP = {  # extra Google Fonts families / weights per language
 "ar": ("Noto+Sans+Arabic:wght@400;500", "Noto+Sans+Arabic:wght@400;500;600;700"),
 "hi": ("Noto+Sans+Arabic:wght@400;500", "Noto+Sans+Arabic:wght@400;500&family=Noto+Sans+Devanagari:wght@400;500;600;700"),
}
FORM_MSG = {
 "ar": {
  "Add a valid email address first.": "أدخل عنوان بريد إلكتروني صحيحاً أولاً.",
  "The waitlist isn't switched on yet. Check back soon.": "قائمة الانتظار لم تُفعَّل بعد. عُد إلينا قريباً.",
  "Sending...": "جارٍ الإرسال...",
  "You're on the list. We'll email you at launch.": "تم تسجيلك في القائمة. سنراسلك عند الإطلاق.",
  "That didn't go through. Please try again in a moment.": "لم تتم العملية. يرجى المحاولة مرة أخرى بعد قليل.",
 },
 "hi": {
  "Add a valid email address first.": "पहले सही ईमेल पता डालिए।",
  "The waitlist isn't switched on yet. Check back soon.": "वेटलिस्ट अभी शुरू नहीं हुई है। थोड़ी देर बाद फिर देखिए।",
  "Sending...": "भेज रहे हैं...",
  "You're on the list. We'll email you at launch.": "आप लिस्ट में हैं। लॉन्च होते ही हम आपको ईमेल करेंगे।",
  "That didn't go through. Please try again in a moment.": "यह नहीं हो पाया। कृपया थोड़ी देर बाद फिर कोशिश कीजिए।",
 },
 "fr": {
  "Add a valid email address first.": "Saisissez d’abord une adresse e-mail valide.",
  "The waitlist isn't switched on yet. Check back soon.": "La liste d’attente n’est pas encore ouverte. Revenez bientôt.",
  "Sending...": "Envoi en cours...",
  "You're on the list. We'll email you at launch.": "Vous êtes sur la liste. Nous vous écrirons au lancement.",
  "That didn't go through. Please try again in a moment.": "Ça n’a pas fonctionné. Réessayez dans un instant.",
 },
}

def set_inner(el, html):
    el.clear()
    frag = BeautifulSoup(html, "html.parser")
    for c in list(frag.contents): el.append(c)

def build_lang(lang):
    tr = load_tr(lang); missing = {}
    cfg = LANGS[lang]; folder = cfg["folder"].rstrip("/")
    os.makedirs(folder, exist_ok=True)
    for p in PAGES:
        soup = BeautifulSoup(open(p, encoding="utf-8").read(), "html.parser")
        # fresh language menu for this language (its aria-label gets translated below)
        old = soup.find("details", class_="lang-menu")
        old.replace_with(BeautifulSoup(menu_html(lang, p), "html.parser"))
        def T(key, page=p):
            k = norm(key)
            if k in tr and tr[k]: return tr[k]
            missing.setdefault(page, []).append(key); return None
        for el in seg_elements(soup):
            t = T(inner(el))
            if t: set_inner(el, t)
        for el, a, v in attr_targets(soup):
            t = T(v)
            if not t: continue
            if a is None: el.string = t
            else: el[a] = t
        for s in soup.find_all("script", type="application/ld+json"):
            d = json.loads(s.string)
            def walk(o, key=None):
                if isinstance(o, dict):
                    for k in list(o):
                        v = o[k]
                        if isinstance(v, str) and k in LD_KEYS and v in tr and tr[v]: o[k] = tr[v]
                        elif isinstance(v, str) and k in LD_KEYS and norm(v) in tr: o[k] = tr[norm(v)]
                        elif isinstance(v, str) and v.startswith(BASE) and not v.endswith((".png",".svg",".ico",".jpg")):
                            nm = v[len(BASE):] or "index.html"
                            if nm in PAGES: o[k] = page_url(lang, nm)
                        else: walk(v, k)
                    if o.get("inLanguage") == "en": o["inLanguage"] = lang
                elif isinstance(o, list):
                    for x in o: walk(x, key)
            tmp = []; ld_strings(d, tmp)
            for t in tmp:
                if norm(t) not in tr: missing.setdefault(p, []).append(t)
            walk(d)
            if d.get("@type") == "FAQPage": d["inLanguage"] = lang
            s.string = json.dumps(d, ensure_ascii=False)
        # document language and direction
        html = soup.html; html["lang"] = lang; html["dir"] = cfg["dir"]
        # head: canonical, hreflang, og
        can = soup.find("link", rel="canonical"); can["href"] = page_url(lang, p)
        for l in soup.find_all("link", rel="alternate", hreflang=True): l.decompose()
        for m in soup.find_all("meta", property=re.compile("^og:locale")): m.decompose()
        can.insert_after(BeautifulSoup(head_links(lang, p), "html.parser"))
        for m in soup.find_all("meta", property="og:url"): m["content"] = page_url(lang, p)
        og = soup.find("meta", property="og:site_name")
        og.insert_after(BeautifulSoup(head_og(lang), "html.parser"))
        # fonts
        if lang in FONT_SWAP:
            a, b = FONT_SWAP[lang]
            for l in soup.find_all("link", href=re.compile("fonts.googleapis.com/css2")):
                l["href"] = l["href"].replace(a, b)
        st = soup.find("style"); st.string = st.string + LANG_CSS[lang]
        # relative links: pages stay relative (same folder), everything else lives one level up
        def fix(v):
            if not v or re.match(r"^(https?:|mailto:|tel:|#|data:|/)", v): return v
            path = v.split("#")[0]
            if path in PAGES or path == "": return v
            return "../" + v
        for el in soup.find_all(True):
            if el.find_parent("details", class_="lang-menu") is not None: continue
            for a in ("href", "src"):
                if el.get(a): el[a] = fix(el[a])
            if el.get("srcset"): el["srcset"] = ", ".join(fix(x.strip().split(" ")[0]) + (" " + " ".join(x.strip().split(" ")[1:]) if " " in x.strip() else "") for x in el["srcset"].split(","))
        # form messages
        for s in soup.find_all("script"):
            if s.string and "api.web3forms.com" in s.string:
                t = s.string
                for en, msg in FORM_MSG[lang].items(): t = t.replace('"%s"' % en, json.dumps(msg, ensure_ascii=False))
                s.string = t
        open("%s/%s" % (folder, p), "w", encoding="utf-8").write("<!doctype html>\n" + str(soup.html))
    return missing

def build(langs):
    allmiss = {}
    for lang in langs:
        m = build_lang(lang); allmiss[lang] = m
        print("built", lang, len(PAGES), "pages; untranslated strings:", {k: len(set(v)) for k, v in m.items()})
    json.dump(allmiss, open("_i18n/missing.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "prep": prep()
    elif cmd == "extract": extract(sys.argv[2])
    elif cmd == "build": build(sys.argv[2:] or TARGETS)
