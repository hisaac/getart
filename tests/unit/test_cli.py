from __future__ import annotations

from pytest import CaptureFixture, MonkeyPatch

from getart.cli import main, normalize_url
from getart.core import ArtworkAssets, GetArtError


def test_normalize_url_beta_domain() -> None:
    url = "https://beta.music.apple.com/us/album/infinite/1837337842"
    assert normalize_url(url) == "https://music.apple.com/us/album/infinite/1837337842"


def test_normalize_url_regular_domain() -> None:
    url = "https://music.apple.com/us/album/infinite/1837337842"
    assert normalize_url(url) == url


def test_main_print_only_does_not_open_assets(
    monkeypatch: MonkeyPatch, capsys: CaptureFixture[str]
) -> None:
    opened_urls: list[str] = []

    def fake_fetch_artwork_assets(_url: str) -> ArtworkAssets:
        return ArtworkAssets(
            image_url="https://example.com/image.jpg",
            video_url="https://example.com/video.mp4",
        )

    def fake_open_asset(url: str) -> None:
        opened_urls.append(url)

    monkeypatch.setattr("getart.cli.fetch_artwork_assets", fake_fetch_artwork_assets)
    monkeypatch.setattr("getart.cli._open_asset", fake_open_asset)

    exit_code = main(
        ["--print-only", "https://music.apple.com/us/album/infinite/1837337842"]
    )
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "image_url URL: https://example.com/image.jpg" in captured.out
    assert "video_url URL: https://example.com/video.mp4" in captured.out
    assert opened_urls == []


def test_main_no_args_prints_help(capsys: CaptureFixture[str]) -> None:
    exit_code = main([])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "Fetch high-quality Apple Music artwork and motion assets." in captured.out
    assert "--print-only" in captured.out
    assert captured.err == ""


def test_main_processes_every_url_in_order(
    monkeypatch: MonkeyPatch, capsys: CaptureFixture[str]
) -> None:
    seen: list[str] = []
    opened: list[str] = []

    def fetch(url: str) -> ArtworkAssets:
        seen.append(url)
        return ArtworkAssets(image_url=f"{url}/cover.jpg")

    monkeypatch.setattr("getart.cli.fetch_artwork_assets", fetch)
    monkeypatch.setattr("getart.cli._open_asset", opened.append)
    urls = ["https://example.org/one", "https://example.org/two"]
    assert main(["https://beta.example.org/one", urls[1]]) == 0
    assert seen == urls
    assert opened == [f"{url}/cover.jpg" for url in urls]
    assert capsys.readouterr().out.splitlines() == [
        "https://beta.example.org/one",
        f"image_url URL: {opened[0]}",
        urls[1],
        f"image_url URL: {opened[1]}",
    ]


def test_batch_keeps_processing_after_errors(
    monkeypatch: MonkeyPatch, capsys: CaptureFixture[str]
) -> None:
    def fetch(url: str) -> ArtworkAssets:
        if url.endswith("/bad"):
            raise GetArtError("failed to fetch")
        return ArtworkAssets(image_url="https://example.org/cover.jpg")

    monkeypatch.setattr("getart.cli.fetch_artwork_assets", fetch)
    opened: list[str] = []
    monkeypatch.setattr("getart.cli._open_asset", opened.append)
    assert (
        main(
            [
                "--print-only",
                "https://example.org/bad",
                "invalid",
                "https://example.org/good",
            ]
        )
        == 2
    )
    captured = capsys.readouterr()
    assert "failed to fetch" in captured.err
    assert "invalid" in captured.err
    assert "cover.jpg" in captured.out
    assert not opened


def test_malformed_url_does_not_stop_the_batch(
    monkeypatch: MonkeyPatch, capsys: CaptureFixture[str]
) -> None:
    monkeypatch.setattr("getart.cli.fetch_artwork_assets", lambda _: ArtworkAssets())
    assert main(["--print-only", "https://[", "https://example.org/ok"]) == 1
    assert "No artwork assets were discovered." in capsys.readouterr().out
