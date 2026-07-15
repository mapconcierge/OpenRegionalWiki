import json
from pathlib import Path

from localwiki.ingest import ingest_event, parse_issue_form
from localwiki.markdown_io import render_markdown
from localwiki.models import Content
from localwiki.validation import validate_content, validate_geojson, validate_gpx


def test_issue_form_parser_unwraps_rendered_code_block() -> None:
    fields = parse_issue_form("### タイトル\n散歩道\n\n### GeoJSON\n```json\n{\"type\":\"Point\",\"coordinates\":[1,2]}\n```")
    assert fields["タイトル"] == "散歩道"
    assert fields["GeoJSON"].startswith("{")


def test_rejects_unsafe_region_path() -> None:
    item = Content("article", "a", "b", "../../tmp", "CC-BY-4.0", "https://example.com", "me", [], "2026-01-01", "2026-01-01", "body", slug="safe")
    assert any(problem.field == "region" for problem in validate_content(item))


def test_geojson_and_gpx_validation() -> None:
    assert not validate_geojson({"type": "Point", "coordinates": [139, 35]})
    assert validate_geojson({"type": "Point"})
    assert validate_geojson({"type": "Point", "coordinates": [999, 35]})
    assert validate_geojson({"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1]]]})
    assert not validate_gpx('<?xml version="1.0"?><gpx version="1.1"></gpx>')
    assert validate_gpx("<not-gpx />")


def test_html_is_sanitized() -> None:
    html = render_markdown('[safe](https://example.com)<script>alert(1)</script><img src="javascript:alert(2)">')
    assert "<script" not in html
    assert "javascript:" not in html


def test_ingest_writes_okf_content(tmp_path: Path) -> None:
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "blocklist.txt").write_text("blocked\n", encoding="utf-8")
    body = """### コンテンツ種別
article
### タイトル
川辺の散歩
### 概要
地域の散歩コース
### 地域ID
test-region
### 記事ID
_No response_
### 本文
安全な本文です。
### 出典URL
_No response_
### 投稿者名
Tester
### タグ
散歩, 川
### ライセンス
CC-BY-4.0
### サムネイルURL
_No response_
### GeoJSON
```json
{"type":"Point","coordinates":[139,35]}
```
### GPX
_No response_
### ストーリー設定
_No response_
"""
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"issue": {"number": 7, "created_at": "2026-07-15T03:04:05Z", "body": body, "user": {"login": "tester"}}}), encoding="utf-8")
    result = ingest_event(event, tmp_path)
    assert not result.problems
    assert result.output and result.output.exists()
    assert result.output.parent.name == "20260715-030405-7"
    assert (result.output.parent / "data.geojson").exists()
    assert "license: CC-BY-4.0" in result.output.read_text(encoding="utf-8")
    assert "source: ''" in result.output.read_text(encoding="utf-8")
