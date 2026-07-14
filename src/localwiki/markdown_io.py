"""Safe YAML front matter and Markdown handling."""

from __future__ import annotations

import re
from pathlib import Path

import bleach
import markdown
import yaml

from .models import Content

ALLOWED_TAGS = set(bleach.sanitizer.ALLOWED_TAGS) | {
    "article", "aside", "blockquote", "br", "code", "div", "h1", "h2", "h3",
    "h4", "h5", "hr", "img", "p", "pre", "section", "span", "table", "tbody",
    "td", "th", "thead", "tr",
}
ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "rel"],
    "img": ["src", "alt", "title", "loading"],
    "code": ["class"],
}


def parse_document(text: str, source_path: Path | None = None) -> Content:
    match = re.match(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", text, re.DOTALL)
    if not match:
        raise ValueError("YAML Front Matter（--- で囲まれた部分）がありません")
    metadata = yaml.safe_load(match.group(1)) or {}
    if not isinstance(metadata, dict):
        raise ValueError("Front MatterはYAMLオブジェクトである必要があります")
    return Content.from_document(metadata, match.group(2).strip(), source_path)


def load_document(path: Path) -> Content:
    return parse_document(path.read_text(encoding="utf-8"), path)


def dump_document(content: Content) -> str:
    yaml_text = yaml.safe_dump(
        content.front_matter(), allow_unicode=True, sort_keys=False, default_flow_style=False
    ).strip()
    return f"---\n{yaml_text}\n---\n\n{content.body.strip()}\n"


def render_markdown(value: str) -> str:
    rendered = markdown.markdown(value, extensions=["extra", "sane_lists"])
    return bleach.clean(
        rendered,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols={"http", "https", "mailto"},
        strip=True,
    )

