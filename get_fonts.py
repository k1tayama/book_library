import re
import sys
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
FONTS = BASE / "static" / "fonts"
CSS = BASE / "static" / "style.css"
START, END = "/* @fonts:start */", "/* @fonts:end */"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

REQUESTS = [
    ("--font-display",
     ["family=Literata:ital,wght@0,400;0,600;0,700;1,500",
      "family=PT+Serif:ital,wght@0,400;0,700;1,400"],
     'Georgia, "Times New Roman", serif'),
    ("--font-ui",
     ["family=Golos+Text:wght@400;500;600;700",
      "family=IBM+Plex+Sans:wght@400;500;600;700"],
     '"Segoe UI", system-ui, sans-serif'),
]

def get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()

def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def collect(query: str):
    css = get("https://fonts.googleapis.com/css2?" + query + "&display=swap").decode("utf-8")
    pairs = re.findall(r"/\*\s*([\w-]+)\s*\*/\s*(@font-face\s*\{[^}]*\})", css)
    if not pairs:
        pairs = [(f"s{i}", b) for i, b in enumerate(re.findall(r"@font-face\s*\{[^}]*\}", css))]
    if not pairs:
        raise RuntimeError("пустой ответ Google Fonts")
    faces, family = [], None
    for subset, block in pairs:
        fam = re.search(r"font-family:\s*'([^']+)'", block).group(1)
        family = family or fam
        weight = re.search(r"font-weight:\s*([\d ]+)", block).group(1).strip().replace(" ", "-")
        style = re.search(r"font-style:\s*(\w+)", block).group(1)
        url = re.search(r"url\((https://[^)]+)\)", block).group(1)
        name = f"{slug(fam)}-{weight}-{style}-{subset}.woff2"
        path = FONTS / name
        if not path.exists():
            path.write_bytes(get(url))
        block = re.sub(r"src:\s*url\([^)]+\)\s*format\('woff2'\)",
                       f"src: url('/static/fonts/{name}') format('woff2')", block)
        if "font-display" not in block:
            block = block.replace("{", "{\n  font-display: swap;", 1)
        faces.append(f"/* {subset} */\n{block}")
    return family, "\n".join(faces)

def main():
    FONTS.mkdir(parents=True, exist_ok=True)
    faces, variables = [], []
    for var, queries, fallback in REQUESTS:
        for query in queries:
            try:
                fam, css = collect(query)
            except Exception as exc:
                print(f"  ! {query.split(':')[0]} — {exc}")
                continue
            faces.append(css)
            variables.append(f'  {var}: "{fam}", {fallback};')
            print(f"  + {fam}")
            break
    if not faces:
        print("Шрифты скачать не удалось - приложение работает на системных.")
        return 1

    block = START + "\n" + "\n".join(faces) + "\n:root{\n" + "\n".join(variables) + "\n}\n" + END
    text = CSS.read_text(encoding="utf-8")
    if START in text and END in text:
        text = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S)
    else:
        text = block + "\n\n" + text
    CSS.write_text(text, encoding="utf-8")
    print(f"Готово: {len(list(FONTS.glob('*.woff2')))} файлов в static/fonts, @font-face внутри style.css")
    return 0

if __name__ == "__main__":
    sys.exit(main())