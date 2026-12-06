#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查询智谱 GLM Coding Plan（Token Plan）剩余额度。

环境变量: GLM_API_KEY（智谱 API Key，即 cc-switch 供应商配置里的 ANTHROPIC_AUTH_TOKEN）

协议参考 cc-switch src-tauri/src/services/coding_plan.rs:
- GET https://open.bigmodel.cn/api/monitor/usage/quota/limit
- Authorization 头直接放 Key，不加 Bearer 前缀
- data.limits[] 里 percentage 为已用百分比；unit=3 → 5小时滚动窗口，unit=6 → 每周窗口
- 按量付费账号（无 Coding Plan）返回业务错误 success=false, msg 含 "不存在coding plan"
- 团队版需 ?type=2 并加 bigmodel-organization / bigmodel-project 头，此处未实现
"""

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta

QUOTA_URL = "https://open.bigmodel.cn/api/monitor/usage/quota/limit"
TIMEOUT = 15
WINDOW_NAMES = {3: "5小时窗口", 6: "每周窗口"}
CN_TZ = timezone(timedelta(hours=8))


def fmt_reset(ms):
    if not ms:
        return "未知"
    return datetime.fromtimestamp(ms / 1000, CN_TZ).strftime("%m-%d %H:%M")


def main():
    api_key = os.environ.get("GLM_API_KEY", "")
    if not api_key:
        print("glm_quota: 缺少环境变量 GLM_API_KEY", file=sys.stderr)
        return 1

    req = urllib.request.Request(
        QUOTA_URL,
        headers={
            "Authorization": api_key,  # 智谱不加 Bearer 前缀
            "Content-Type": "application/json",
            "Accept-Language": "en-US,en",
        },
    )
    try:
        resp = json.loads(urllib.request.urlopen(req, timeout=TIMEOUT).read())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            print(f"glm_quota: 鉴权失败 (HTTP {e.code})，API Key 无效或过期", file=sys.stderr)
        else:
            print(f"glm_quota: 请求失败: HTTP {e.code}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"glm_quota: 网络错误: {e}", file=sys.stderr)
        return 1

    if not resp.get("success"):
        print(f"glm_quota: 接口返回错误: {resp.get('msg', resp)}", file=sys.stderr)
        return 1

    limits = (resp.get("data") or {}).get("limits") or []
    token_limits = [
        item for item in limits
        if str(item.get("type", "")).upper() in ("TOKENS_LIMIT", "CREDIT_LIMIT")
    ]
    if not token_limits:
        print("glm_quota: 未返回任何 TOKENS_LIMIT 条目（可能无套餐或接口变更）", file=sys.stderr)
        return 1

    lines = ["GLM Coding Plan 剩余额度"]
    for item in token_limits:
        used = float(item.get("percentage") or 0)
        window = WINDOW_NAMES.get(item.get("unit"), "窗口")
        lines.append(
            f"{window}: 已用 {used:.1f}%，剩余 {100 - used:.1f}%，重置于 {fmt_reset(item.get('nextResetTime'))}"
        )
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
