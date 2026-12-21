"""Inner Works Uploader: the complete upload script.

Uploads one finished video to the operator's own YouTube channel with the YouTube Data API
(videos.insert, resumable upload, scope youtube.upload). Run once a day by a private
GitHub Actions workflow; nothing else in the tool talks to YouTube.

    YT_CLIENT_ID=... YT_CLIENT_SECRET=... YT_REFRESH_TOKEN=... \
    python youtube_upload.py video.mp4 meta.json [private|unlisted|public]

meta.json: {"title": ..., "description": ..., "hashtags": [...], "language": "en"}
"""
import json
import os
import sys

import requests

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
EDUCATION = "27"


def access_token() -> str:
    r = requests.post(TOKEN_URL, data={
        "client_id": os.environ["YT_CLIENT_ID"],
        "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def body(meta: dict, privacy: str) -> dict:
    tags = [t.lstrip("#") for t in meta.get("hashtags", [])][:15]
    lang = meta.get("language", "en")
    return {
        "snippet": {
            "title": meta["title"][:100],
            "description": (meta.get("description", "") + "\n\n" + " ".join(meta.get("hashtags", [])) + " #shorts")[:4900],
            "tags": tags,
            "categoryId": EDUCATION,
            "defaultLanguage": lang,
            "defaultAudioLanguage": lang,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
            "embeddable": True,
        },
    }


def upload(video: str, meta: dict, privacy: str = "private") -> str:
    token = access_token()
    size = os.path.getsize(video)
    start = requests.post(
        UPLOAD_URL, params={"uploadType": "resumable", "part": "snippet,status"},
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
        data=json.dumps(body(meta, privacy)), timeout=60)
    start.raise_for_status()
    with open(video, "rb") as fh:
        put = requests.put(start.headers["Location"], data=fh,
                           headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4",
                                    "Content-Length": str(size)}, timeout=900)
    put.raise_for_status()
    return put.json()["id"]


if __name__ == "__main__":
    video, meta_path = sys.argv[1], sys.argv[2]
    privacy = sys.argv[3] if len(sys.argv) > 3 else "private"
    with open(meta_path, encoding="utf-8") as fh:
        meta = json.load(fh)
    vid = upload(video, meta, privacy)
    print(f"Uploaded ({privacy}): https://youtube.com/shorts/{vid}")
