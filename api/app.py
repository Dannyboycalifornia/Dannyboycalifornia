"""
Instagram Video CDN URL Extractor API

Lightweight Flask server that extracts direct CDN video URLs from Instagram
posts/reels. Designed to be called from an iPhone Shortcut.
"""

import re
import json
import os

from flask import Flask, request, jsonify
from flask_cors import CORS
from yt_dlp import YoutubeDL

app = Flask(__name__)
CORS(app)

INSTAGRAM_URL_PATTERN = re.compile(
    r"https?://(?:www\.)?instagram\.com/"
    r"(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)"
)


def extract_video_info(url: str) -> dict:
    """Use yt-dlp to extract the direct CDN video URL from an Instagram post."""
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "format": "best[ext=mp4]/best",
        "socket_timeout": 15,
    }

    # Pass cookies file if configured (helps with private/age-gated content)
    cookies_path = os.environ.get("INSTAGRAM_COOKIES_FILE")
    if cookies_path and os.path.isfile(cookies_path):
        ydl_opts["cookiefile"] = cookies_path

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    if not info:
        raise ValueError("Could not extract video information")

    # Collect all available video format URLs for quality selection
    formats = []
    if info.get("formats"):
        for f in info["formats"]:
            if f.get("url") and f.get("vcodec", "none") != "none":
                formats.append({
                    "url": f["url"],
                    "width": f.get("width"),
                    "height": f.get("height"),
                    "ext": f.get("ext", "mp4"),
                    "filesize": f.get("filesize"),
                })

    return {
        "video_url": info.get("url"),
        "thumbnail": info.get("thumbnail"),
        "title": info.get("title", ""),
        "description": info.get("description", ""),
        "duration": info.get("duration"),
        "uploader": info.get("uploader"),
        "formats": formats,
    }


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/extract", methods=["GET", "POST"])
def extract():
    """
    Extract CDN video URL from an Instagram post.

    Query param or JSON body:
        url: Instagram post/reel URL
        quality: "best" (default) or "lowest"
    """
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        ig_url = data.get("url", "")
        quality = data.get("quality", "best")
    else:
        ig_url = request.args.get("url", "")
        quality = request.args.get("quality", "best")

    ig_url = ig_url.strip()
    if not ig_url:
        return jsonify({"error": "Missing 'url' parameter"}), 400

    if not INSTAGRAM_URL_PATTERN.search(ig_url):
        return jsonify({"error": "Invalid Instagram URL"}), 400

    try:
        info = extract_video_info(ig_url)
    except Exception as e:
        return jsonify({"error": f"Extraction failed: {e}"}), 502

    # Pick the requested quality from available formats
    video_url = info["video_url"]
    if info["formats"]:
        sorted_fmts = sorted(
            info["formats"],
            key=lambda f: (f.get("height") or 0),
            reverse=(quality != "lowest"),
        )
        video_url = sorted_fmts[0]["url"]

    return jsonify({
        "video_url": video_url,
        "thumbnail": info["thumbnail"],
        "title": info["title"],
        "uploader": info["uploader"],
        "duration": info["duration"],
        "formats_available": len(info["formats"]),
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)
