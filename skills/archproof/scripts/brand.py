#!/usr/bin/env python3
"""Turn a design system into an Archproof brand, so the map wears the team's own look.

Usage:
  python3 brand.py <DESIGN.md | tokens.css | tokens.json | tailwind.config.js> [--write <model.json>] [--save <name>] [--json]
  python3 brand.py --use <name> --write <model.json>
  python3 brand.py --list
Add --name "Acme" to set the theme's name (shown in the theme menu).

It reads colours and fonts wherever they are written (Markdown tables, CSS variables, JSON tokens,
a Tailwind theme), maps them to roles by the words around them, checks contrast, and prints the
brand it would use. --write puts it in the model (rebuild the HTML afterwards); --save keeps it in
$ARCHPROOF_HOME/brands/<name>.json (default ~/.archproof/brands) for other repos; --use applies a saved one.

Roles: paper (page background), ink (main text), accent (the one highlight colour), and optional
surface (cards), muted (secondary text), line (borders), accents (up to three secondary colours),
font (body), display (headings), mono (code).
"""
import json
import os
import re
import sys

BRANDS = os.path.join(os.path.expanduser(os.environ.get("ARCHPROOF_HOME", "").strip() or "~/.archproof"), "brands")
HEX = r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b"
RGB = r"rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*(?:,\s*[\d.]+\s*)?\)"
ROLES = [  # first match wins, so the more specific words come first
    ("muted", r"muted|secondary text|subtle|dim\b|caption|placeholder|text-2|fg-2|tertiary"),
    ("line", r"border|divider|hairline|outline|stroke|\bline\b|rule"),
    ("surface", r"card|surface|panel|elevated|raised|sheet|popover|bg-card|bg-2"),
    ("ink", r"\btext\b|foreground|\bink\b|\bfg\b|body text|primary text|on-background|heading colou?r|--text\b|--fg\b"),
    ("paper", r"background|\bbg\b|canvas|\bpage\b|paper|\bbase\b|--bg\b|backdrop"),
    ("accent", r"accent|brand|primary|\bcta\b|\blink\b|highlight|focus|selection"),
]
FONT_ROLES = [("mono", r"mono|code"), ("display", r"display|heading|headline|title|serif"), ("font", r"sans|body|\bui\b|text|base|font")]


def hexify(c, paper=None):
    c = c.strip()
    if c.startswith("#"):
        c = c.lower()
        return "#" + "".join(ch * 2 for ch in c[1:]) if len(c) == 4 else c
    n = [float(x) for x in re.findall(r"[\d.]+", c)]
    r, g, b = n[:3]
    a = n[3] if len(n) > 3 else 1.0
    if a < 1 and paper:  # flatten a translucent colour over the page so it can be compared
        p = [int(paper[i:i + 2], 16) for i in (1, 3, 5)]
        r, g, b = (v * a + q * (1 - a) for v, q in zip((r, g, b), p))
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in (r, g, b))


def lum(h):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def first_font(stack):
    stack = re.sub(r"font[-_ ]?family\s*:\s*", "", stack, flags=re.I)
    for f in re.split(r",", stack):
        f = f.strip().strip("'\"` ")
        if re.match(r"^[\d.]+(px|rem|em|pt|%)?$|^(normal|bold|light|regular|medium|\d00)$", f, re.I):
            return None  # a size or weight (fontSize: 56px), not a family
        if f and not re.match(r"(ui-|system-ui|-apple|sans-serif|serif|monospace|var\(|inherit|Georgia$|Menlo$|Consolas$)", f):
            return f
    return None


# DESIGN.md files in the YAML-front-matter format (getdesign.md, the design.md spec): named colour
# tokens under `colors:` and type styles with a `fontFamily` under `typography:`.
YAML_ROLES = [
    ("paper", ["canvas", "background", "bg", "page", "paper", "surface-base", "base"]),
    ("ink", ["ink", "text", "foreground", "fg", "on-background", "on-surface", "body-strong", "heading"]),
    ("accent", ["primary", "accent", "brand", "cta", "link"]),
    ("surface", ["surface-card", "card", "surface", "canvas-soft", "surface-soft", "soft-cloud", "panel", "surface-1"]),
    ("muted", ["muted", "ink-mute", "mute", "text-muted", "text-secondary", "ink-secondary", "secondary-text", "body", "ash", "steel"]),
    ("line", ["hairline", "border", "outline", "divider", "line", "stroke"]),
]


