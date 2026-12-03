# Copyright 2026, Contributors to the Grid Edge Interoperability &
# Security Alliance (GEISA), a Series of LF Projects, LLC
#
# Licensed under the Apache License, Version 2.0. See LICENSE.

"""Docutils table adapters and table data for review."""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

from docutils import nodes
from docutils.parsers.rst import directives, roles
from docutils.parsers.rst.directives.tables import CSVTable, ListTable
from docutils.statemachine import StringList


# Docutils role callbacks require this exact signature.
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _span_role(name, rawtext, text, lineno, inliner, options=None, content=None):
    """Retain Sphinx flat-table span markers without rendering their text."""
    del options, content
    if not text.isdecimal():
        message = inliner.reporter.error(
            "Table spans must be nonnegative integers", line=lineno
        )
        return [inliner.problematic(rawtext, rawtext, message)], [message]
    marker = nodes.inline(rawtext, "", **{name: int(text)})
    return [marker], []


class FlatTable(ListTable):
    """Parse the two-level flat-table list, including cspan/rspan markers."""

    def run(self):  # pylint: disable=too-many-locals
        container = nodes.Element()
        self.state.nested_parse(self.content, self.content_offset, container)
        if len(container) != 1 or not isinstance(container[0], nodes.bullet_list):
            return [
                self.reporter.error(
                    "flat-table requires a two-level bullet list", line=self.lineno
                )
            ]
        table = nodes.table()
        table.source, table.line = self.state_machine.get_source_and_line(self.lineno)
        title, messages = self.make_title()
        if title:
            table += title
        rows = []
        width = 0
        spanning = []
        for item in container[0]:
            if len(item) != 1 or not isinstance(item[0], nodes.bullet_list):
                return [
                    self.reporter.error(
                        "flat-table row requires a cell list", line=item.line
                    )
                ]
            row = nodes.row()
            row_width = 0
            for cell in item[0]:
                entry = nodes.entry()
                entry.source, entry.line = cell.source, cell.line
                entry.extend(cell.children)
                for marker in list(entry.findall(nodes.inline)):
                    for role, attribute in (
                        ("cspan", "morecols"),
                        ("rspan", "morerows"),
                    ):
                        if role in marker:
                            entry[attribute] = marker[role]
                    if "cspan" in marker or "rspan" in marker:
                        marker.parent.remove(marker)
                row += entry
                row_width += 1 + entry.get("morecols", 0)
            # Carry-over cells occupy columns even though absent from this row's list.
            width = max(width, row_width + sum(columns for _, columns in spanning))
            spanning = [
                (remaining - 1, columns)
                for remaining, columns in spanning
                if remaining > 1
            ] + [
                (entry["morerows"], entry.get("morecols", 0) + 1)
                for entry in row
                if entry.get("morerows")
            ]
            rows.append(row)
        group = nodes.tgroup(cols=width)
        table += group
        for _ in range(width):
            group += nodes.colspec(colwidth=1)
        head_count = self.options.get("header-rows", 0)
        if head_count:
            group += nodes.thead("", *rows[:head_count])
        group += nodes.tbody("", *rows[head_count:])
        return [table, *messages]


class LocalCSVTable(CSVTable):
    """Allow only local CSV source files confined to the selected RST root."""

    def run(self):
        if "url" in self.options:
            return [
                self.reporter.warning(
                    "Remote CSV tables are not extracted", line=self.lineno
                )
            ]
        filename = self.options.pop("file", None)
        source_file = None
        if filename is not None:
            root = Path(self.state.document.settings.geisa_source_root).resolve()
            current = Path(self.state.document.current_source).parent
            source_file = (
                root / filename.lstrip("/")
                if filename.startswith("/")
                else current / filename
            ).resolve()
            if not source_file.is_relative_to(root) or source_file.suffix != ".csv":
                return [
                    self.reporter.error(
                        "CSV source must be within the RST root", line=self.lineno
                    )
                ]
            try:
                self.content = StringList(
                    source_file.read_text(encoding="utf-8").splitlines(),
                    source=str(source_file),
                )
            except OSError as error:
                return [self.reporter.error(str(error), line=self.lineno)]
        result = super().run()
        tables = [node for node in result if isinstance(node, nodes.table)]
        if tables:
            self._set_csv_locations(tables, source_file)
        return result

    def _set_csv_locations(self, tables, source_file):
        """Restore physical CSV row lines lost by the Docutils table builder."""
        reader = csv.reader(
            (line + "\n" for line in self.content),
            dialect=self.DocutilsDialect(self.options),
        )
        row_lines = []
        previous = 0
        for _ in reader:
            row_lines.append(previous + 1)
            previous = reader.line_num
        option_headers = len(self.process_header_option()[0])
        for node in tables:
            if source_file:
                node["csv_source"] = str(source_file)
            rows = list(node.findall(nodes.row))[option_headers:]
            for row, line in zip(rows, row_lines):
                row.line = line if source_file else self.content_offset + line
                row.source = str(source_file) if source_file else node.source
                for child in row.findall():
                    child.line, child.source = row.line, row.source


