#!/usr/bin/env python3

-- coding: utf-8 --

"""ad-hoc 冒烟/验证脚本（随 wechat-article-to-getnote skill 提供）。

真实写入 -> detail 核验 -> 清理删除，绝不留测试笔记。
覆盖三种 note_type：

- plain_text：无图文字原样存（情况 C）
- link：公众号链接，得到服务端抓原文+AI 总结（情况 A）
- img_text：本地图片 OSS 上传 + 得到 AI 识别（情况 B）

因 GetNote 限流 1篇/分钟，且 link/img 异步需轮询，整段务必后台跑（>60s）。
复制修改它而非每次手敲。跑完即删本临时脚本，并确认 delete 成功。

用法：
  .venv/bin/python scripts/probe_flow.py            # 跑全部三种
  .venv/bin/python scripts/probe_flow.py plain      # 仅 plain_text 分支
  .venv/bin/python scripts/probe_flow.py link       # 需提供一个真实链接（见下方 LINK）
  .venv/bin/python scripts/probe_flow.py img        # 需提供一个本地图片路径（见 IMG）
"""
import sys, os, time, json, subprocess

项目固定路径（本用户已自建 /root/apps/wechat-article-pipeline）；skill 脚本直接引用它，

无需把脚本复制到项目里。改这里适配其它部署位置。

ROOT = "/root/apps/wechat-article-pipeline"
sys.path.insert(0, os.path.join(ROOT, "src"))
from getnote_client import GetNoteClient, PREFIX

改这里用你自己的真实素材做验证（注意：会被真实写入+清理）

LINK = "[https://mp.weixin.qq.com/s/DXJFAqKvuGjAQSs-YlMTuQ](https://mp.weixin.qq.com/s/DXJFAqKvuGjAQSs-YlMTuQ)"
IMG = ""  # 例如 "/path/to/screenshot.jpg"

def detail_poll(c, nid, timeout=12):
    """轮询 detail 直到 note_type 非空（规避 1-2s 读延迟假阴性）。"""
    note = {}
    for _ in range(timeout):
        time.sleep(1)
        st, bd = c._call("GET", PREFIX + "/note/detail?id=" + str(nid))
        note = ((bd or {}).get("data") or {}).get("note") or {}
        if note.get("note_type"):
            break
    return note

def test_plain(c):
    print("\n=== [plain_text] 情况 C：纯文字原样存（不总结） ===")
    time.sleep(c.min_interval)
    text = "【probe】ad-hoc 验证原始文字，不应被AI改写 #2026"
    ok, nid = c.save_plain_text("临时验证-probe-plain", text)
    print("save_plain_text:", ok, nid)
    note = detail_poll(c, nid)
    preserved = (note.get("content") or "").strip() == text.strip()
    print("note_type:", note.get("note_type"), "| 原样:", preserved)
    st, bd = c._call("POST", PREFIX + "/note/delete", {"note_id": nid})
    deleted = st == 200 and (bd.get("success") if isinstance(bd, dict) else False)
    print("cleanup:", deleted)
    return note.get("note_type") == "plain_text" and preserved and deleted

def test_link(c):
    print("\n=== [link] 情况 A：公众号链接，得到服务端抓原文+AI总结 ===")
    if not LINK.startswith("http"):
        print("SKIP：未设置 LINK"); return True
    time.sleep(c.min_interval)
    ok, nid = c.save_link("临时验证-probe-link", LINK)
    print("save_link:", ok, nid)
    note = detail_poll(c, nid)
    content = note.get("content") or ""
    is_summary = len(content) > 80
    print("note_type:", note.get("note_type"), "| AI总结长度:", len(content), "| 是真实总结:", is_summary)
    st, bd = c._call("POST", PREFIX + "/note/delete", {"note_id": nid})
    deleted = st == 200 and (bd.get("success") if isinstance(bd, dict) else False)
    print("cleanup:", deleted)
    return bool(ok and is_summary and deleted)

def test_img(c):
    print("\n=== [img_text] 情况 B：本地图片 OSS上传+得到AI识别 ===")
    if not IMG or not os.path.exists(IMG):
        print("SKIP：未设置有效 IMG"); return True
    time.sleep(c.min_interval)
    ok_img, url = c.upload_image(IMG)
    print("upload_image:", ok_img, (url or "")[:60])
    if not ok_img:
        return False
    time.sleep(c.min_interval)
    ok, nid = c.save_note_with_images("临时验证-probe-img", "描述", [IMG])
    print("save_note_with_images:", ok, nid)
    note = detail_poll(c, nid)
    content = note.get("content") or ""
    print("note_type:", note.get("note_type"), "| AI识别长度:", len(content))
    st, bd = c._call("POST", PREFIX + "/note/delete", {"note_id": nid})
    deleted = st == 200 and (bd.get("success") if isinstance(bd, dict) else False)
    print("cleanup:", deleted)
    return bool(ok and url and deleted)

def main():
    wanted = sys.argv[1:] or ["plain", "link", "img"]
    c = GetNoteClient()
    results = {}
    if "plain" in wanted:
        results["plain"] = test_plain(c)
    if "link" in wanted:
        results["link"] = test_link(c)
    if "img" in wanted:
        results["img"] = test_img(c)
    print("\n=== 结果 ===")
    for k, v in results.items():
        print(f"  {k}: {'PASS' if v else 'FAIL'}")
    print("ALL_OK:", all(results.values()))

if name == "main":
    main()
