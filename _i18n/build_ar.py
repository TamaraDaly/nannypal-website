"""Builds the Arabic pages (ar/*.html) from the English pages plus the translation files in _i18n/ar/*.json.
  python3 _i18n/build_ar.py extract   -> writes _i18n/todo/<page>.json with every English string that has no Arabic yet
  python3 _i18n/build_ar.py build     -> writes ar/*.html (strings with no translation stay English and are listed)
Run from the repo root. English pages are the source of truth: change the English, run extract, translate what is new, run build."""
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
            if "lang-switch" in (ch.get("class") or []): continue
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

def load_tr():
    tr = {}
    for f in sorted(glob.glob("_i18n/ar/*.json")):
        tr.update(json.load(open(f, encoding="utf-8")))
    return {norm(k): v for k, v in tr.items()}

def all_keys(soup):
    keys = [inner(e) for e in seg_elements(soup)]
    keys += [v for _, _, v in attr_targets(soup)]
    for s in soup.find_all("script", type="application/ld+json"):
        ld_strings(json.loads(s.string), keys)
    return keys

def extract():
    tr = load_tr(); os.makedirs("_i18n/todo", exist_ok=True)
    per = {}
    for p in PAGES:
        soup = BeautifulSoup(open(p, encoding="utf-8").read(), "html.parser")
        per[p] = [k for k in dict.fromkeys(all_keys(soup)) if norm(k) not in tr]
    count = {}
    for ks in per.values():
        for k in ks: count[k] = count.get(k, 0) + 1
    shared = {k: "" for k, c in count.items() if c > 1}
    json.dump(shared, open("_i18n/todo/_shared.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("shared:", len(shared))
    for p, ks in per.items():
        own = {k: "" for k in ks if count[k] == 1}
        json.dump(own, open("_i18n/todo/%s.json" % p[:-5], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(p, len(own), "strings,", sum(len(k) for k in own), "chars")

# ---------- build ----------
ARABIC_CSS = """
/* Arabic (right-to-left) */
html[lang="ar"] { --font-display: "Noto Sans Arabic", "Segoe UI", "Geeza Pro", system-ui, sans-serif; --font-body: "Noto Sans Arabic", "Segoe UI", "Geeza Pro", system-ui, sans-serif; }
html[lang="ar"] body { line-height: 1.85; }
html[lang="ar"] h1, html[lang="ar"] h2, html[lang="ar"] h3, html[lang="ar"] h4, html[lang="ar"] .brand { letter-spacing: 0; line-height: 1.4; }
html[lang="ar"] .eyebrow, html[lang="ar"] .who-tag, html[lang="ar"] footer h4 { letter-spacing: 0; text-transform: none; }
html[lang="ar"] .step-text[dir="rtl"] { font-size: 1.15rem; }
html[lang="ar"] .nav a.lang-switch span { font-family: var(--font-body); }
html[lang="ar"] .lead, html[lang="ar"] p.lead { line-height: 1.8; }
"""
FORM_MSG = {
 "Add a valid email address first.": "أدخل عنوان بريد إلكتروني صحيحاً أولاً.",
 "The waitlist isn't switched on yet. Check back soon.": "قائمة الانتظار لم تُفعَّل بعد. عُد إلينا قريباً.",
 "Sending...": "جارٍ الإرسال...",
 "You're on the list. We'll email you at launch.": "تم تسجيلك في القائمة. سنراسلك عند الإطلاق.",
 "That didn't go through. Please try again in a moment.": "لم تتم العملية. يرجى المحاولة مرة أخرى بعد قليل.",
}
GLOBE_SVG = None

def ar_url(name): return BASE + "ar/" if name == "index.html" else BASE + "ar/" + name
def en_url(name): return BASE if name == "index.html" else BASE + name

def set_inner(el, html):
    el.clear()
    frag = BeautifulSoup(html, "html.parser")
    for c in list(frag.contents): el.append(c)

def build():
    tr = load_tr(); missing = {}
    os.makedirs("ar", exist_ok=True)
    for p in PAGES:
        soup = BeautifulSoup(open(p, encoding="utf-8").read(), "html.parser")
        def T(key, page=p):
            k = norm(key)
            if k in tr and tr[k]: return tr[k]
            missing.setdefault(page, []).append(key); return None
        # body text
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
                            if nm in PAGES or nm == "": o[k] = ar_url(nm if nm else "index.html")
                        else: walk(v, k)
                    if o.get("inLanguage") == "en": o["inLanguage"] = "ar"
                elif isinstance(o, list):
                    for x in o: walk(x, key)
            # strings in LD that are missing:
            tmp = []; ld_strings(d, tmp)
            for t in tmp:
                if norm(t) not in tr: missing.setdefault(p, []).append(t)
            walk(d)
            if d.get("@type") == "FAQPage": d["inLanguage"] = "ar"
            s.string = json.dumps(d, ensure_ascii=False)
        # document language and direction
        html = soup.html; html["lang"] = "ar"; html["dir"] = "rtl"
        # head: canonical, hreflang, og
        can = soup.find("link", rel="canonical"); can["href"] = ar_url(p)
        for m in soup.find_all("meta", property="og:url"): m["content"] = ar_url(p)
        for m in soup.find_all("meta", property="og:locale"): m["content"] = "ar_AR"
        for m in soup.find_all("meta", property="og:locale:alternate"): m["content"] = "en_US"
        # fonts: Arabic weights
        for l in soup.find_all("link", href=re.compile("fonts.googleapis.com/css2")):
            l["href"] = l["href"].replace("Noto+Sans+Arabic:wght@400;500", "Noto+Sans+Arabic:wght@400;500;600;700")
        st = soup.find("style"); st.string = st.string + ARABIC_CSS
        # language switch -> English
        sw = soup.find("a", class_="lang-switch")
        sw["href"] = "../" + p; sw["hreflang"] = "en"; sw["lang"] = "en"
        sw.find("span").string = "English"
        # relative links: pages stay relative (same folder), everything else lives one level up
        def fix(v):
            if not v or re.match(r"^(https?:|mailto:|tel:|#|data:|/)", v): return v
            path = v.split("#")[0]
            if path in PAGES or path == "": return v
            return "../" + v
        for el in soup.find_all(True):
            if el.name == "a" and "lang-switch" in (el.get("class") or []): continue
            for a in ("href", "src"):
                if el.get(a): el[a] = fix(el[a])
            if el.get("srcset"): el["srcset"] = ", ".join(fix(x.strip().split(" ")[0]) + (" " + " ".join(x.strip().split(" ")[1:]) if " " in x.strip() else "") for x in el["srcset"].split(","))
        # form messages
        for s in soup.find_all("script"):
            if s.string and "api.web3forms.com" in s.string:
                t = s.string
                for en, ar in FORM_MSG.items(): t = t.replace('"%s"' % en, json.dumps(ar, ensure_ascii=False))
                s.string = t
        out = "<!doctype html>\n" + str(soup.html)
        open("ar/" + p, "w", encoding="utf-8").write(out)
    json.dump(missing, open("_i18n/missing.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("built", len(PAGES), "pages; untranslated strings:", {k: len(set(v)) for k, v in missing.items()})

if __name__ == "__main__":
    {"extract": extract, "build": build}[sys.argv[1]]()
