"""Exchange META_ACCESS_TOKEN for a long-lived token and save it to .env.
Prints only a status line. Never prints the token."""
import re
import sys

import requests

from pipeline.config import ENV_PATH, GRAPH_VERSION, HTTP_TIMEOUT, env, headers


def main() -> int:
    app_id, secret, token = env("META_APP_ID"), env("META_APP_SECRET"), env("META_ACCESS_TOKEN")
    missing = [n for n, v in [("META_APP_ID", app_id), ("META_APP_SECRET", secret), ("META_ACCESS_TOKEN", token)] if not v]
    if missing:
        print(f"⚠️ skipped: missing {', '.join(missing)} in .env")
        return 0
    try:
        r = requests.get(
            f"https://graph.facebook.com/{GRAPH_VERSION}/oauth/access_token",
            params={"grant_type": "fb_exchange_token", "client_id": app_id,
                    "client_secret": secret, "fb_exchange_token": token},
            headers=headers(), timeout=HTTP_TIMEOUT,
        )
        data = r.json()
    except Exception as e:
        print(f"❌ token exchange failed: {type(e).__name__}")
        return 1
    new = data.get("access_token")
    if not new:
        err = (data.get("error") or {}).get("message", f"HTTP {r.status_code}")
        print(f"❌ token exchange failed: {err[:120]}")
        return 1
    text = ENV_PATH.read_text(encoding="utf-8")
    line = f"META_ACCESS_TOKEN={new}"
    if re.search(r"^META_ACCESS_TOKEN=.*$", text, flags=re.M):
        text = re.sub(r"^META_ACCESS_TOKEN=.*$", lambda _: line, text, flags=re.M)
    else:
        text = text.rstrip("\n") + "\n" + line + "\n"
    ENV_PATH.write_text(text, encoding="utf-8")
    secs = data.get("expires_in")
    days = round(secs / 86400) if secs else "unknown"
    print(f"✅ long-lived token saved, expires in {days} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
