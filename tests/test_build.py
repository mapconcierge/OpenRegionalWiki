from pathlib import Path

from localwiki.build import build_site


def test_builds_pages_search_index_and_geodata(tmp_path: Path) -> None:
    root = Path(__file__).parents[1]
    output = tmp_path / "public"
    build_site(root, output, "OpenRegionalWiki")
    article = output / "region" / "tokyo-chiyoda" / "palace-walk" / "index.html"
    assert article.exists()
    assert (article.parent / "data.geojson").exists()
    assert "/OpenRegionalWiki/assets/map.js" in article.read_text(encoding="utf-8")
    assert (output / "index.json").exists()
    assert (output / ".nojekyll").exists()

