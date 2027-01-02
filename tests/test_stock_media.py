import json
import sys
from uuid import uuid4
import pytest
from PIL import Image
from shorts import (
    director as dr,
    stock_media as stock,
    media_settings,
    production as prod,
)


def photo(id=1, label="penguin, ocean", vertical=True):
    return dict(
        id=id,
        tags=label,
        user="photographer",
        pageURL=f"https://pixabay.com/photos/{id}/",
        largeImageURL="https://pixabay.com/get/file",
        imageWidth=800,
        imageHeight=1200 if vertical else 600,
    )


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Credential Manager")
def test_disposable_windows_credential(monkeypatch):
    monkeypatch.setattr(media_settings, "TARGET", "Pulse Social/test/" + uuid4().hex)
    try:
        media_settings.store("test-fixture")
        assert media_settings.key() == "test-fixture"
        media_settings.store("replacement")
        assert media_settings.key() == "replacement"
    finally:
        media_settings.store("")
    assert not media_settings.key()


def test_cache_limits_no_key_on_disk(monkeypatch, tmp_path):
    now = [100]
    monkeypatch.setattr(stock.time, "time", lambda: now[0])
    secret = uuid4().hex
    monkeypatch.setattr(media_settings, "key", lambda: secret)
    calls = []

    def service(provider, video, q, key):
        calls.append(q)
        return 200, "0", "60", dict(hits=[photo()])

    monkeypatch.setattr(stock, "request", service)

    def lookup(q):
        return stock.search(tmp_path, "Pixabay", q, False)

    assert lookup("Penguin") == lookup(" penguin ")
    with pytest.raises(stock.StockError, match="rate limited"):
        lookup("cat")
    now[0] += 86399
    lookup("penguin")
    assert calls == ["penguin"]
    now[0] += 2
    lookup("penguin")
    assert len(calls) == 2
    assert all(
        secret.encode() not in p.read_bytes()
        for p in tmp_path.rglob("*")
        if p.is_file()
    )


def test_request_cannot_leak_secret(monkeypatch):
    def fail(*a, **kw):
        raise OSError("key=fixture-secret")

    monkeypatch.setattr(stock.http.client, "HTTPSConnection", fail)
    with pytest.raises(stock.StockError) as err:
        stock.request("Pixabay", False, "cat", "fixture-secret")
    assert "fixture-secret" not in str(err.value)
    assert err.value.__context__ is None


def test_prefer_portrait_and_unused_subject(monkeypatch):
    choices = [photo(1, vertical=False), photo(2), photo(3, "cat"), photo(4)]
    result = stock.ranked(
        choices, "Pixabay", False, "penguin", "penguin", {"Pixabay-photo-2"}, 8
    )
    assert [v["id"] for v in result] == [4, 1, 2]
    assert not stock.ranked(choices, "Pixabay", False, "ocean", "squirrel", set(), 8)
    assert not stock.allowed("https://pixabay.com.example.org/get/123", "Pixabay")
    assert not stock.allowed("http://cdn.pixabay.com/video", "Pixabay")


def test_video_variant():
    v = photo()
    v["videos"] = dict(
        large=dict(
            height=3840,
            width=2160,
            size=100000000,
            url="https://cdn.pixabay.com/large.mp4",
        ),
        small=dict(height=1280, width=720, url="https://cdn.pixabay.com/small.mp4"),
    )
    c = stock.candidate("Pixabay", v, True)
    assert c["portrait"] and c["url"].endswith("small.mp4")


def test_library_reuse_and_credits(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(stock, "search", lambda *a: [photo()])

    def download(url, provider, dst, video):
        calls.append(dst)
        Image.new("RGB", (32, 32)).save(dst)

    monkeypatch.setattr(stock, "download", download)
    for _ in range(2):
        item = stock.acquire(tmp_path, "Pixabay", "penguin", False, "penguin", 8, set())
    assert len(calls) == 1
    assert item in dr.inventory(tmp_path)
    assert "url" not in item and "photographer" in item["rights"]
    assert "pixabay.com" in item["origin"]


def test_pexels_fallback_and_offline(tmp_path, monkeypatch):
    calls = []
    p = dict(
        direction=dict(
            asset="stock_video",
            search="penguin",
            scene="penguin",
            second="none",
            motion="still",
            transition="cut",
        ),
        options=prod.options(
            dr.CHANNELS[0], "penguin", mode="video", pixabay=True, pexels=True
        ),
        warnings=[],
    )

    def unavailable(*args):
        calls.append("Pixabay")
        raise stock.StockError("Pixabay HTTP 429")

    monkeypatch.setattr(stock, "acquire", unavailable)

    def pexels(home, query, video, *args):
        assert query == "penguin" and video
        calls.append("Pexels")
        return dict(
            ref="Pexels-video-1",
            label="penguin",
            kind="video",
            path=str(dr.STOCK / "bear.mp4"),
            origin="fixture",
        )

    monkeypatch.setattr(prod, "pexels", pexels)
    prod.source_media(tmp_path, p, {}, tmp_path)
    assert (
        calls == ["Pixabay", "Pexels"]
        and p["scenes"][0]["asset"]["ref"] == "Pexels-video-1"
    )
    p["options"].update(pexels=False, pixabay=False)
    prod.source_media(tmp_path, p, {}, tmp_path)
    assert not p["scenes"] and len(calls) == 2


def test_grounded_model_choice_and_no_download_urls(tmp_path, monkeypatch):
    monkeypatch.setattr(stock, "search", lambda *a: [photo(1), photo(2)])
    opts = prod.options(dr.CHANNELS[1], "penguin", mode="photo", pixabay=True)
    proposals = stock.suggestions(tmp_path, opts)
    assert "https:" not in json.dumps(proposals)
    monkeypatch.setattr(
        stock,
        "download",
        lambda url, provider, dst, video: Image.new("RGB", (10, 10)).save(dst),
    )
    p = dict(
        direction=dict(asset="Pixabay-photo-2", search="penguin"),
        options=opts,
        warnings=[],
    )
    assert stock.find(tmp_path, p, proposals=proposals)["id"] == 2


def test_warning_for_unsupported_visual_detail():
    p = dict(
        scenes=[dict(asset=dict(provider="Pixabay", label="penguin, ocean"))],
        direction=dict(
            scene="Penguin wearing a hat", setup="Penguin hat", punchline=""
        ),
    )
    assert "hat" in stock.detail_warning(p)
    p["scenes"][0]["asset"]["label"] += ", hat"
    assert not stock.detail_warning(p)


def test_long_instruction_is_not_sent_for_suggestions(tmp_path, monkeypatch):
    opts = prod.options(dr.CHANNELS[0], "Some long instruction", pixabay=True)
    monkeypatch.setattr(stock, "search", lambda *a: pytest.fail())
    assert not stock.suggestions(tmp_path, opts)


def test_creative_direction_drives_remote_search(tmp_path, monkeypatch):
    calls = []

    def hits(home, provider, query, video):
        calls.append((provider, query, video))
        return [photo()]

    monkeypatch.setattr(stock, "search", hits)
    monkeypatch.setattr(
        stock,
        "download",
        lambda url, provider, dst, video: Image.new("RGB", (10, 10)).save(dst),
    )
    p = dict(
        options=prod.options(dr.CHANNELS[0], "A day in Antarctica", pixabay=True),
        warnings=[],
        direction=dict(asset="stock_photo", search="penguin ocean"),
    )
    item = stock.find(tmp_path, p)
    assert item["provider"] == "Pixabay" and calls == [
        ("Pixabay", "penguin ocean", False)
    ]
