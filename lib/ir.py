"""Intermediate representation (IR) for the generated documentation page.

The OpenAPI spec is parsed once into this small set of block/run types
(build_ir.py), then rendered by two independent backends:
  - render_storage.py -> Confluence storage format (XHTML + ac: macros)
  - render_html.py    -> standalone, styled HTML for local preview
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Union


@dataclass
class Run:
    text: str
    kind: str = "text"  # text | bold | code | badge | link
    color: Optional[str] = None  # badge colour name (Green/Blue/Yellow/Purple/Red/Grey)
    href: Optional[str] = None  # link target


Runs = List[Run]


def text(s: str) -> Run:
    return Run(s)


def bold(s: str) -> Run:
    return Run(s, "bold")


def code(s: str) -> Run:
    return Run(s, "code")


def badge(s: str, color: str) -> Run:
    return Run(s, "badge", color=color)


def link(s: str, href: str) -> Run:
    return Run(s, "link", href=href)


@dataclass
class Heading:
    level: int
    runs: Runs


@dataclass
class Paragraph:
    runs: Runs


@dataclass
class BulletList:
    items: List[Runs]


@dataclass
class Table:
    headers: List[str]
    rows: List[List[Runs]]


@dataclass
class CodeBlock:
    text: str
    language: str = "json"


@dataclass
class Expand:
    title: str
    blocks: List["Block"] = field(default_factory=list)


@dataclass
class Panel:
    blocks: List["Block"] = field(default_factory=list)
    kind: str = "info"  # info | note | warning | success
    title: Optional[str] = None


@dataclass
class Divider:
    pass


@dataclass
class TOC:
    pass


Block = Union[Heading, Paragraph, BulletList, Table, CodeBlock, Expand, Panel, Divider, TOC]
