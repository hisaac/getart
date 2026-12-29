from __future__ import annotations

import argparse
import sys
import webbrowser
from collections.abc import Sequence
from dataclasses import asdict
from urllib.parse import urlparse

from .core import (
    ArtworkAssets,
    GetArtError,
    InvalidURLError,
    fetch_artwork_assets,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch high-quality Apple Music artwork and motion assets."
    )
    parser.add_argument("urls", nargs="+", help="Apple Music URLs to inspect.")
    parser.add_argument(
        "--print-only",
        action="store_true",
        help="Print discovered URLs without opening them in a browser.",
    )
    return parser


def validate_url(candidate: str) -> None:
    parsed = urlparse(candidate)
    if not parsed.scheme or not parsed.netloc:
        raise InvalidURLError(f"Invalid URL provided: {candidate!r}")


def normalize_url(candidate: str) -> str:
    parsed = urlparse(candidate)
    if parsed.netloc.startswith("beta.") and len(parsed.netloc) > len("beta."):
        netloc = parsed.netloc[len("beta.") :]
        normalized = parsed._replace(netloc=netloc)
        return normalized.geturl()
    return candidate


def _open_asset(asset_url: str) -> None:
    try:
        webbrowser.open(asset_url)
    except webbrowser.Error:
        # Failing to open the browser shouldn't abort the CLI.
        pass


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args_list = list(argv) if argv is not None else sys.argv[1:]
    if not args_list:
        parser.print_help()
        return 0
    args = parser.parse_args(args_list)

    status = 0
    for url in args.urls:
        if len(args.urls) > 1:
            print(url)
        status = max(status, _process_url(url, args.print_only))
    return status


def _process_url(url: str, print_only: bool) -> int:
    try:
        validate_url(url)
    except (InvalidURLError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    normalized_url = normalize_url(url)

    try:
        assets: ArtworkAssets = fetch_artwork_assets(normalized_url)
    except GetArtError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    # Keep unexpected failures at the CLI boundary on the documented exit code.
    except Exception as exc:  # noqa: BLE001  # pragma: no cover
        print(f"Unexpected error: {exc}", file=sys.stderr)
        return 2

    output = {key: value for key, value in asdict(assets).items() if value is not None}
    if not output:
        print("No artwork assets were discovered.")
        return 0

    for label, asset_url in output.items():
        print(f"{label} URL: {asset_url}")
        if not print_only:
            _open_asset(asset_url)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
