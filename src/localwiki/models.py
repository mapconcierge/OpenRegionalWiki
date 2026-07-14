"""Typed content model shared by ingestion and site generation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any


ALLOWED_TYPES = {"region", "article", "geodata", "media", "story"}
LICENSE = "CC-BY-4.0"


@dataclass(slots=True)
class Content:
    type: str
    title: str
    description: str
    region: str
    license: str
    source: str
    author: str
    tags: list[str]
    created: str
    updated: str
    body: str
    slug: str = ""
    geojson: str = ""
    gpx: str = ""
    thumbnail: str = ""
    story: list[dict[str, Any]] = field(default_factory=list)
    source_path: Path | None = None

    @classmethod
    def from_document(
        cls, metadata: dict[str, Any], body: str, source_path: Path | None = None
    ) -> "Content":
        tags = metadata.get("tags", [])
        if isinstance(tags, str):
            tags = [item.strip() for item in tags.split(",") if item.strip()]
        return cls(
            type=str(metadata.get("type", "article")),
            title=str(metadata.get("title", "")),
            description=str(metadata.get("description", "")),
            region=str(metadata.get("region", "")),
            license=str(metadata.get("license", "")),
            source=str(metadata.get("source", "")),
            author=str(metadata.get("author", "")),
            tags=list(tags),
            created=str(metadata.get("created", date.today().isoformat())),
            updated=str(metadata.get("updated", date.today().isoformat())),
            body=body,
            slug=str(metadata.get("slug", source_path.parent.name if source_path else "")),
            geojson=str(metadata.get("geojson", "") or ""),
            gpx=str(metadata.get("gpx", "") or ""),
            thumbnail=str(metadata.get("thumbnail", "") or ""),
            story=list(metadata.get("story", []) or []),
            source_path=source_path,
        )

    def front_matter(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "type": self.type,
            "title": self.title,
            "description": self.description,
            "region": self.region,
            "license": self.license,
            "source": self.source,
            "author": self.author,
            "tags": self.tags,
            "created": self.created,
            "updated": self.updated,
        }
        for key in ("slug", "geojson", "gpx", "thumbnail", "story"):
            value = getattr(self, key)
            if value:
                data[key] = value
        return data

