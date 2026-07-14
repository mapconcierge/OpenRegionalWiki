"""Static-site builder for GitHub Pages."""

from __future__ import annotations

import json
import os
import shutil
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .markdown_io import load_document, render_markdown
from .models import Content
from .validation import validate_content


def _base_path(value: str) -> str:
    value = value.strip().strip("/")
    return f"/{value}" if value else ""


def _content_url(content: Content, base: str) -> str:
    return f"{base}/region/{content.region}/{content.slug}/"


def _asset_url(value: str, content: Content, base: str) -> str:
    if not value or urlsplit(value).scheme:
        return value
    return f"{_content_url(content, base)}{value}"


def build_site(root: Path, output: Path, base_path: str = "") -> None:
    output = output if output.is_absolute() else root / output
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    base = _base_path(base_path)
    template_root = root / "templates"
    env = Environment(
        loader=FileSystemLoader(template_root),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.globals.update(base=base, content_url=lambda item: _content_url(item, base))
    env.globals["site_repository"] = os.environ.get("GITHUB_REPOSITORY", "")
    contents: list[Content] = []
    for path in sorted((root / "content").glob("region/**/index.md")):
        content = load_document(path)
        errors = validate_content(content, path.parent)
        if errors:
            raise ValueError(f"{path}: " + "; ".join(map(str, errors)))
        contents.append(content)

    regions: dict[str, list[Content]] = defaultdict(list)
    for content in contents:
        regions[content.region].append(content)
        target = output / "region" / content.region / content.slug
        target.mkdir(parents=True, exist_ok=True)
        for filename in (content.geojson, content.gpx):
            if filename and not urlsplit(filename).scheme:
                shutil.copy2(content.source_path.parent / filename, target / filename)
        html = env.get_template("article.html").render(
            item=content,
            body_html=render_markdown(content.body),
            geojson_url=_asset_url(content.geojson, content, base),
            gpx_url=_asset_url(content.gpx, content, base),
            thumbnail_url=_asset_url(content.thumbnail, content, base),
            story_json=json.dumps(content.story, ensure_ascii=False),
        )
        (target / "index.html").write_text(html, encoding="utf-8")

    for region, items in regions.items():
        target = output / "region" / region
        target.mkdir(parents=True, exist_ok=True)
        (target / "index.html").write_text(
            env.get_template("region.html").render(region=region, items=items), encoding="utf-8"
        )
    (output / "index.html").write_text(
        env.get_template("home.html").render(items=contents, regions=regions), encoding="utf-8"
    )
    api = [
        {
            "type": item.type, "title": item.title, "description": item.description,
            "region": item.region, "license": item.license, "source": item.source,
            "author": item.author, "tags": item.tags, "updated": item.updated,
            "url": _content_url(item, base),
        }
        for item in contents
    ]
    (output / "index.json").write_text(
        json.dumps(api, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    shutil.copytree(root / "static", output / "assets", dirs_exist_ok=True)
    (output / ".nojekyll").touch()
