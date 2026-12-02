#!/usr/bin/env python3
# Copyright 2026, Contributors to the Grid Edge Interoperability &
# Security Alliance (GEISA), a Series of LF Projects, LLC
#
# Licensed under the Apache License, Version 2.0. See LICENSE.

"""Generate and check review reports for selected specification checkouts."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from html import escape
from pathlib import Path
import re
import runpy

import yaml

from geisa_conformance_map.rst_extract import (
    extract_candidates,
    resolve_source_state,
    write_candidates,
)


def generate_site(specifications: list, output: Path, candidates: Path) -> None:
    """Generate reports from clean checkouts and check the output."""
    render = runpy.run_path(str(Path(__file__).with_name("generate-review-report.py")))[
        "render_report"
    ]
    sections = []
    names = set()
    for name, ref, source_path, pillar_list in specifications:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", name) or name in names:
            raise ValueError(f"invalid or duplicate output name: {name!r}")
        names.add(name)
        source = Path(source_path).resolve()
        state = resolve_source_state(source)
        if not state.commit or state.dirty:
            raise ValueError(
                f"source must be a clean checkout with a Git commit: {source}"
            )
        links = []
        for pillar in dict.fromkeys(pillar_list.upper().split(",")):
            data = extract_candidates(source, pillar)
            path = candidates / name / f"{pillar.lower()}.yaml"
            write_candidates(data, path)
            persisted = yaml.safe_load(path.read_text(encoding="utf-8"))
            if (
                persisted["source"]["commit"] != state.commit
                or persisted["source"]["dirty"]
            ):
                raise ValueError(f"source changed during extraction: {source}")
            report = output / name / f"{pillar.lower()}.html"
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text(render(persisted), encoding="utf-8")
            if not report.stat().st_size or persisted["candidate_count"] != len(
                persisted["candidates"]
            ):
                raise ValueError(f"invalid report/candidate output: {report}")
            links.append(
                f'<li><a href="{escape(name)}/{pillar.lower()}.html">'
                f"{pillar} review report</a></li>"
            )
        if resolve_source_state(source) != state:
            raise ValueError(f"source changed during generation: {source}")
        sections.append(
            f"<h2>{escape(name)}</h2><p>Ref <code>{escape(ref)}</code><br>"
            f"Commit <code>{state.commit}</code></p><ul>{''.join(links)}</ul>"
        )
    output.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (output / "index.html").write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>GEISA Conformance Map Review</title><style>"
        "body{font-family:system-ui,sans-serif;line-height:1.5;margin:0}"
        "main{max-width:48rem;margin:auto;padding:2rem 1rem}code{overflow-wrap:anywhere}"
        "</style></head><body><main><h1>GEISA Conformance Map Review</h1>"
        f'<p>Generated: <time>{generated}</time> UTC</p>{"".join(sections)}'
        "<p>Specification requirement candidates for review. Internal use only.</p>"
        "</main></body></html>",
        encoding="utf-8",
    )
    (output / ".nojekyll").touch()


def main() -> int:
    """Generate reports for each selected source and pillar."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--specification",
        action="append",
        nargs=4,
        required=True,
        metavar=("NAME", "REF", "PATH", "PILLARS"),
        help="repeat for each source; PILLARS is comma-separated",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, required=True)
    args = parser.parse_args()
    try:
        generate_site(args.specification, args.output, args.candidates)
    except (ValueError, FileNotFoundError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
