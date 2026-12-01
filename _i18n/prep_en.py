"""One-time (idempotent) prep of the English pages so the Arabic copies can be generated from them:
 logical CSS properties (work in both directions), language switch in the header, hreflang + og:locale tags,
 and the sign-up form sends the page language. Run from the repo root: python3 _i18n/prep_en.py"""
import glob, os, re

PAGES = sorted(glob.glob("*.html"))
BASE = "https://getnannypal.app/"

def canon(name, lang):
    if lang == "en":
        return BASE if name == "index.html" else BASE + name
    return BASE + "ar/" if name == "index.html" else BASE + "ar/" + name

GLOBE = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
         'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/>'
         '<path d="M3 12h18M12 3c2.6 2.7 3.9 5.7 3.9 9s-1.3 6.3-3.9 9c-2.6-2.7-3.9-5.7-3.9-9S9.4 5.7 12 3z"/></svg>')

CSS_SWAPS = [
 ("ul.tick li { padding-left: 26px;", "ul.tick li { padding-inline-start: 26px;"),
 ("position: absolute; left: 4px; top: 0.55em;", "position: absolute; inset-inline-start: 4px; top: 0.55em;"),
 ("article ul, article ol { max-width: 42em; padding-left: 22px;", "article ul, article ol { max-width: 42em; padding-inline-start: 22px;"),
 ("th, td { text-align: left;", "th, td { text-align: start;"),
 ("border-radius: 3px; margin-right: 8px; flex: none; }", "border-radius: 3px; margin-inline-end: 8px; flex: none; }"),
]
SWITCH_CSS = (".nav a.lang-switch { display: inline-flex; align-items: center; gap: 6px; border: 1px solid var(--line); "
              "border-radius: 999px; padding: 5px 12px; font-size: 0.9rem; }\n"
              ".nav a.lang-switch:hover { border-color: var(--lav); }\n")
SWITCH_CSS_MOBILE = "  .nav a.lang-switch { border: 0; border-radius: 10px; padding: 12px 14px; font-size: inherit; }\n"

for p in PAGES:
    s = open(p, encoding="utf-8").read(); o = s
    for a, b in CSS_SWAPS:
        if a in s: s = s.replace(a, b)
    if ".nav a.lang-switch" not in s:
        s = s.replace(".nav .pill:hover {", SWITCH_CSS + ".nav .pill:hover {", 1)
        m = "  .nav a { padding: 12px 14px; border-bottom: 0; border-radius: 10px; }\n"
        assert m in s, p
        s = s.replace(m, m + SWITCH_CSS_MOBILE, 1)
    if 'class="lang-switch"' not in s:
        sw = '<a class="lang-switch" href="ar/%s" hreflang="ar" lang="ar">%s<span>العربية</span></a>' % (p, GLOBE)
        pill = '<a class="pill"'
        i = s.index(pill, s.index('id="site-nav"'))
        s = s[:i] + sw + s[i:]
    if 'hreflang="x-default"' not in s:
        c = '<link rel="canonical" href="%s">' % canon(p, "en")
        assert c in s, (p, c)
        alt = ('\n<link rel="alternate" hreflang="en" href="%s">\n<link rel="alternate" hreflang="ar" href="%s">\n'
               '<link rel="alternate" hreflang="x-default" href="%s">') % (canon(p, "en"), canon(p, "ar"), canon(p, "en"))
        s = s.replace(c, c + alt, 1)
    if 'og:locale' not in s:
        m = '<meta property="og:site_name" content="NannyPal">'
        assert m in s, p
        s = s.replace(m, m + '\n<meta property="og:locale" content="en_US">\n<meta property="og:locale:alternate" content="ar_AR">', 1)
    s = s.replace('style="position:absolute;left:-9999px"', 'style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap"')
    s = s.replace('botcheck: "" })', 'botcheck: "", language: document.documentElement.lang })')
    if s != o:
        open(p, "w", encoding="utf-8").write(s); print("updated", p)
