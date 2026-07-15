"""Convert a GitHub Issue Form event into repository content."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml

from .markdown_io import dump_document
from .models import LICENSE, Content
from .validation import (
    Problem,
    find_blocked_words,
    load_blocklist,
    validate_content,
    validate_geojson,
    validate_gpx,
)

HEADING_RE = re.compile(r"^###\s+(.+?)\s*$", re.MULTILINE)


@dataclass(slots=True)
class IngestResult:
    output: Path | None
    problems: list[Problem]
    review_required: bool = False


def parse_issue_form(body: str) -> dict[str, str]:
    matches = list(HEADING_RE.finditer(body))
    fields: dict[str, str] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        value = body[match.end():end].strip()
        if value == "_No response_":
            value = ""
        fenced = re.fullmatch(r"```[^\n]*\n(.*?)\n```", value, re.DOTALL)
        if fenced:
            value = fenced.group(1).strip()
        fields[match.group(1).strip()] = value
    return fields


def _parse_story(value: str) -> tuple[list[dict[str, Any]], list[Problem]]:
    if not value:
        return [], []
    try:
        story = yaml.safe_load(value)
    except yaml.YAMLError as exc:
        return [], [Problem("story", f"YAMLとして不正です: {exc}")]
    if not isinstance(story, list):
        return [], [Problem("story", "ステップの配列で指定してください")]
    errors: list[Problem] = []
    clean: list[dict[str, Any]] = []
    for index, step in enumerate(story):
        if not isinstance(step, dict) or not step.get("title"):
            errors.append(Problem(f"story[{index}]", "titleを持つオブジェクトが必要です"))
            continue
        clean.append(step)
    return clean, errors


def _default_slug(issue: dict[str, Any]) -> str:
    """Create a stable Issue-derived ID when the contributor leaves it blank."""
    created_at = str(issue.get("created_at", ""))
    try:
        created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except ValueError:
        created = datetime.now(UTC)
    issue_number = int(issue.get("number", 0))
    return f"{created:%Y%m%d-%H%M%S}-{issue_number}"


def ingest_event(event_path: Path, root: Path) -> IngestResult:
    event = json.loads(event_path.read_text(encoding="utf-8"))
    issue = event.get("issue", {})
    fields = parse_issue_form(str(issue.get("body", "")))
    mapping = {
        "コンテンツ種別": "type", "タイトル": "title", "概要": "description",
        "地域ID": "region", "記事ID": "slug", "本文": "body", "出典URL": "source",
        "投稿者名": "author", "タグ": "tags", "ライセンス": "license",
        "サムネイルURL": "thumbnail", "GeoJSON": "geojson_data", "GPX": "gpx_data",
        "ストーリー設定": "story_data",
    }
    values = {target: fields.get(label, "").strip() for label, target in mapping.items()}
    author = values["author"] or str(issue.get("user", {}).get("login", ""))
    tags = [tag.strip() for tag in re.split(r"[,、]", values["tags"]) if tag.strip()]
    story, story_errors = _parse_story(values["story_data"])
    today = date.today().isoformat()
    content = Content(
        type=values["type"], title=values["title"], description=values["description"],
        region=values["region"], slug=values["slug"] or _default_slug(issue), body=values["body"],
        source=values["source"], author=author, tags=tags,
        license=values["license"], created=today, updated=today,
        thumbnail=values["thumbnail"], story=story,
    )
    problems = story_errors + validate_content(content)
    blocked = find_blocked_words(
        "\n".join(str(value) for value in values.values()),
        load_blocklist(root / "config" / "blocklist.txt"),
    )
    if blocked:
        problems.append(Problem("NGワード", "管理者確認が必要な語が含まれています"))
        return IngestResult(None, problems, review_required=True)
    if values["geojson_data"]:
        try:
            geojson = json.loads(values["geojson_data"])
            problems.extend(validate_geojson(geojson))
        except json.JSONDecodeError as exc:
            geojson = None
            problems.append(Problem("geojson", f"JSONとして不正です: {exc}"))
    else:
        geojson = None
    if values["gpx_data"]:
        problems.extend(validate_gpx(values["gpx_data"]))
    if problems:
        return IngestResult(None, problems)

    # Both identifiers are restricted by validation, keeping all writes below content/region.
    target = root / "content" / "region" / content.region / content.slug
    if (target / "index.md").exists():
        return IngestResult(None, [Problem("記事ID", "同じ地域に同一の記事IDが既に存在します")])
    target.mkdir(parents=True, exist_ok=True)
    if geojson is not None:
        (target / "data.geojson").write_text(
            json.dumps(geojson, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        content.geojson = "data.geojson"
    if values["gpx_data"]:
        (target / "route.gpx").write_text(values["gpx_data"].strip() + "\n", encoding="utf-8")
        content.gpx = "route.gpx"
    output = target / "index.md"
    output.write_text(dump_document(content), encoding="utf-8")
    _append_log(root, content, int(issue.get("number", 0)))
    return IngestResult(output, [])


def _append_log(root: Path, content: Content, issue_number: int) -> None:
    log = root / "content" / "log.md"
    if not log.exists():
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("# 更新履歴\n\n", encoding="utf-8")
    with log.open("a", encoding="utf-8") as handle:
        handle.write(
            f"- {content.created}: [{content.title}](region/{content.region}/{content.slug}/) "
            f"(Issue #{issue_number})\n"
        )


def write_ci_outputs(result: IngestResult) -> None:
    report = Path(os.environ.get("RUNNER_TEMP", ".")) / "ingest-report.md"
    if result.problems:
        heading = "## 管理者レビューが必要です" if result.review_required else "## 投稿を公開できませんでした"
        report.write_text(
            heading + "\n\n" + "\n".join(f"- `{p.field}`: {p.message}" for p in result.problems)
            + "\n\n修正後、Issue本文を編集してください。\n",
            encoding="utf-8",
        )
    else:
        report.write_text(
            f"## 公開処理が完了しました\n\n生成ファイル: `{result.output}`\n", encoding="utf-8"
        )
    output_file = os.environ.get("GITHUB_OUTPUT")
    if output_file:
        with open(output_file, "a", encoding="utf-8") as handle:
            handle.write(f"valid={'false' if result.problems else 'true'}\n")
            handle.write(f"review_required={'true' if result.review_required else 'false'}\n")
            handle.write(f"report={report}\n")
