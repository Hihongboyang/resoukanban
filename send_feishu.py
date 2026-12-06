#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Send a message (read from stdin) to a Feishu user via the Open API.

Credentials come from environment variables configured on the agent:
  FEISHU_APP_ID, FEISHU_APP_SECRET, FEISHU_RECEIVE_ID

Each run fetches a fresh 2h tenant_access_token (so the alert keeps working daily).

If stdin starts with "SKIP_NON_TRADING:" the message is NOT sent (the upstream
fund_alert.py signals a non-trading day this way) and the script exits 0.
"""

import json
import os
import sys
import urllib.request


TOKEN_URL = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
MSG_URL = "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=user_id"
TIMEOUT = 15


def fail(message: str) -> "NoReturn":  # noqa: F821
    print(f"send_feishu: {message}", file=sys.stderr)
    sys.exit(1)


def fetch_token(app_id: str, app_secret: str) -> str:
    body = json.dumps({"app_id": app_id, "app_secret": app_secret}).encode("utf-8")
    req = urllib.request.Request(
        TOKEN_URL, data=body, headers={"Content-Type": "application/json; charset=utf-8"}
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=TIMEOUT).read())
    if resp.get("code") != 0:
        fail(f"token fetch failed: code={resp.get('code')} msg={resp.get('msg')}")
    return resp["tenant_access_token"]


def send_message(token: str, receive_id: str, text: str) -> None:
    payload = {
        "receive_id": receive_id,
        "msg_type": "text",
        "content": json.dumps({"text": text}, ensure_ascii=False),
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        MSG_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
        },
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=TIMEOUT).read())
    if resp.get("code") != 0:
        fail(f"send failed: code={resp.get('code')} msg={resp.get('msg')}")


def main() -> int:
    app_id = os.environ.get("FEISHU_APP_ID", "")
    app_secret = os.environ.get("FEISHU_APP_SECRET", "")
    receive_id = os.environ.get("FEISHU_RECEIVE_ID", "")
    if not (app_id and app_secret and receive_id):
        fail("missing env: FEISHU_APP_ID / FEISHU_APP_SECRET / FEISHU_RECEIVE_ID")

    message = sys.stdin.read().strip()
    if not message:
        print("send_feishu: empty input, nothing to send")
        return 0
    if message.startswith("SKIP_NON_TRADING:"):
        print("skipped (non-trading day)")
        return 0

    token = fetch_token(app_id, app_secret)
    send_message(token, receive_id, message)
    print("sent ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