# a token that fails this against the page colour is skipped (Netflix's black text-muted on a dark page)
MIN_CONTRAST = {"ink": 4.5, "muted": 3}


def read_yaml_design(text):
    m = re.match(r"\ufeff?---\s*\n(.*?)\n---", text, re.S)
    if not m or not re.search(r"^colors:\s*$", m.group(1), re.M):
        return None
    fm = m.group(1)

    def block(key):
        b = re.search(rf"^{key}:\s*\n((?:[ \t]+.*\n?|\s*\n)*)", fm, re.M)
        return b.group(1) if b else ""
    colours = {}
    for k, v in re.findall(r"^[ \t]+([\w-]+):\s*[\"']?(#[0-9a-fA-F]{3,8})\b", block("colors"), re.M):
        colours.setdefault(k.lower(), hexify(v[:7]))
    styles = re.findall(r"^[ \t]+([\w-]+):\s*\n(?:[ \t]{3,}.*\n)*?[ \t]{3,}fontFamily:\s*(.+)", block("typography"), re.M)
    brand, used = {}, set()
    for role, keys in YAML_ROLES:
        for k in keys:
            if k in colours and colours[k] not in used | ({brand.get("paper")} if role != "paper" else set()) \
                    and ("paper" not in brand or contrast(brand["paper"], colours[k]) >= MIN_CONTRAST.get(role, 1)):
                brand[role] = colours[k]
                used.add(colours[k])
                break
    if "accent" not in brand and colours.get("primary"):
        brand["accent"] = colours["primary"]  # a monochrome brand: the primary is the ink colour
    extra = [v for k, v in colours.items() if v not in used and re.search(r"accent|teal|amber|coral|ruby|magenta|plum|honey|marigold|ember|green|blue|purple|orange|pink|red|gold", k)]
    if extra:
        brand["accents"] = list(dict.fromkeys(extra))[:3]
    for role, pat in (("display", r"display|headline|heading|h1|title"), ("font", r"body|text|paragraph|ui|label"), ("mono", r"mono|code")):
        f = next((first_font(fam) for k, fam in styles if re.search(pat, k, re.I) and first_font(fam)), None)
        if f:
            brand[role] = f
    if "font" not in brand and "display" in brand:
        brand["font"] = brand["display"]
    n = re.search(r"^name:\s*[\"']?([^\"'\n]+)", fm, re.M)
    if n:
        brand["name"] = re.sub(r"[-_ ]?(inspired|design[-_ ]?analysis|design[-_ ]?system).*$", "", n.group(1).strip(), flags=re.I).strip(" -_") or None
    return brand


