#!/usr/bin/env python3
"""
Builds self-contained index.html from dashboard_template.html + mtf_orb_data.json.
Embeds the latest verified NSE market snapshot as instant initial data while
preserving live auto-update syncing from GitHub Raw / GitHub Pages / local API.
"""

import json
import os
import sys


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    template_path = os.path.join(base_dir, "dashboard_template.html")
    data_path = os.path.join(base_dir, "mtf_orb_data.json")
    out_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(base_dir, "index.html")

    with open(template_path, "r", encoding="utf-8") as f:
        template = f.read()

    with open(data_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Escape </script> defensively so embedded JSON can never break the HTML script tag
    serialized = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    marker = "__EMBEDDED_MTF_ORB_DATA__"
    if marker not in template:
        raise RuntimeError(f"Placeholder {marker} not found in {template_path}")

    html = template.replace(marker, serialized, 1)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)

    size_kb = os.path.getsize(out_path) / 1024.0
    print(f"[build_dashboard] Built {out_path} ({size_kb:.1f} KB, {len(data.get('stocks', []))} stocks)")


if __name__ == "__main__":
    main()