def register_table_directives() -> None:
    """Register the small table adapters; includes/raw/network stay disabled."""
    directives.register_directive("flat-table", FlatTable)
    directives.register_directive("csv-table", LocalCSVTable)
    roles.register_local_role("cspan", _span_role)
    roles.register_local_role("rspan", _span_role)


def ancestor(node: nodes.Node, kind: type) -> nodes.Node | None:
    """Find the nearest ancestor of a given Docutils node type."""
    current = node.parent
    while current is not None:
        if isinstance(current, kind):
            return current
        current = current.parent
    return None


def preceding_context(table: nodes.table) -> nodes.paragraph | None:
    """Find an introducing paragraph across consecutive tables/layout markers."""
    for sibling in reversed(table.parent.children[: table.parent.index(table)]):
        if isinstance(
            sibling, (nodes.comment, nodes.target, nodes.system_message, nodes.table)
        ):
            continue
        if isinstance(sibling, nodes.paragraph):
            if re.fullmatch(r"\|[^|]+\|", sibling.astext().strip()):
                continue
            if all(
                isinstance(child, nodes.substitution_reference)
                or isinstance(child, nodes.Text)
                and not child.astext().strip()
                for child in sibling.children
            ):
                continue
            return sibling
        break
    return None


def _line(node: nodes.Node) -> int | None:
    """Locate a row/cell's first source-bearing descendant."""
    return node.line or next(
        (child.line for child in node.findall() if child.line), None
    )


def serialize_table(  # pylint: disable=too-many-locals
    table: nodes.table, root: Path
) -> dict[str, Any]:
    """Preserve ordered headers, rows, spans and exact cell text for review."""
    header_rows = []
    rows = []
    group = next(table.findall(nodes.tgroup))
    width = group["cols"]
    pending: dict[int, tuple[int, dict[str, Any]]] = {}
    for row in table.findall(nodes.row):
        if ancestor(row, nodes.table) is not table:
            continue
        cells: list[dict[str, Any] | None] = [None] * width
        next_pending = {}
        for column, (remaining, cell) in pending.items():
            cells[column] = {**cell, "continued": True}
            if remaining > 1:
                next_pending[column] = (remaining - 1, cell)
        column = 0
        for entry in row.children:
            while column < width and cells[column] is not None:
                column += 1
            value = {
                "text": " ".join(entry.astext().split()),
                "line": _line(entry),
                "colspan": entry.get("morecols", 0) + 1,
                "rowspan": entry.get("morerows", 0) + 1,
            }
            for offset in range(value["colspan"]):
                position = column + offset
                if position >= width:
                    break
                cells[position] = {**value, "continued": offset > 0}
                if value["rowspan"] > 1:
                    next_pending[position] = (value["rowspan"] - 1, value)
            column += value["colspan"]
        pending = next_pending
        record = {
            "cells": [cell or {"text": "", "line": None} for cell in cells],
            "line": _line(row) or table.line,
        }
        (header_rows if ancestor(row, nodes.thead) else rows).append(record)
    caption = next(
        (child.astext() for child in table.children if isinstance(child, nodes.title)),
        None,
    )
    headers = [cell["text"] for cell in header_rows[-1]["cells"]] if header_rows else []
    result = {
        "caption": caption,
        "headers": headers,
        "header_rows": header_rows,
        "rows": rows,
        "line": table.line,
    }
    if "csv_source" in table:
        result["data_source"] = (
            Path(table["csv_source"]).relative_to(root.parent).as_posix()
        )
    return result
