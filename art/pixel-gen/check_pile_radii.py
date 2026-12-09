#!/usr/bin/env python3
"""
Catch the exact class of bug we hit twice: a pile/head physics body whose
collision radius is a bare numeric literal (a leftover from before the pile
went viewport-relative) instead of being derived from that page's own R/PR.
A stray literal silently drifts out of sync with the sprite size it's meant
to match, and only shows up as visual overlap -- easy to miss by eye, easy
to catch by grep.

Checks every Bodies.polygon(...) call (the shape used for every pile/head
body across intro, after, games and wait) and flags any whose radius
argument can hand back a bare literal on some branch instead of always
scaling R or PR.

Usage (CLI):
    python3 art/pixel-gen/check_pile_radii.py
Exits 1 and prints the offending call(s) if anything looks wrong; exits 0
and prints "ok" otherwise. Run this after touching pile/head sizing in any
of the four pages, or periodically as a sanity check.

Usage (as a library):
    from check_pile_radii import check_page
    problems = check_page("after", html)   # -> list[str], empty if clean

sync_skull.py imports check_page and runs it on each page's freshly-patched
HTML right before writing, surfacing anything found as a non-fatal warning
in its result. sync_skull itself only ever touches the SKULL array and size
constants, never a radius expression, so this is a backstop, not something
a normal save should ever trip.
"""
import re
import base64
import sys
from pathlib import Path

PAGES_JS = Path(__file__).resolve().parents[2] / "pages-data.js"
PAGE_KEYS = ("intro", "after", "games", "wait")


def check_page(key, html):
    """Return a list of problem descriptions (empty if the page is clean)."""
    problems = []

    for start_m in re.finditer(r"Bodies\.polygon\(", html):
        # Balanced-paren scan: the call's own args can contain nested
        # parens (Math.random(), Math.min(...)), so a non-greedy [^)]*
        # would stop at the first of those instead of the call's own
        # closing paren.
        i = start_m.end()
        depth = 1
        while depth > 0 and i < len(html):
            if html[i] == "(":
                depth += 1
            elif html[i] == ")":
                depth -= 1
            i += 1
        full_call = html[start_m.start():i]
        args = full_call[len("Bodies.polygon("):-1]

        # Bodies.polygon(x, y, sides, radius, options) -- radius is the
        # 4th top-level argument, split on top-level commas only.
        parts = []
        depth = 0
        cur = ""
        for ch in args:
            if ch in "({[":
                depth += 1
            elif ch in ")}]":
                depth -= 1
            if ch == "," and depth == 0:
                parts.append(cur)
                cur = ""
            else:
                cur += ch
        parts.append(cur)
        if len(parts) < 4:
            problems.append(
                f"page '{key}': Bodies.polygon call has fewer than 4 "
                f"args, can't check radius: {full_call[:140]}")
            continue

        radius_expr = parts[3].strip()
        # A ternary like `own?20:PR` passes a naive "does R/PR appear
        # anywhere" check (R shows up in the other branch) while still
        # handing out a bare, un-scaled literal on one path -- that's
        # exactly both bugs we hit. So instead: every standalone numeric
        # literal that sits in a ternary's result branch (after a `?` or
        # `:`, as opposed to before a comparison like `v>=20`) must be
        # directly multiplied with R or PR (e.g. R*1.4), not stand alone.
        bad_literals = []
        for num_m in re.finditer(r"\d+(?:\.\d+)?", radius_expr):
            n_start, n_end = num_m.span()
            before = radius_expr[:n_start]
            after = radius_expr[n_end:]
            scaled_after = bool(re.match(r"\s*\*\s*(R|PR)\b", after))
            scaled_before = bool(re.search(r"(R|PR)\s*\*\s*$", before))
            in_branch = bool(re.search(r"[?:]\s*$", before))
            if in_branch and not scaled_before and not scaled_after:
                bad_literals.append(num_m.group(0))
        if bad_literals:
            problems.append(
                f"page '{key}': radius '{radius_expr}' hands back a bare "
                f"literal ({', '.join(bad_literals)}) on some branch "
                f"instead of scaling R/PR -- {full_call[:140]}")

    return problems


def main():
    data = PAGES_JS.read_text()
    problems = []

    for key in PAGE_KEYS:
        m = re.search(r'"%s":\s*"([^"]*)"' % key, data)
        if not m:
            problems.append(f"page '{key}' not found in pages-data.js")
            continue
        html = base64.b64decode(m.group(1)).decode("utf-8")
        problems.extend(check_page(key, html))

    if problems:
        print("FOUND POSSIBLE STALE RADIUS LITERAL(S):")
        for p in problems:
            print(" -", p)
        sys.exit(1)

    print("ok: every Bodies.polygon radius across "
          f"{', '.join(PAGE_KEYS)} traces back to R/PR")


if __name__ == "__main__":
    main()
