save_note_payload.py —— 得到大脑写入实战辅助脚本（getnote-verify 配套）

解决两个问题：

1. 用 Python 把 payload 写成独立 JSON 文件，规避 shell 嵌套引用吞掉 content 的坑
2. 直接打印可复制执行的 curl 命令（写入类一律用 curl，不用 urllib，避免 405）

用法：
  python3 scripts/save_note_payload.py
  python3 scripts/save_note_payload.py --title "标题" --content-file x.md --kb ndK9LM9J

环境变量（来自 profile .env）：GETNOTE_API_KEY / GETNOTE_CLIENT_ID

--- 脚本完整源码 ---

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
save_note_payload.py —— 得到大脑写入实战辅助脚本（getnote-verify skill 配套）

解决两个问题：
  1) 用 Python 把 payload 写成独立 JSON 文件，规避 shell 嵌套引用吞掉 content 的坑
  2) 直接打印出可直接复制执行的 curl 命令（写入类一律用 curl，不用 urllib）

用法：
  python3 scripts/save_note_payload.py            # 写默认验证笔记
  python3 scripts/save_note_payload.py --title "标题" --content-file x.md --kb ndK9LM9J

环境变量（来自 profile .env）：GETNOTE_API_KEY / GETNOTE_CLIENT_ID
"""
import os, sys, json, argparse

API = "https://openapi.biji.com"
PREFIX = "/open/api/v1/resource"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default="【验证skill】得到大脑连接验证方法 v1.0 (getnote-verify)")
    ap.add_argument("--content-file", help="内容 markdown 文件路径（默认用内置模板）")
    ap.add_argument("--kb", default="ndK9LM9J", help="要加入的知识库 topic_id（留空则不加入）")
    ap.add_argument("--out", default="/tmp/getnote_payload.json")
    args = ap.parse_args()

    if args.content_file and os.path.exists(args.content_file):
        with open(args.content_file, encoding="utf-8") as f:
            content = f.read()
    else:
        content = """# 得到大脑连接验证方法（getnote-verify skill 沉淀）

## 一句话
验证 GetNote OpenAPI 是否打通，只需 2 个只读调用：知识库列表、笔记列表，任一返回 success:true 即连通。

## 鉴权头（实测正确格式）
Authorization: Bearer <GETNOTE_API_KEY>
X-Client-ID: <GETNOTE_CLIENT_ID>
实测必须带 Bearer 前缀。

## 验证命令（只读）
curl -s 'https://openapi.biji.com/open/api/v1/resource/knowledge/list' -H "Authorization: Bearer $GETNOTE_API_KEY" -H "X-Client-ID: $GETNOTE_CLIENT_ID"
返回 {"success":true,...} 即 OK。

## 写入类约束
- 创建间隔 >= 60s（否则 10202/429）
- note/save 异步，轮询 /note/task/progress
- 测试笔记写完务必 /note/delete 清理
- 写入类一律用 curl --data @file，别用 urllib（会 405）
"""

    payload = {"title": args.title, "content": content}
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    print(f"[ok] payload 已写入 {args.out}（内容长度 {len(content)}）")
    print()
    print("=== 复制执行以下命令（写入类用 curl，避 urllib 405）===")
    print(f'curl -s -X POST \'{API}{PREFIX}/note/save\' \\')
    print(f'  -H "Authorization: Bearer $GETNOTE_API_KEY" \\')
    print(f'  -H "X-Client-ID: $GETNOTE_CLIENT_ID" \\')
    print(f'  -H "Content-Type: application/json" \\')
    print(f'  --data @{args.out}')
    if args.kb:
        print()
        print(f'# 写入成功后，把它加入知识库 {args.kb}（把 <NID> 换成返回的 id）：')
        print(f'curl -s -X POST \'{API}{PREFIX}/knowledge/note/batch-add\' \\')
        print(f'  -H "Authorization: Bearer $GETNOTE_API_KEY" \\')
        print(f'  -H "X-Client-ID: $GETNOTE_CLIENT_ID" \\')
        print(f'  -H "Content-Type: application/json" \\')
        print(f'  -d \'{{"topic_id":"{args.kb}","note_ids":["<NID>"]}}\'')
    print()
    print("# 限流：删除旧测试笔记前先 sleep 60s，再：")
    print(f'curl -s -X POST \'{API}{PREFIX}/note/delete\' -H "Authorization: Bearer $GETNOTE_API_KEY" -H "X-Client-ID: $GETNOTE_CLIENT_ID" -H "Content-Type: application/json" -d \'{{"note_id":"<OLD>"}}\'')


if __name__ == "__main__":
    main()
```
