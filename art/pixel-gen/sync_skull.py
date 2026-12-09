#!/usr/bin/env python3
"""
Push an edited SKULL grid (from pixel-editor.html) into every page in
pages-data.js that embeds one: wait, intro, games, after.

Each page keeps its own base64-encoded copy of the skull-drawing code, so
this decodes each one, swaps in the new row-strings, resizes that page's
own canvas constants to fit the new grid (same margin convention as today:
1px either side, 5px headroom on top, none below), re-encodes, and only
writes pages-data.js back to disk once every page has round-tripped
through `node -e "new Function(...)"` clean. If any page fails, nothing
is written.

Known limitation: the headgear/variant overlays (cracked, gappy, gold
tooth, horns, bandana, bow, crown -- the `if(v===1)...` through `v===7`
blocks right after the SKULL art) are drawn at coordinates hard-coded for
the *original* 12-wide skull. Changing the base grid's width/shape does
not move those overlays, so they will likely sit in the wrong place on a
resized skull until they're repositioned separately.

Usage (as a library):
    from sync_skull import sync_skull
    result = sync_skull(rows)   # rows: list[str], square grid

Usage (CLI, for manual testing):
    python3 sync_skull.py rows.json
"""
import re
import base64
import subprocess
import sys
import json
from pathlib import Path

from check_pile_radii import check_page

PAGES_JS = Path(__file__).resolve().parents[2] / "pages-data.js"
PAGES_WITH_SW_CONVENTION = ("intro", "games", "after")
PAGES_WITH_FIXED_CANVAS = ("wait",)
PILE_MULT = "1.35"  # games.html's pit pile still renders this much bigger than its gameplay scale
SPACE_MULT = "1.4"  # games.html pit pile's physics spacing (R) is loosened by this much more than PILE_MULT (matches the sprite-to-gap ratio the wait/"zero hour" page's own viewport-relative R already uses, ~1.07x overdraw)
# intro (title/story) and after (you're out/recap/etc) both now build their
# decorative pile out of a plain pre-rendered skull canvas drawn at
# `R*2.15` px against a viewport-relative `R=Math.round(Math.min(W,440)*.052)`
# -- the exact formula wait.html's countdown/zero-hour pile already used and
# the user confirmed as the "perfect" reference size/spacing. Because that
# pile's sprite size is derived from the live SKULL array's own dimensions at
# runtime (not a hard-coded literal), nothing about a changed grid size needs
# patching here for those two pages beyond the shared SKULL-array swap below.


def node_check(html: str):
    scripts = re.findall(r"<script>(.*?)</script>", html, re.DOTALL)
    if not scripts:
        return False, "no <script> block found to validate"
    for src in scripts:
        proc = subprocess.run(["node", "-e", "new Function(process.argv[1])",
                                "--", src], capture_output=True, text=True)
        if proc.returncode != 0:
            return False, proc.stderr
    return True, ""


def rows_to_js(rows):
    return "[" + ",".join("'%s'" % r for r in rows) + "]"


