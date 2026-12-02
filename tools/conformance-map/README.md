<!--
Copyright 2025-2026, Contributors to the Grid Edge Interoperability &
Security Alliance (GEISA), a Series of LF Projects, LLC

Licensed under the Apache License, Version 2.0. See LICENSE.
-->

# GEISA Conformance Map

The tool extracts requirement candidates from GEISA specification RST for ADM,
API, and LEE. It writes YAML inventories and HTML reports for review. Candidates
are not approved requirements or evidence of conformance-test coverage.

## Setup

```sh
cd ~/work/GEISA/conformance
tools/conformance-map/setup-venv.sh
source tools/conformance-map/.venv/bin/activate
```

A common checkout layout is:

```text
~/work/GEISA/
├── conformance/
└── specification/
    └── schemas/
```

The extractor needs the specification checkout. It does not use the schemas
directory. `--source` can point to a checkout elsewhere.

## Extracting candidates

The tool scans each pillar's top-level file and all RST files under its directory:

| Pillar | Top-level file | Directory |
| --- | --- | --- |
| ADM | `source/adm.rst` | `source/adm/` |
| API | `source/api.rst` | `source/api/` |
| LEE | `source/linux-environment.rst` | `source/lee/` |

With the virtual environment active, run from the conformance root:

```sh
geisa-conformance-map extract-rst \
  --source ../specification \
  --pillar LEE \
  --output build/conformance-map/candidates/lee.yaml

geisa-conformance-map extract-rst \
  --source ../specification \
  --pillar API \
  --output build/conformance-map/candidates/api.yaml

geisa-conformance-map extract-rst \
  --source ../specification \
  --pillar ADM \
  --output build/conformance-map/candidates/adm.yaml

deactivate
```

Generated files under `build/conformance-map/` are ignored by Git and should not
be committed. Counts depend on the specification commit and tool version.
Use a clean v0.9.0 checkout for release comparisons.

Candidates include source paths, sections, approximate lines, and the checkout's
branch, commit, and local-change status. Source spelling, lists, and admonitions
are kept for review. IDs stay the same when the path, line, and text are unchanged.
Table rows have different IDs from the isolated cells they replace.

### Keywords and applicability

Paragraphs and list items match MUST, MUST NOT, SHALL, SHALL NOT, and REQUIRED,
regardless of case. Source capitalization is recorded. A following list can
inherit a single requirement keyword, including through nested lists. Standalone
SHOULD and MAY prose is not extracted.

REQUIRED stays separate from MUST. Uses such as `not required`, `if required`,
`as required`, `where required`, and `required when` are marked as contextual.
They remain visible for wording review but do not pass a requirement level to
child lists or tables. Other REQUIRED matches also need review.

ADM remains one pillar. Explicit roles, scope, and applicability are kept with
their rows and surrounding text. The tool does not infer them from general prose.

### Tables

Supported formats are grid and simple tables, `list-table`, Sphinx `flat-table`
with `cspan`/`rspan`, and CSV tables. Local CSV files must be inside the RST source
root; document-relative and source-root paths are supported. Remote URLs and
paths outside that root are rejected.

Reports keep captions, headers, cells, spans, source locations, and preceding
text. Rows can inherit a single parent requirement or use a level from a column
or caption. Explicit level columns take precedence. Leading Optional or
Conditional qualifiers in information, description, or applicability cells also
override caption and inherited levels. For example, /3608 remains Optional in
the device-management object table.

Optional, MAY, Conditional, and M/O values are kept without making them mandatory.
Each row is extracted once, without duplicate cell candidates. Tables such as
AppID allocation ranges and the LwM2M Object-version baseline are kept as
supporting information without making every row a separate requirement.

### Excluded sections

These sections and their descendants are excluded:

- **Open Questions** in every scanned pillar.
- **Data Distribution for Platform** in `source/adm/data-distribution.rst`,
  including Platform Event Reporting.

Later sibling sections remain included, as do Application Messaging and
application Data Distribution. Draft admonitions alone do not exclude content.
The extraction audit records each exclusion's location and reason.

## Review reports

With the virtual environment active, generate HTML from any pillar inventory:

```sh
python tools/conformance-map/scripts/generate-review-report.py \
  build/conformance-map/candidates/lee.yaml \
  build/conformance-map/candidates/lee-review.html

python tools/conformance-map/scripts/generate-review-report.py \
  build/conformance-map/candidates/adm.yaml \
  build/conformance-map/candidates/adm-review.html
```

Open the reports in a browser. Source links use the recorded commit and line;
local edits may differ from that commit. Reports show parent requirements,
source context, table levels, exclusions, and parser messages. Search and filters
help review the candidates. Review decisions are not saved in these reports.

### Report site

The Pages workflow generates LEE/API reports for v0.9.0 and ADM/API/LEE reports
for current specification main. To generate the same site locally, use clean
checkouts of those references:

```sh
python tools/conformance-map/scripts/generate-review-site.py \
  --specification latest main ../specification ADM,API,LEE \
  --specification 0.9.0 v0.9.0 ../specification-0.9.0 LEE,API \
  --output build/conformance-map/pages \
  --candidates build/conformance-map/candidates
```

Each `--specification` entry gives an output directory name, display ref,
checkout path, and comma-separated pillar list. The script checks source commits,
YAML output, and HTML files. It does not fetch, switch refs, or resolve display
labels. Select the correct checkouts and use fresh output directories to avoid
stale files. An eventual v1.0.0 release needs another checkout and entry.
Local generation does not deploy the site.

## Limitations

This is a Docutils parser, not a full Sphinx build. Some Sphinx roles, directives,
and substitutions remain unresolved. Parser messages are included for review.
General includes, raw content, and network insertion are disabled. The flat-table
adapter handles the demonstrated list/span patterns, not every extension option
or nested table layout.

Source lines may be approximate. CSV links use physical record start lines and
keep the referring RST location. Constraints without keywords, ambiguous parent
requirements, and requirements far from a table need manual review. Keyword
matches and table labels do not settle their meaning or testability.

Registry XML, protobuf, JSON Schema, reviewed requirement IDs, and conformance
test discovery, mapping, and coverage are not implemented.

## Validation

With the development environment active, run from `tools/conformance-map`:

```sh
python -m pytest
black --check src tests scripts
pylint src/geisa_conformance_map
```

For workflow changes, also run `actionlint` on the affected files when available.
These checks cover the tool and its reports, not device conformance.
