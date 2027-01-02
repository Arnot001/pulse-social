"""Free stock search. Cache and media belong to the local Studio library."""

import hashlib
import http.client
import json
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from uuid import uuid4

from PIL import Image
from . import director as dr, media_settings


class StockError(Exception):
    pass


def request(provider, video, query, secret):
    headers = {"User-Agent": "PulseSocial/1.0"}
    if provider == "Pixabay":
        host = "pixabay.com"
        path = "/api/videos/" if video else "/api/"
        params = dict(q=query, per_page=20, key=secret)
        if not video:
            params["image_type"] = "photo"
    else:
        host = "api.pexels.com"
        path = "/videos/search" if video else "/v1/search"
        params = dict(query=query, per_page=15, orientation="portrait")
        headers["Authorization"] = secret
    # Avoid request logging and exceptions containing the API URL or key.
    try:
        with closing(http.client.HTTPSConnection(host, timeout=25)) as conn:
            conn.set_debuglevel(0)
            conn.request("GET", path + "?" + urlencode(params), headers=headers)
            with conn.getresponse() as resp:
                status = resp.status
                remaining = resp.getheader("X-RateLimit-Remaining")
                reset = resp.getheader("X-RateLimit-Reset")
                body = resp.read(4000000) if status == 200 else b""
        if secret.encode() not in body:
            return status, remaining, reset, json.loads(body) if body else {}
    except Exception:
        pass
    raise StockError(provider + " connection unavailable")


