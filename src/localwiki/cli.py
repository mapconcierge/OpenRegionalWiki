"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .build import build_site
from .ingest import ingest_event, write_ci_outputs
from .markdown_io import load_document
from .validation import load_blocklist, find_blocked_words, validate_content


def main() -> int:
    parser = argparse.ArgumentParser(prog="orw")
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="静的サイトを生成")
    build.add_argument("--root", type=Path, default=Path.cwd())
    build.add_argument("--output", type=Path, default=Path("public"))
    build.add_argument("--base-path", default="")
    ingest = sub.add_parser("ingest", help="Issueイベントを取り込む")
    ingest.add_argument("event", type=Path)
    ingest.add_argument("--root", type=Path, default=Path.cwd())
    check = sub.add_parser("validate", help="全コンテンツを検証")
    check.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()

    if args.command == "build":
        build_site(args.root.resolve(), args.output, args.base_path)
        return 0
    if args.command == "ingest":
        result = ingest_event(args.event, args.root.resolve())
        write_ci_outputs(result)
        for problem in result.problems:
            print(problem, file=sys.stderr)
        return 1 if result.problems else 0
    problems = []
    blocklist = load_blocklist(args.root / "config" / "blocklist.txt")
    for path in sorted((args.root / "content").glob("region/**/index.md")):
        content = load_document(path)
        problems.extend((path, p) for p in validate_content(content, path.parent))
        problems.extend((path, f"NGワード: {word}") for word in find_blocked_words(content.body, blocklist))
    for path, problem in problems:
        print(f"{path}: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
