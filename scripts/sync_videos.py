"""Bind each guide to its first matching public channel video, then keep it."""
import argparse
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}


def read_feed(raw, channel_id):
    root = ET.fromstring(raw)
    actual_id = root.findtext("yt:channelId", namespaces=NS)
    author_url = root.findtext("a:author/a:uri", "", NS)
    if actual_id not in (channel_id, channel_id.removeprefix("UC")) or author_url.rstrip("/") != "https://www.youtube.com/channel/" + channel_id:
        raise ValueError("Unexpected YouTube channel")
    result = []
    for entry in root.findall("a:entry", NS):
        video_id = entry.findtext("yt:videoId", "", NS)
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            continue
        result.append({"id": video_id, "title": entry.findtext("a:title", "", NS), "description": entry.findtext("m:group/m:description", "", NS), "published": entry.findtext("a:published", "", NS)})
    return sorted(result, key=lambda x: x["published"], reverse=True)


def merge_videos(existing, entries, rules):
    result = dict(existing)
    for guide, rule in rules.items():
        bound = existing.get(guide)
        if bound:
            # A different future video must not silently replace this guide's video.
            match = next((v for v in entries if v["id"] == bound["id"]), None)
        else:
            match = next((v for v in entries if any(k.casefold() in v["title"].casefold() for k in rule["title_any"]) and (not rule["description_any"] or any(k.casefold() in v["description"].casefold() for k in rule["description_any"]))), None)
        if match:
            result[guide] = {"id": match["id"], "title": match["title"]}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--feed-file", type=Path)
    args = parser.parse_args()
    config = json.loads((ROOT / "video-rules.json").read_text(encoding="utf-8"))
    data_path = ROOT / "data/videos.json"
    existing = json.loads(data_path.read_text(encoding="utf-8"))
    try:
        if args.feed_file:
            raw = args.feed_file.read_bytes()
        else:
            url = "https://www.youtube.com/feeds/videos.xml?channel_id=" + config["channel_id"]
            request = urllib.request.Request(url, headers={"User-Agent": "POLESNIESOVETI12-guide/1.0"})
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ValueError("Feed too large")
        updated = merge_videos(existing, read_feed(raw, config["channel_id"]), config["guides"])
    except Exception as error:
        print("::warning::YouTube check failed; keeping saved videos (" + type(error).__name__ + ")", file=sys.stderr)
        updated = existing
    browser_data = {}
    for guide, video in updated.items():
        video_id = video.get("id", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            continue
        image_path = ROOT / "assets" / ("video-" + video_id + ".jpg")
        try:
            image = None
            for host in ("i.ytimg.com", "i1.ytimg.com", "img.youtube.com"):
                try:
                    request = urllib.request.Request("https://" + host + "/vi/" + video_id + "/hqdefault.jpg", headers={"User-Agent": "POLESNIESOVETI12-guide/1.0"})
                    with urllib.request.urlopen(request, timeout=15) as response:
                        image = response.read(2_000_001)
                    break
                except Exception:
                    continue
            if image is None:
                raise OSError("Thumbnail hosts unavailable")
            if not image.startswith(b"\xff\xd8") or len(image) > 2_000_000:
                raise ValueError("Invalid thumbnail")
            image_path.write_bytes(image)
        except Exception as error:
            print("::warning::Thumbnail refresh failed; retaining cached image (" + type(error).__name__ + ")", file=sys.stderr)
        browser_data[guide] = dict(video)
        if image_path.exists():
            browser_data[guide]["thumbnail"] = "./assets/" + image_path.name
    payload = json.dumps(updated, ensure_ascii=False, indent=2, sort_keys=True)
    data_path.write_text(payload + "\n", encoding="utf-8")
    browser_payload = json.dumps(browser_data, ensure_ascii=False, indent=2, sort_keys=True)
    (ROOT / "assets/videos.js").write_text("window.GUIDE_VIDEOS = " + browser_payload.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029") + ";\n", encoding="utf-8")
    print("Video bindings: " + ", ".join(sorted(updated)))


if __name__ == "__main__":
    main()
