"""Validation policy for submitted and repository content."""

from __future__ import annotations

import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from .models import ALLOWED_TYPES, LICENSE, Content

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DEFAULT_BLOCKLIST = ("差別語サンプル", "違法コンテンツサンプル")
GEOMETRY_TYPES = {
    "Point", "MultiPoint", "LineString", "MultiLineString", "Polygon", "MultiPolygon",
}


def _position(value: Any) -> bool:
    return (
        isinstance(value, list) and len(value) >= 2
        and all(isinstance(number, (int, float)) and not isinstance(number, bool) for number in value)
        and -180 <= value[0] <= 180 and -90 <= value[1] <= 90
    )


def _geometry_coordinates(kind: str, coordinates: Any) -> str | None:
    """Return an error for common RFC 7946 coordinate-shape violations."""
    if kind == "Point":
        return None if _position(coordinates) else "Pointは有効な[経度, 緯度]が必要です"
    if kind in {"MultiPoint", "LineString"}:
        minimum = 2 if kind == "LineString" else 1
        if not isinstance(coordinates, list) or len(coordinates) < minimum or not all(_position(p) for p in coordinates):
            return f"{kind}の座標配列が不正です"
        return None
    if kind in {"MultiLineString", "Polygon"}:
        if not isinstance(coordinates, list) or not coordinates:
            return f"{kind}の座標配列が不正です"
        for line in coordinates:
            if not isinstance(line, list) or len(line) < (4 if kind == "Polygon" else 2) or not all(_position(p) for p in line):
                return f"{kind}の座標配列が不正です"
            if kind == "Polygon" and line[0] != line[-1]:
                return "Polygonの各リングは始点と終点を一致させてください"
        return None
    if kind == "MultiPolygon":
        if not isinstance(coordinates, list) or not coordinates:
            return "MultiPolygonの座標配列が不正です"
        for polygon in coordinates:
            error = _geometry_coordinates("Polygon", polygon)
            if error:
                return error
    return None


@dataclass(frozen=True, slots=True)
class Problem:
    field: str
    message: str

    def __str__(self) -> str:
        return f"{self.field}: {self.message}"


def valid_url(value: str, allow_relative: bool = False) -> bool:
    if not value:
        return True
    if allow_relative and not urllib.parse.urlsplit(value).scheme:
        return not value.startswith(("//", "/")) and ".." not in Path(value).parts
    parsed = urllib.parse.urlsplit(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def validate_geojson(data: Any) -> list[Problem]:
    errors: list[Problem] = []
    if not isinstance(data, dict):
        return [Problem("geojson", "JSONオブジェクトではありません")]
    kind = data.get("type")
    if kind == "FeatureCollection":
        features = data.get("features")
        if not isinstance(features, list):
            return [Problem("geojson", "FeatureCollection.featuresは配列が必要です")]
        for index, feature in enumerate(features):
            errors.extend(validate_geojson(feature))
            if errors:
                errors[-1] = Problem(f"geojson.features[{index}]", errors[-1].message)
    elif kind == "Feature":
        geometry = data.get("geometry")
        if geometry is not None:
            errors.extend(validate_geojson(geometry))
    elif kind in GEOMETRY_TYPES:
        if "coordinates" not in data or not isinstance(data["coordinates"], list):
            errors.append(Problem("geojson", f"{kind}.coordinatesは配列が必要です"))
        else:
            error = _geometry_coordinates(kind, data["coordinates"])
            if error:
                errors.append(Problem("geojson", error))
    elif kind == "GeometryCollection":
        geometries = data.get("geometries")
        if not isinstance(geometries, list):
            errors.append(Problem("geojson", "GeometryCollection.geometriesは配列が必要です"))
        else:
            for geometry in geometries:
                errors.extend(validate_geojson(geometry))
    else:
        errors.append(Problem("geojson", f"未対応のtypeです: {kind!r}"))
    return errors


def validate_gpx(text: str) -> list[Problem]:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        return [Problem("gpx", f"XMLとして不正です: {exc}")]
    if root.tag.rsplit("}", 1)[-1] != "gpx":
        return [Problem("gpx", "ルート要素はgpxである必要があります")]
    return []


def find_blocked_words(text: str, words: Iterable[str]) -> list[str]:
    lowered = text.casefold()
    return [word for word in words if word.casefold() in lowered]


def load_blocklist(path: Path | None = None) -> tuple[str, ...]:
    if path and path.exists():
        return tuple(
            line.strip() for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        )
    return DEFAULT_BLOCKLIST


def validate_content(content: Content, content_dir: Path | None = None) -> list[Problem]:
    errors: list[Problem] = []
    for field in ("title", "description", "region", "source", "author", "created", "updated"):
        if not getattr(content, field).strip():
            errors.append(Problem(field, "必須項目です"))
    if content.type not in ALLOWED_TYPES:
        errors.append(Problem("type", f"{sorted(ALLOWED_TYPES)} のいずれかを指定してください"))
    if content.license != LICENSE:
        errors.append(Problem("license", f"{LICENSE} への同意が必要です"))
    if content.slug and not SLUG_RE.fullmatch(content.slug):
        errors.append(Problem("slug", "小文字英数字と単一ハイフンのみ使用できます"))
    if content.region and not SLUG_RE.fullmatch(content.region):
        errors.append(Problem("region", "小文字英数字と単一ハイフンのみ使用できます"))
    for field in ("source", "thumbnail"):
        value = getattr(content, field)
        if value and not valid_url(value, allow_relative=field == "thumbnail"):
            errors.append(Problem(field, "http(s) URL、または許可された相対パスではありません"))
    for field in ("geojson", "gpx"):
        value = getattr(content, field)
        if value and not valid_url(value, allow_relative=True):
            errors.append(Problem(field, "安全な相対パスまたはhttp(s) URLを指定してください"))
    if content_dir:
        if content.geojson and valid_url(content.geojson, allow_relative=True) and not urllib.parse.urlsplit(content.geojson).scheme:
            path = content_dir / content.geojson
            if not path.is_file():
                errors.append(Problem("geojson", "参照ファイルが見つかりません"))
            else:
                try:
                    errors.extend(validate_geojson(json.loads(path.read_text(encoding="utf-8"))))
                except json.JSONDecodeError as exc:
                    errors.append(Problem("geojson", f"JSONとして不正です: {exc}"))
        if content.gpx and not urllib.parse.urlsplit(content.gpx).scheme:
            path = content_dir / content.gpx
            if not path.is_file():
                errors.append(Problem("gpx", "参照ファイルが見つかりません"))
            else:
                errors.extend(validate_gpx(path.read_text(encoding="utf-8")))
    return errors