def sync_skull(rows):
    cols = len(rows[0])
    for r in rows:
        if len(r) != cols:
            return {"ok": False, "error": "rows are not all the same length"}
    rowcount = len(rows)
    new_array_js = "const SKULL=" + rows_to_js(rows)

    if not PAGES_JS.exists():
        return {"ok": False, "error": f"{PAGES_JS} not found"}
    data = PAGES_JS.read_text()

    changed_pages = []
    pending = {}  # key -> new base64 entry text, applied only if everything checks out
    radius_warnings = []  # non-fatal: see check_pile_radii.py

    for key in PAGES_WITH_SW_CONVENTION + PAGES_WITH_FIXED_CANVAS:
        m = re.search(r'"%s":\s*"([^"]*)"' % key, data)
        if not m:
            return {"ok": False, "error": f"page '{key}' not found in pages-data.js"}
        old_entry = m.group(0)
        b64 = m.group(1)
        try:
            html = base64.b64decode(b64).decode("utf-8")
        except Exception as e:
            return {"ok": False, "error": f"page '{key}' failed to decode: {e}"}

        skull_m = re.search(r"const SKULL=\[[^\]]*\]", html)
        if not skull_m:
            return {"ok": False, "error": f"page '{key}' has no SKULL array"}
        if html.count(skull_m.group(0)) != 1:
            return {"ok": False, "error": f"page '{key}' SKULL array isn't uniquely matched"}
        html = html.replace(skull_m.group(0), new_array_js, 1)

        if key in PAGES_WITH_SW_CONVENTION:
            sw_m = re.search(r"const SW=\d+,SH=\d+,OX=1,OY=5;", html)
            if not sw_m:
                return {"ok": False, "error": f"page '{key}' SW/SH/OX/OY line not found as expected"}
            new_sw = f"const SW={cols + 2},SH={rowcount + 5},OX=1,OY=5;"
            html = html.replace(sw_m.group(0), new_sw, 1)

            # intro and after build their pile from a plain skull canvas sized
            # directly off the live SKULL array (SKULL[0].length x
            # SKULL.length), so unlike games.html's headgear-capable pile
            # below, nothing here needs to scale with the grid size -- the
            # SW/SH/OX/OY resize above only feeds the separate skull(v,mine)
            # variant cache (headgear picker, etc), which both pages still use
            # for non-pile art.

            if key == "games":
                # the pit's physics radius (R) was tuned for the old, smaller
                # pile sprite size. Scale it by PILE_MULT too so landed/pile
                # skulls stay spaced apart in proportion to their bigger
                # sprites, matching the fix applied to after.html.
                r_m = re.search(r"const SC=3,R=16(?:\*[\d.]+)?;", html)
                if not r_m:
                    return {"ok": False, "error": "page 'games' SC/R const line not found as expected"}
                html = html.replace(r_m.group(0), f"const SC=3,R=16*{SPACE_MULT};", 1)

                games_pile_m = re.search(
                    r"art2\(b\.v,b\.own,0,0,(?:SC|PILESC)\)", html)
                if games_pile_m:
                    html = html.replace(games_pile_m.group(0), "art2(b.v,b.own,0,0,PILESC)", 1)
                # the falling head grows from gameplay size up to PILESC by the
                # time it lands, reusing the existing 0->1 `cam` fall-progress
                # value -- a "zooming in" feel without moving the camera.
                skullat_m = re.search(
                    r"art2\(shown\(\),true,0,0,(?:SC|PILESC|headScale)\)", html)
                if skullat_m:
                    html = html.replace(skullat_m.group(0), "art2(shown(),true,0,0,headScale)", 1)
                flying_m = re.search(
                    r"art2\(look,true,0,0,(?:SC|PILESC)\)", html)
                if flying_m:
                    html = html.replace(flying_m.group(0), "art2(look,true,0,0,PILESC)", 1)
                if "const PILESC=" not in html:
                    up_m = re.search(r"const up=phase==='pile'\?H:Math\.round\(cam\*H\);", html)
                    if not up_m:
                        return {"ok": False, "error": "page 'games' camera-pan line not found as expected"}
                    html = html.replace(
                        up_m.group(0),
                        up_m.group(0) + f"\n  const PILESC=SC*{PILE_MULT};"
                        f"\n  const headScale=SC+(PILESC-SC)*cam;",
                        1)
                elif "const headScale=" not in html:
                    pilesc_m = re.search(r"const PILESC=SC\*[\d.]+;", html)
                    if not pilesc_m:
                        return {"ok": False, "error": "page 'games' PILESC line not found as expected"}
                    html = html.replace(
                        pilesc_m.group(0),
                        pilesc_m.group(0) + "\n  const headScale=SC+(PILESC-SC)*cam;",
                        1)
        else:
            fixed_m = re.search(r"skull\.width=skull\.height=\d+;", html)
            if not fixed_m:
                return {"ok": False, "error": f"page '{key}' fixed skull canvas size not found as expected"}
            html = html.replace(fixed_m.group(0), f"skull.width=skull.height={cols};", 1)

            # the pit-pile's drawImage() size is otherwise hardcoded for the
            # original 12-wide skull (const d=R*2.15), so it doesn't scale
            # when the grid's cell count changes -- keep per-cell density
            # constant by scaling that draw size with the current grid width.
            d_m = re.search(r"const d=R\*2\.15[^;]*;", html)
            if not d_m:
                return {"ok": False, "error": f"page '{key}' skull-pile draw-size line not found as expected"}
            html = html.replace(d_m.group(0), f"const d=R*2.15*{cols}/12;", 1)

        ok, err = node_check(html)
        if not ok:
            return {"ok": False, "error": f"page '{key}' failed JS syntax check: {err[:400]}"}

        radius_warnings.extend(check_page(key, html))

        new_b64 = base64.b64encode(html.encode("utf-8")).decode("ascii")
        pending[key] = (old_entry, '"%s": "%s"' % (key, new_b64))
        changed_pages.append(key)

    for key, (old_entry, new_entry) in pending.items():
        if data.count(old_entry) != 1:
            return {"ok": False, "error": f"page '{key}' entry is no longer uniquely matched (file changed?)"}
        data = data.replace(old_entry, new_entry, 1)

    PAGES_JS.write_text(data)
    result = {
        "ok": True,
        "pages_updated": changed_pages,
        "grid": f"{cols}x{rowcount}",
        "note": "headgear/variant overlays (v===1..7) were NOT repositioned; "
                "they're still placed for the original 12-wide skull.",
    }
    if radius_warnings:
        result["radius_warnings"] = radius_warnings
    return result


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        rows = json.load(f)
    print(json.dumps(sync_skull(rows), indent=2))