def search(home, provider, query, video):
    secret = (
        media_settings.key() if provider == "Pixabay" else os.getenv("PEXELS_API_KEY")
    )
    if not secret:
        raise StockError(provider + " key unavailable")
    query = " ".join(query.lower().split())[:100]
    if not query:
        raise StockError("Missing search terms")
    cache = Path(home) / "stock-cache"
    cache.mkdir(parents=True, exist_ok=True)
    identity = hashlib.sha256((provider + secret).encode()).hexdigest()
    token = hashlib.sha256(json.dumps([identity, video, query]).encode()).hexdigest()
    with closing(sqlite3.connect(cache / "search.sqlite", timeout=35)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS results(token PRIMARY KEY,expires,data)")
        db.execute("CREATE TABLE IF NOT EXISTS quota(id,stamp,blocked)")
        db.execute("BEGIN IMMEDIATE")
        now = time.time()
        db.execute("DELETE FROM results WHERE expires<=?", (now,))
        hit = db.execute("SELECT data FROM results WHERE token=?", (token,)).fetchone()
        if hit:
            return json.loads(hit[0])
        span, limit = (60, 100) if provider == "Pixabay" else (3600, 200)
        retention = span if provider == "Pixabay" else 31 * 86400
        db.execute(
            "DELETE FROM quota WHERE id=? AND stamp<=? AND blocked<=?",
            (identity, now - retention, now),
        )
        count, blocked = db.execute(
            "SELECT COUNT(*),MAX(blocked) FROM quota WHERE id=? AND (stamp>? OR blocked>?)",
            (identity, now - span, now),
        ).fetchone()
        if (
            provider == "Pexels"
            and db.execute(
                "SELECT COUNT(*) FROM quota WHERE id=?", (identity,)
            ).fetchone()[0]
            >= 20000
        ):
            raise StockError("Pexels monthly limit")
        if count >= limit or (blocked or 0) > now:
            raise StockError(provider + " rate limited")
        db.execute("INSERT INTO quota VALUES(?,?,0)", (identity, now))
        db.commit()
        status, left, reset, payload = request(provider, video, query, secret)
        if left == "0" or status == 429:
            delay = int(reset) if reset and reset.isdigit() else span
            until = now + delay if provider == "Pixabay" or delay < now else delay
            db.execute("UPDATE quota SET blocked=? WHERE id=?", (until, identity))
            db.commit()
        if status != 200:
            raise StockError(f"{provider} HTTP {status}")
        rows = payload.get(
            "hits" if provider == "Pixabay" else ("videos" if video else "photos")
        )
        if not isinstance(rows, list):
            raise StockError(provider + " invalid response")
        db.execute(
            "INSERT OR REPLACE INTO results VALUES(?,?,?)",
            (token, time.time() + 86400, json.dumps(rows)),
        )
        return rows


def terms(text):
    return dr.words(text.replace("-", " ")) - {
        "portrait",
        "vertical",
        "background",
        "footage",
        "image",
        "clip",
        "stock",
        "photograph",
        "close",
        "view",
        "shot",
        "closeup",
        "outdoor",
        "outdoors",
        "nature",
        "beautiful",
        "high",
        "resolution",
    }


def candidate(provider, row, video):
    """Normalize both APIs. Use source tags or descriptive page slugs, never the request as evidence."""
    page = row["pageURL" if provider == "Pixabay" else "url"]
    if not allowed(page, provider):
        return
    label = (
        row.get("tags")
        or row.get("alt")
        or urlsplit(page).path.strip("/").split("/")[-1].replace("-", " ")
    )
    if video:
        variants = (
            row["videos"].values() if provider == "Pixabay" else row["video_files"]
        )
        variants = [
            x
            for x in variants
            if (x.get("url") or x.get("link"))
            and x.get("width")
            and x.get("height")
            and x.get("file_type", "video/mp4") == "video/mp4"
            and x.get("size", 0) <= 60000000
        ]
        if not variants:
            return
        file = min(variants, key=lambda v: abs(max(v["width"], v["height"]) - 1280))
        url = file.get("url") or file["link"]
        w, h = file["width"], file["height"]
    elif provider == "Pixabay":
        url, w, h = row["largeImageURL"], row["imageWidth"], row["imageHeight"]
    else:
        url, w, h = row["src"]["large2x"], row["width"], row["height"]
    if not allowed(url, provider):
        return
    owner = (
        row["user"]
        if provider == "Pixabay"
        else row["user"]["name"] if video else row["photographer"]
    )
    kind = "video" if video else "photo"
    license_url = (
        "https://pixabay.com/service/license-summary/"
        if provider == "Pixabay"
        else "https://www.pexels.com/license/"
    )
    return dict(
        provider=provider,
        id=int(row["id"]),
        label=label,
        kind=kind,
        origin=page,
        creator=owner,
        rights=f"{provider} • {owner} • {provider} Content License {license_url} • check identifiable people, trademarks and context before publication. No standalone redistribution.",
        ref=f"{provider}-{kind}-{int(row['id'])}",
        portrait=h > w,
        duration=row.get("duration", 0),
        url=url,
    )


def allowed(url, provider):
    info = urlsplit(url)
    domain = provider.lower() + ".com"
    return (
        info.scheme == "https"
        and info.hostname
        in {
            domain,
            "www." + domain,
            "cdn." + domain,
            "images." + domain,
            "videos." + domain,
        }
        and not info.username
        and info.port in (None, 443)
    )


def download(url, provider, destination, video):
    import requests
    import subprocess
    from imageio_ffmpeg import get_ffmpeg_exe
    from urllib.parse import urljoin

    tmp = destination.with_name(uuid4().hex + ".part")
    try:
        for _ in range(4):
            if not allowed(url, provider):
                raise StockError("Unexpected media host")
            with requests.get(
                url, timeout=(10, 35), stream=True, allow_redirects=False
            ) as r:
                if r.is_redirect:
                    url = urljoin(url, r.headers["Location"])
                    continue
                if r.status_code != 200:
                    raise StockError(f"Media HTTP {r.status_code}")
                with tmp.open("wb") as f:
                    for chunk in r.iter_content(65536):
                        if f.tell() + len(chunk) > 60000000:
                            raise StockError("Stock result too large")
                        f.write(chunk)
                break
        if video:
            with tmp.open("rb") as src:
                if src.read(8)[4:] != b"ftyp":
                    raise StockError("Expected MP4")
            subprocess.run(
                [
                    get_ffmpeg_exe(),
                    "-nostdin",
                    "-xerror",
                    "-protocol_whitelist",
                    "file,pipe",
                    "-i",
                    str(tmp),
                    "-map",
                    "0:v:0",
                    "-frames:v",
                    "1",
                    "-f",
                    "null",
                    "-",
                ],
                timeout=25,
                check=True,
                capture_output=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        else:
            with Image.open(tmp) as im:
                if (
                    im.format not in {"JPEG", "PNG", "WEBP"}
                    or im.width * im.height > 32000000
                ):
                    raise StockError("Unsupported image")
                im.load()
        tmp.replace(destination)
    finally:
        tmp.unlink(missing_ok=True)


def recent(home):
    paths = sorted(
        (Path(home) / "productions").glob("*/*/project.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    ids = set()
    for path in paths[:6]:
        try:
            for scene in json.loads(dr.read(path))["scenes"]:
                if scene["asset"].get("ref"):
                    ids.add(scene["asset"]["ref"])
        except (KeyError, ValueError, OSError):
            continue
    return ids


def ranked(rows, provider, video, query, brief, used, seconds):
    wanted = terms(query)
    topic = terms(brief)
    if not wanted:
        return []
    matches = []
    for index, row in enumerate(rows):
        try:
            item = candidate(provider, row, video)
            if not item:
                continue
            tags = terms(item["label"])
            overlap = len(wanted & tags)
            if not overlap or (len(topic) == 1 and not topic & tags):
                continue
            if overlap * 2 < len(wanted):
                continue
            score = (
                overlap,
                len(topic & tags),
                item["ref"] not in used,
                item["portrait"],
                item["duration"] >= seconds,
                -index,
            )
            matches.append((score, item))
        except (KeyError, ValueError, AttributeError, TypeError):
            continue
    return [x for _, x in sorted(matches, reverse=True)]


def acquire(home, provider, query, video, brief, seconds, used, selected=None):
    rows = search(home, provider, query, video)
    choices = ranked(rows, provider, video, query, brief, used, seconds)
    if selected:
        choices = [v for v in choices if v["ref"] == selected]
    shelf = Path(home) / "full-library"
    media = shelf / "stock"
    media.mkdir(parents=True, exist_ok=True)
    for item in choices[:2]:
        url = item.pop("url")
        target = media / (item["ref"] + (".mp4" if video else ".jpg"))
        try:
            if not target.exists():
                download(url, provider, target, video)
        except Exception:
            continue
        item.update(path=str(target), search=query)
        dr.save(shelf / (item["ref"] + ".json"), item)
        return item
    if choices:
        raise StockError(provider + " download failed")
    return None


def pexels(home, query, video, brief="", seconds=8, used=()):
    return acquire(home, "Pexels", query, video, brief, seconds, used)


def find(home, p, pexels_search=pexels, proposals=None):
    d = p["direction"]
    o = p["options"]
    query = " ".join(d["search"].split())[:100]
    if (
        o["brief"].isalpha()
        and len(terms(o["brief"])) == 1
        and not terms(o["brief"]) & terms(query)
    ):
        query = o["brief"][:100]
    video = o["mode"] == "video" or (
        o["mode"] == "auto" and d["asset"] == "stock_video"
    )
    providers = [name for name in ("Pixabay", "Pexels") if o.get(name.lower())]
    if not providers:
        return None
    used = recent(home)
    selected = (proposals or {}).get(d["asset"])
    if selected and selected["provider"] in providers:
        video = selected["kind"] == "video"
        try:
            item = acquire(
                home,
                selected["provider"],
                selected["query"],
                video,
                o["brief"],
                o["seconds"],
                used,
                d["asset"],
            )
            if item:
                if item["ref"] in used:
                    p["warnings"].append("Recent stock reused • no better match")
                if terms(query) - terms(item["label"]):
                    p["warnings"].append(
                        "Check extra visual details against the selected stock shot"
                    )
                return item
        except (OSError, sqlite3.Error, StockError):
            p["warnings"].append("Selected stock unavailable • checking alternatives")
    for medium in ([video, not video] if o["mode"] == "auto" else [video]):
        for name in providers:
            args = (query, medium, o["brief"], o["seconds"], used)
            try:
                item = (
                    acquire(home, name, *args)
                    if name == "Pixabay"
                    else pexels_search(home, *args)
                )
            except StockError as exc:
                p["warnings"].append(str(exc))
                continue
            except Exception:
                p["warnings"].append(name + " unavailable")
                continue
            if item:
                if item["ref"] in used:
                    p["warnings"].append("Recent stock reused • no better match")
                if terms(query) - terms(item["label"]) or (
                    terms(o["brief"]) and not terms(o["brief"]) & terms(item["label"])
                ):
                    p["warnings"].append(
                        "Partial match • check the visual against the concept"
                    )
                return item
    p["warnings"].append("No verified stock match • " + query)
    return None


def suggestions(home, options):
    # A single noun can be looked up literally before writing. Longer instructions stay local.
    brief = options["brief"].strip()
    if not brief.isalpha() or len(brief) > 50 or not terms(brief):
        return {}
    used = recent(home)
    out = {}
    for kind in ("photo", "video"):
        if options["mode"] not in ("auto", kind):
            continue
        for provider in ("Pixabay", "Pexels"):
            if not options.get(provider.lower()):
                continue
            try:
                video = kind == "video"
                rows = search(home, provider, brief, video)
                items = ranked(
                    rows, provider, video, brief, brief, used, options["seconds"]
                )
            except (StockError, OSError, sqlite3.Error):
                continue
            if items:
                # Only non-secret metadata enters model context and editable plans.
                for item in items[:2]:
                    if item["ref"] in used and any(v["ref"] not in used for v in items):
                        continue
                    out[item["ref"]] = dict(
                        kind=kind,
                        provider=provider,
                        label=item["label"][:100],
                        query=brief,
                    )
                break
    return out


def detail_warning(p):
    # Tags are partial evidence. Show a review cue without changing a human or Qwen draft.
    if not p.get("scenes"):
        return ""
    item = p["scenes"][0]["asset"]
    if not item.get("provider"):
        return ""
    d = p["direction"]
    words = terms(d["scene"]) & terms(d["setup"] + " " + d["punchline"])
    unsupported = (
        words
        - terms(item["label"])
        - {
            "there",
            "here",
            "are",
            "its",
            "just",
            "one",
            "has",
            "have",
            "was",
            "can",
            "near",
            "over",
            "around",
            "like",
            "had",
            "being",
        }
    )
    if unsupported:
        return "Check visual details absent from stock tags • " + ", ".join(
            sorted(unsupported)[:5]
        )
    return ""
