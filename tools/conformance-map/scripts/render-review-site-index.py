#!/usr/bin/env python3
# Copyright 2025-2026, Contributors to the Grid Edge Interoperability &
# Security Alliance (GEISA), a Series of LF Projects, LLC
#
# Licensed under the Apache License, Version 2.0. See LICENSE.

# Adapted from geisa/specification .github/scripts/render-spec-site-index.py
# at commit 1e14f3d9f43961883e0a658706e8aeb4c5cf3cfd.

"""Render the conformance-map release landing page."""

from datetime import datetime, timezone
import html
import re

SEMVER_RE = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<prerelease>[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*))?"
    r"(?:\+(?P<build>[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*))?$"
)


def parse_semver(version: str) -> dict | None:
    match = SEMVER_RE.fullmatch(version)
    if not match:
        return None
    prerelease = match.group("prerelease")
    return {
        "major": int(match.group("major")),
        "minor": int(match.group("minor")),
        "patch": int(match.group("patch")),
        "prerelease": prerelease.split(".") if prerelease else [],
    }


def compare_prerelease_identifiers(left: str, right: str) -> int:
    left_numeric = left.isdigit()
    right_numeric = right.isdigit()
    if left_numeric and right_numeric:
        return (int(left) > int(right)) - (int(left) < int(right))
    if left_numeric != right_numeric:
        return -1 if left_numeric else 1
    return (left > right) - (left < right)


def compare_semver(left_version: str, right_version: str) -> int:
    left = parse_semver(left_version)
    right = parse_semver(right_version)
    if left is None or right is None:
        return (left_version > right_version) - (left_version < right_version)

    for field in ("major", "minor", "patch"):
        if left[field] != right[field]:
            return (left[field] > right[field]) - (left[field] < right[field])

    left_prerelease = left["prerelease"]
    right_prerelease = right["prerelease"]
    if not left_prerelease and not right_prerelease:
        return 0
    if not left_prerelease:
        return 1
    if not right_prerelease:
        return -1

    for left_identifier, right_identifier in zip(left_prerelease, right_prerelease):
        compare_result = compare_prerelease_identifiers(
            left_identifier, right_identifier
        )
        if compare_result != 0:
            return compare_result

    return (len(left_prerelease) > len(right_prerelease)) - (
        len(left_prerelease) < len(right_prerelease)
    )


def compare_releases(left: dict, right: dict) -> int:
    return compare_semver(left["version"], right["version"])


def release_label(release: dict) -> str:
    version = release["version"]
    match = SEMVER_RE.fullmatch(version)
    if (match and int(match.group("major")) == 0) or version.endswith("-DRAFT"):
        return "Draft Release"
    if is_prerelease(release):
        return "Prerelease"
    return "Release"


def is_prerelease(release: dict) -> bool:
    match = SEMVER_RE.fullmatch(release["version"])
    return bool(release.get("prerelease")) or bool(match and match.group("prerelease"))


