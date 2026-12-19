#!/usr/bin/env python3
"""index.html 빌드: src/index.template.html + src/app.js + src/xlsx.full.min.js → 단일 HTML 파일."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "src" / "index.template.html"
APP = ROOT / "src" / "app.js"
XLSX = ROOT / "src" / "xlsx.full.min.js"
OUT = ROOT / "index.html"


def main() -> None:
    tmpl = TEMPLATE.read_text(encoding="utf-8")
    app = APP.read_text(encoding="utf-8")
    xlsx = XLSX.read_text(encoding="utf-8")
    for name, body in (("app.js", app), ("xlsx.full.min.js", xlsx)):
        if "</script" in body.lower():
            raise SystemExit(f"{name} contains </script — inline 불가")
    out = tmpl.replace("<!-- INLINE_SHEETJS -->", xlsx).replace("<!-- INLINE_APP_JS -->", app)
    OUT.write_text(out, encoding="utf-8")
    print(f"built {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
