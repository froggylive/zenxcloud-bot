#!/usr/bin/env python3
"""Upload custom emojis from a folder to a Discord guild.

Usage:
  python3 emoji_uploader.py --token BOT_TOKEN --guild GUILD_ID --dir ./emojis

Notes:
- Bot must be in the guild and have "Manage Expressions"/"Create Guild Expressions" permission.
- Emoji names are derived from filenames (sanitized to [a-z0-9_], 2-32 chars).
- Supports png/jpg/jpeg/gif/webp. Discord enforces size limits.
"""
from __future__ import annotations
import argparse, base64, json, mimetypes, os, re, sys, time, urllib.request, urllib.error

API = "https://discord.com/api/v10"


def sanitize_name(name: str) -> str:
    name = os.path.splitext(os.path.basename(name))[0].lower()
    name = re.sub(r"[^a-z0-9_]", "_", name)
    name = re.sub(r"_+", "_", name).strip("_")
    if len(name) < 2:
        name = (name + "_emoji")[:32]
    return name[:32]


def api(method: str, path: str, token: str, payload=None):
    data = None
    headers = {"Authorization": f"Bot {token}", "User-Agent": "ZenXCloudEmojiUploader/1.0"}
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read()
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        return e.code, {"error": body}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", required=True)
    ap.add_argument("--guild", required=True)
    ap.add_argument("--dir", default="./emojis")
    args = ap.parse_args()

    token = args.token.strip()
    guild = str(args.guild).strip()
    folder = args.dir

    if not os.path.isdir(folder):
        print(f"Folder not found: {folder}")
        print("Create it and put emoji images inside, then rerun.")
        sys.exit(1)

    files = [os.path.join(folder, f) for f in sorted(os.listdir(folder))
             if os.path.isfile(os.path.join(folder, f)) and f.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp"))]
    if not files:
        print("No emoji image files found.")
        sys.exit(1)

    status, guild_info = api("GET", f"/guilds/{guild}", token)
    if status != 200:
        print(f"Failed to access guild {guild}: {status} {guild_info}")
        sys.exit(1)
    print(f"Guild: {guild_info.get('name')} ({guild})")
    print(f"Found {len(files)} emoji files")

    ok = 0
    for path in files:
        name = sanitize_name(path)
        mime = mimetypes.guess_type(path)[0] or "image/png"
        with open(path, "rb") as f:
            raw = f.read()
        if len(raw) > 256 * 1024:
            print(f"SKIP {name}: file too large ({len(raw)} bytes, max ~256KB)")
            continue
        b64 = base64.b64encode(raw).decode()
        payload = {"name": name, "image": f"data:{mime};base64,{b64}"}
        status, resp = api("POST", f"/guilds/{guild}/emojis", token, payload)
        if status in (200, 201):
            print(f"OK   {name} -> <:{resp.get('name')}:{resp.get('id')}>")
            ok += 1
        elif status == 429:
            retry = 2
            try:
                retry = float(json.loads(resp.get("error", "{}")).get("retry_after", 2))
            except Exception:
                pass
            print(f"RATE LIMITED on {name}, sleeping {retry}s...")
            time.sleep(retry + 0.5)
        else:
            print(f"FAIL {name}: {status} {str(resp)[:200]}")
        time.sleep(0.5)

    print(f"Done. Uploaded {ok}/{len(files)} emojis.")


if __name__ == "__main__":
    main()
