"""Preview locally. Send only with an explicit --publish-public."""
import argparse
import base64
import http.client
import json
import os
from pathlib import Path
import ssl
from urllib.parse import urlencode, urlsplit


def post(image, key):
    body = urlencode({"key": key, "image": base64.b64encode(image)})
    conn = http.client.HTTPSConnection("api.imgbb.com", timeout=30, context=ssl.create_default_context())
    try:
        conn.request("POST", "/1/upload", body, {"Content-Type": "application/x-www-form-urlencoded"})
        res = conn.getresponse()
        if res.status != 200:
            raise ValueError("服务器拒绝上传")
        return json.loads(res.read(1024 * 1024))
    finally:
        conn.close()


def upload(path, publish=False):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("需提供 32 MiB 以内的本地文件")
    data = path.read_bytes()
    if not (data.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")) or
            (data[:4] == b"RIFF" and data[8:12] == b"WEBP")):
        raise ValueError("仅支持 PNG/JPEG/WebP")
    key = os.getenv("IMGBB_API_KEY", "").strip()
    if not key:
        return {"status": "pending", "reason": "缺少 IMGBB_API_KEY"}
    if not publish:
        return {"status": "pending", "reason": "仅预检，未授权公开上传"}
    result = post(data, key)
    url = result["data"]["url"]
    parts = urlsplit(url)
    if (result.get("success") is not True or parts.scheme != "https" or parts.netloc != "i.ibb.co"
            or not parts.path.strip("/") or any(ch.isspace() or ch in "<>()" for ch in url)):
        raise ValueError("未取得有效地址")
    return {"status": "uploaded", "url": url}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--publish-public", action="store_true")
    args = parser.parse_args()
    try:
        result = upload(args.path, args.publish_public)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, http.client.HTTPException):
        result = {"status": "pending", "reason": "检查本地文件格式、大小和图床记录，勿自动重试"}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "uploaded" else 2


if __name__ == "__main__":
    raise SystemExit(main())