def parse_iso8601(timestamp: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed


def format_release_date(release: dict) -> str | None:
    published_at = release.get("published_at")
    if not published_at:
        return None
    published_dt = parse_iso8601(published_at)
    if published_dt is None:
        return None
    return f"Published: {published_dt.strftime('%B')} {published_dt.day}, {published_dt.year}"


def format_latest_build_time(latest_built_at: str | None) -> str | None:
    if not latest_built_at:
        return None
    built_dt = parse_iso8601(latest_built_at)
    if built_dt is None:
        raise ValueError(
            f"latest build timestamp must include timezone offset or Z: {latest_built_at}"
        )
    built_dt = built_dt.astimezone(timezone.utc)
    return (
        f"Built: {built_dt.strftime('%B')} {built_dt.day}, {built_dt.year} "
        f"at {built_dt.strftime('%H:%M')} UTC"
    )


def report_links(release: dict) -> str:
    name = html.escape(release["name"])
    return "\n                ".join(
        f'<a class="button secondary" href="./{name}/{pillar.lower()}.html">{pillar}</a>'
        for pillar in release["pillars"]
    )


def source_markup(release: dict) -> str:
    ref = html.escape(release["ref"])
    commit = html.escape(release["commit"])
    return f"""
          <p>
            Source: <code>{ref}</code><br>
            Commit: <a href="https://github.com/geisa/specification/commit/{commit}"><code>{commit}</code></a>
          </p>
    """.strip()


def render_current_panel(release: dict | None) -> str:
    if release is None:
        return """
        <section class="panel">
          <div class="section-label">Current published release</div>
          <h2>No published GEISA release yet</h2>
        </section>
        """.strip()

    return f"""
        <section class="panel">
          <div class="section-label">Current published release</div>
          <h2>GEISA {html.escape(release["version"])} {html.escape(release_label(release))}</h2>
          <p>{html.escape(format_release_date(release) or "")}</p>
          {source_markup(release)}
          <div class="actions">
                {report_links(release)}
                <a class="button secondary" href="{html.escape(release["html_url"])}">GitHub release</a>
          </div>
        </section>
    """.strip()


def build_release_items(releases: list[dict]) -> str:
    if not releases:
        return '<li class="release-item">No published releases yet.</li>'

    items = []
    for release in releases:
        items.append(f"""
            <li class="release-item">
              <div>
                <strong>GEISA {html.escape(release["version"])}</strong>
                <p>{html.escape(release_label(release))}. {html.escape(format_release_date(release) or "")}</p>
                {source_markup(release)}
              </div>
              <div class="release-links">
                {report_links(release)}
                <a href="{html.escape(release["html_url"])}">GitHub release</a>
              </div>
            </li>
            """.strip())
    return "\n".join(items)


def render_html(
    releases: list[dict],
    latest: dict | None,
    latest_built_at: str,
    *,
    checkouts: list[dict] | None = None,
) -> str:
    if checkouts is not None:
        sections = "\n\n".join(f"""
        <section class="panel">
          <div class="section-label">Specification checkout</div>
          <h2>{html.escape(checkout["name"])}</h2>
          {source_markup(checkout)}
          <div class="actions">
                {report_links(checkout)}
          </div>
        </section>
            """.strip() for checkout in checkouts)
    else:
        current_panel = render_current_panel(releases[0] if releases else None)
        release_items = build_release_items(releases)
        sections = f"""
        {current_panel}

        <section class="panel">
          <div class="section-label">Latest development draft</div>
          <h2>Current unreleased draft</h2>
          <p>Generated from specification <code>main</code> on each publication.</p>
          <p>{html.escape(format_latest_build_time(latest_built_at) or "")}</p>
          {source_markup(latest)}
          <div class="actions">
                {report_links(latest)}
          </div>
        </section>

        <section class="panel">
          <div class="section-label">Available releases</div>
          <h2>Published versions</h2>
          <ul class="release-list">
            {release_items}
          </ul>
        </section>
        """.strip()

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>GEISA Conformance Map Review</title>
  <style>
    :root {{
      color-scheme: light;
      --geisa-blue: #1f5f99;
      --geisa-blue-dark: #16456f;
      --geisa-green: #00a885;
      --text: #1f2933;
      --muted: #52606d;
      --border: #d9e2ec;
      --background: #f5f7fa;
      --card: #ffffff;
      --accent-bg: #eef7f4;
    }}

    * {{
      box-sizing: border-box;
    }}

    body {{
      margin: 0;
      background: var(--background);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      line-height: 1.5;
    }}

    main {{
      max-width: 1100px;
      margin: 0 auto;
      padding: 48px 32px;
    }}

    .hero {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 18px;
      box-shadow: 0 16px 40px rgba(31, 41, 51, 0.08);
      padding: clamp(32px, 5vw, 56px);
    }}

    .eyebrow {{
      color: var(--geisa-blue);
      font-size: 0.82rem;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
    }}

    h1 {{
      margin: 0.2em 0 0;
      color: var(--geisa-blue-dark);
      font-size: clamp(2rem, 5vw, 3.2rem);
      line-height: 1.05;
    }}

    h2 {{
      margin: 6px 0 8px;
      color: var(--geisa-blue-dark);
      font-size: clamp(1.45rem, 3vw, 2.1rem);
    }}

    .summary,
    .panel p,
    .release-item p,
    footer {{
      color: var(--muted);
    }}

    .summary {{
      font-size: 1.1rem;
      max-width: none;
    }}

    .sections {{
      display: grid;
      gap: 22px;
      margin-top: 32px;
    }}

    .panel {{
      padding: 22px 24px;
      background: var(--accent-bg);
      border: 1px solid rgba(0, 168, 133, 0.35);
      border-left: 6px solid var(--geisa-green);
      border-radius: 14px;
    }}

    .section-label {{
      color: var(--geisa-blue-dark);
      font-size: 0.82rem;
      font-weight: 800;
      letter-spacing: 0.08em;
      text-transform: uppercase;
    }}

    .actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      margin-top: 18px;
    }}

    a.button {{
      display: inline-block;
      padding: 12px 18px;
      border-radius: 10px;
      color: #ffffff;
      background: var(--geisa-blue);
      font-weight: 700;
      text-decoration: none;
    }}

    a.button.secondary {{
      color: var(--geisa-blue-dark);
      background: #e6f0f8;
    }}

    a.button:hover {{
      background: var(--geisa-blue-dark);
    }}

    a.button.secondary:hover {{
      color: #ffffff;
    }}

    .release-list {{
      list-style: none;
      margin: 18px 0 0;
      padding: 0;
      display: grid;
      gap: 14px;
    }}

    .release-item {{
      display: flex;
      justify-content: space-between;
      gap: 20px;
      padding: 16px;
      background: #fbfcfd;
      border: 1px solid var(--border);
      border-radius: 12px;
    }}

    .release-links {{
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: flex-start;
    }}

    .release-links a {{
      color: var(--geisa-blue-dark);
      font-weight: 700;
      text-decoration: none;
    }}

    footer {{
      margin-top: 28px;
      font-size: 0.9rem;
    }}

    @media (max-width: 720px) {{
      .release-item {{
        flex-direction: column;
      }}
    }}

    code {{
      overflow-wrap: anywhere;
    }}
    .release-item > div {{
      min-width: 0;
    }}
  </style>
</head>
<body>
  <main>
    <section class="hero">
      <div class="eyebrow">Grid Edge Interoperability &amp; Security Alliance</div>
      <h1>GEISA Conformance Map Review</h1>
      <p class="summary">
        Specification requirement candidates for review. Internal use only.
        Candidates are not approved requirements or evidence of conformance-test coverage.
      </p>

      <div class="sections">
        {sections}
      </div>

      <footer>
        Reports are generated using the current extractor against each specification version.
      </footer>
    </section>
  </main>
</body>
</html>
"""