def pairs_from_json(obj, path=""):
    """Flatten JSON tokens to (key path, string value) pairs: {"color": {"bg": {"value": "#fff"}}} -> ("color.bg.value", "#fff")."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from pairs_from_json(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        if obj and all(isinstance(x, str) for x in obj):
            yield path, ", ".join(obj)
        else:
            for i, v in enumerate(obj):
                yield from pairs_from_json(v, f"{path}.{i}")
    elif isinstance(obj, str):
        yield path, obj


def pairs_from_code(text):
    """key: value pairs from JS/TS (Tailwind) or CSS, even several on one line."""
    for m in re.finditer(r"""["']?(--?[\w-]+|[A-Za-z_][\w-]*)["']?\s*[:=]\s*(\[[^\]]*\]|["'][^"'\n]+["']|#[0-9a-fA-F]{3,6}\b|rgba?\([^)]*\))""", text):
        yield m.group(1), m.group(2).strip("[]").strip()


def read(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    yb = read_yaml_design(text)
    if yb:
        brand = {"name": yb.pop("name", None) or os.path.splitext(os.path.basename(path))[0]}
        brand.update(yb)
        return brand
    colours, fonts, order = {}, {}, []
    name = None
    m = re.search(r"^#\s+(.+)$", text, re.M)
    if m:
        name = re.sub(r"[`*_]|design system|—.*|-\s.*", "", m.group(1), flags=re.I).strip(" -—") or None
    low_path = path.lower()
    pairs = None
    if low_path.endswith(".json"):
        try:
            pairs = list(pairs_from_json(json.loads(text)))
        except ValueError:
            pairs = None
    elif low_path.endswith((".js", ".cjs", ".mjs", ".ts", ".css", ".scss", ".less")):
        pairs = list(pairs_from_code(text))
    if pairs is not None:
        for key, val in pairs:
            low = key.lower().replace("_", "-")
            for c in re.findall(f"{HEX}|{RGB}", val):
                order.append((c, low))
            if not re.search(f"{HEX}|{RGB}", val) and re.search(r"font|sans|serif|mono|display|heading|body", low):
                f = first_font(val)
                if f:
                    for role, pat in FONT_ROLES:
                        if re.search(pat, low.split(".")[-1] if "." in low else low) or re.search(pat, low):
                            fonts.setdefault(role, f)
                            break
    for line in (text.splitlines() if pairs is None else []):
        low = line.lower()
        for c in re.findall(f"{HEX}|{RGB}", line):
            order.append((c, low))
        fm = re.search(r"font[-_ ]?(?:family)?[^:|=]*[:|=]\s*([^;|\n]+)", line, re.I) or re.search(r"\|\s*`?--font-[\w-]+`?\s*\|\s*`?([^|`]+)`?", line)
        if fm or re.search(r"^\|\s*\*\*[A-Z][\w ]+\*\*\s*\(`?--font", line):
            stack = fm.group(1) if fm else line
            f = first_font(re.sub(r"\*\*|\(.*?\)", "", stack))
            if f:
                for role, pat in FONT_ROLES:
                    if re.search(pat, low) and role not in fonts:
                        fonts[role] = f
                        break
    # paper first (it is needed to flatten translucent colours), then the other roles
    for want in ["paper", "ink", "accent", "surface", "muted", "line"]:
        pat = dict(ROLES)[want]
        for c, low in order:
            if want in colours:
                break
            role = next((r for r, p in ROLES if re.search(p, low)), None)
            if role == want:
                colours[want] = hexify(c, colours.get("paper"))
    used = set(colours.values())
    rest = []
    for c, low in order:
        h = hexify(c, colours.get("paper"))
        if h not in used and h not in rest and c.startswith("#") and re.search(r"accent|section|series|chart|pillar|purple|teal|azure|blue|green|gold|orange|pink|red", low):
            rest.append(h)
    brand = {"name": name or os.path.splitext(os.path.basename(path))[0]}
    brand.update({k: colours[k] for k in ["paper", "ink", "accent", "surface", "muted", "line"] if k in colours})
    if rest:
        brand["accents"] = rest[:3]
    brand.update({k: fonts[k] for k in ["font", "display", "mono"] if k in fonts})
    return brand


def check(brand):
    notes = []
    for k in ("paper", "ink", "accent"):
        if k not in brand:
            notes.append(f"missing {k}: add a line naming it, e.g. '{k}: #rrggbb'")
    if "paper" in brand and "ink" in brand:
        r = contrast(brand["paper"], brand["ink"])
        notes.append(f"text contrast {r:.1f}:1 " + ("ok (WCAG AA)" if r >= 4.5 else "is below 4.5:1, so small labels may be hard to read"))
    if "paper" in brand and "accent" in brand:
        r = contrast(brand["paper"], brand["accent"])
        notes.append(f"accent contrast {r:.1f}:1 " + ("ok for lines and focus" if r >= 3 else "is below 3:1, so focus and flow lines may be faint"))
    return notes


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__.strip())
    if "--list" in a:
        for f in sorted(os.listdir(BRANDS)) if os.path.isdir(BRANDS) else []:
            print(f[:-5])
        return
    if "--use" in a:
        brand = json.load(open(os.path.join(BRANDS, a[a.index("--use") + 1] + ".json")))
    else:
        brand = read(a[0])
    if "--name" in a:
        brand["name"] = a[a.index("--name") + 1]
    notes = check(brand)
    if "--save" in a:
        os.makedirs(BRANDS, exist_ok=True)
        json.dump(brand, open(os.path.join(BRANDS, a[a.index("--save") + 1] + ".json"), "w"), indent=1)
    if "--write" in a:
        if any(n.startswith("missing") for n in notes):
            sys.exit("brand: not written, " + "; ".join(n for n in notes if n.startswith("missing")))
        p = a[a.index("--write") + 1]
        m = json.load(open(p, encoding="utf-8"))
        m["brand"] = brand
        json.dump(m, open(p, "w", encoding="utf-8"), indent=1)
    if "--json" in a:
        print(json.dumps({"brand": brand, "notes": notes}, indent=1))
    else:
        print(json.dumps(brand, indent=1))
        for n in notes:
            print("  " + n)
        if "--write" in a:
            print(f"written to {a[a.index('--write') + 1]}: rebuild the HTML with build.py; the brand becomes the default theme")


if __name__ == "__main__":
    main()
