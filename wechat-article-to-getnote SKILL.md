name: wechat-article-to-getnote  
description: 微信公众号文章 / 用户素材 手动收录到「得到大脑」(GetNote) 知识库。情况A：用户发公众号链接 -> 自动提取公众号名(底部卡片名优先) -> 匹配分类表 -> 去重 -> 写入对应知识库；正文/总结走得到服务端 note_type:link 异步抓取+AI总结(不要占位)。情况B：用户直接发图片+文字并指定库 -> 图片走 OSS 两步上传+img_text(得到AI识别+总结)。情况C：用户直接发纯文字并指定库 -> plain_text 原样存(用户规定不总结)。GetNote 图片绝不用 base64 内联(会静默丢图)。适用于已自建 /root/apps/wechat-article-pipeline 项目的场景。

微信公众号文章 -> 得到大脑(GetNote) 手动收录

触发方式（聊天驱动的手动收录，已固化）

本流水线无定时任务、无 Webhook；触发完全靠用户在聊天里发素材，Agent 自动加载本 skill 并执行。这是唯一触发入口：

- 情况 A（链接）：用户发来 `mp.weixin.qq.com/s/...` 链接 → 自动提取公众号名 → 匹配分类表 → 写入对应库（链接走 `note_type:link`，得到服务端抓原文+AI 总结）。
- 情况 B（图片）：用户在聊天里发本地图片 +（可选）文字，并指定存哪个库 → 图片走 OSS 两步上传 + `img_text`（得到 AI 识别+总结）。
- 情况 C（文字）：用户在聊天里发纯文字 + 指定库 → `plain_text` 原样存（用户规定不总结）。

触发关键字（命中即走本 skill）：公众号抓取/收录、文章归库、得到大脑、GetNote、把这段存进投资库、发你个链接收录一下 等。

> 注：调研阶段曾设计每日 06:00 定时抓取（`config/pipeline.yaml` 仍残留 `schedule.cron`），但因微信登录风控（VPS IP 触发登录确认拦截）跑不通，且用户改为"手动发素材收录"，**自动定时已被废弃**。如未来要恢复定时，需先解决登录态（见 pitfall #3）。

项目位置

`/root/apps/wechat-article-pipeline/`（git 仓库 /root/apps，分支 main）

- `scripts/manual_ingest.py` — 主入口（抓取+提取+匹配+写入）
- `config/pipeline.yaml` — 分类表 + 知识库 ID
- `src/getnote_client.py` — GetNote 客户端（base `https://openapi.biji.com`，前缀 `/open/api/v1/resource`）
- venv: `.venv`（含 requests/beautifulsoup4/lxml/pyyaml/playwright），用 `.venv/bin/python` 跑

凭证（不要明文写文件）

在 `~/.hermes/profiles/dedao/.env`：`GETNOTE_API_KEY`、`GETNOTE_CLIENT_ID`。  
脚本读取该 .env 经 getnote_client 注入。

知识库 ID（实测）

- 公众号-亚马逊 = `JawjL2rY`
- 公众号-投资 = `JlWoNw80`
- 公众号-知识产权 = `JobN6zO0`

分类表格式（config/pipeline.yaml）

```yaml
getnote:
  knowledge_bases:
    amazon:     { name: "公众号-亚马逊",   kb_id: "JawjL2rY" }
    investment: { name: "公众号-投资",     kb_id: "JlWoNw80" }
    ip:         { name: "公众号-知识产权", kb_id: "JobN6zO0" }
accounts:
  amazon:
    - { nickname: "宝力鸥", alias: "" }
    - { nickname: "跨境电商长期主义", alias: "SellerMarketing" }
  investment:
    - { nickname: "小潴创投", alias: "xiaozhuchuangtou" }
    - { nickname: "情绪流老钱", alias: "" }
  ip:
    - { nickname: "跨境侵权哥", alias: "" }
```

- 每项 `{nickname, alias}`；`alias` = 文章页 `window.alias`（微信号），比昵称稳。
- 匹配优先级：alias 精确 > 昵称精确。
- alias 留空没关系：发该号链接时脚本从 `window.alias` 自动反查并写回 yaml（backfill_alias）。

运行

情况 A：公众号文章链接（自动识别库）

```bash
cd /root/apps/wechat-article-pipeline
.venv/bin/python scripts/manual_ingest.py "<链接1>" ["<链接2>" ...]
# 或批量： cat links.txt | .venv/bin/python scripts/manual_ingest.py -
```

- 每条链接间隔 ≥60s（GetNote 限流 1篇/分钟，10202/429）；脚本已内置 sleep。
- 输出：提取信息、归类(by alias/nickname)、写入 note_id、汇总 [OK]/[DUP]/[SKIP]/[ERROR]。
- SKIP/ERROR：公众号不在分类表 -> 跳过并报错（用户规则：不建兜底库）。
- DUP：标题(含日期前缀)已在该库 -> 去重跳过。
- 正文/总结：用得到的 AI，不要占位（见 pitfall #2）。情况 A 应走 `note_type:"link"`，让得到服务端抓原文并 AI 总结。

情况 B：用户直接发 图片 + 文字，指定库（scripts/manual_save.py）

```bash
# 文字 + 图片 存到「投资」库
.venv/bin/python scripts/manual_save.py --kb 投资 "文字内容" 图片1.png [图片2.jpg ...]
# 自定义标题
.venv/bin/python scripts/manual_save.py --kb JawjL2rY --title "自定义标题" "文字" a.png
# 文字从 stdin
echo "文字" | .venv/bin/python scripts/manual_save.py --kb 知识产权 - a.png
```

- `--kb` 可填 **库名子串**（亚马逊/投资/知识产权）或 **直接 kb_id**（JawjL2rY/JlWoNw80/JobN6zO0）。
- 标题默认 `{今天} {首行文字或'图片笔记'}`；`--title` 覆盖。
- 图片 = 本地文件路径；脚本走 OSS 两步上传（`upload_image`）拿 `access_url`，再用 `note_type:img_text` + `image_urls` 异步保存（见 pitfall #6）。**绝不用 base64 内联到 `/note/save`**。
- 限流同样 ≥60s/篇；多条图片笔记需间隔。
- 去重：同库同名标题跳过。
- getnote_client 提供 `upload_image(path)` 与 `save_note_with_images(title, content, image_paths)`。

情况 C：用户直接发 纯文字（无图片），指定库

```bash
# 纯文字（无图）存到「投资」库
echo "【7月10日收盘观点】..." | .venv/bin/python scripts/manual_save.py --kb 投资 -
# 或一行内联
.venv/bin/python scripts/manual_save.py --kb 投资 "【7月10日收盘观点】今日市场震荡调整……"
```

- ⚠️ 用户规定：文字不总结、原样存。 `manual_save.py` 已按分支处理：**有图 → `save_note_with_images`(img_text，得到AI总结)；无图 → `save_plain_text`(plain_text，原样、同步、无AI)**。
- 踩坑历史：本流水线曾因 `manual_save.py` 对纯文字也调 `save_note_with_images`（视为 img_text）而被得到 AI 处理，违背"文字不总结"规则。**务必确认无图时走 `save_plain_text`**（见 `scripts/manual_save.py` 的 `if imgs:` 分支）。
- 标题默认 `{今天} {首行文字}`，如 `2026-07-11 【7月10日收盘观点】`。

三态统一规则（关键）


| 素材       | note_type    | 得到 AI        | 方法                      |
| -------- | ------------ | ------------ | ----------------------- |
| 链接（情况 A） | `link`       | ✅ 抓原文+总结（异步） | `save_link`             |
| 图片（情况 B） | `img_text`   | ✅ 识别+总结（异步）  | `save_note_with_images` |
| 文字（情况 C） | `plain_text` | ❌ 不总结，原样     | `save_plain_text`       |


"追加笔记"= 链接/图片保存时服务端已把总结写进笔记本体，存入即完成；文字按用户规定原样存。

> 回写入库后"立即可查 ≠ 立即可读"：新建笔记 `GET /note/detail` 有 1-2s 读延迟，验证脚本须轮询 detail 直到 `note_type` 非空（见 pitfall #15）。

已踩坑 / 关键事实（必读）

1. 公众号名提取：`#js_name` 返回的是「作者/转载署名」而非公众号名（如小潴创投文章里 js_name=小潴妖）。正确来源是静态 HTML 内嵌配置 `nick_name`/`subject_name`/`window.name`，即底部点赞/收藏卡片显示的名字。extract_info 已按此优先。
2. ⚠️ 公众号正文/总结：得到的服务端能抓，别用占位（关键修正）。微信正文 `#js_content` 是客户端动态渲染，我的 Linux 服务器抓不到（headless Chrome 也拿不到），**但 GetNote 自己的服务端能抓到**。实测：情况 A 用 `note_type:"link"` + `link_url` 提交公众号链接，得到服务端**异步抓取原文并生成 1700+ 字真实 AI 总结**（含表格/章节），远超"原文链接占位"。所以 `manual_ingest.py` **已改为** `note_type:"link"` + 轮询（与图片同套异步机制），让每条入库文章自带得到的 AI 总结，而非占位。**"正文需打开原文查看：URL"占位是错误的旧做法**（误以为正文不可达），已废弃。
3. 微信登录风控：VPS IP 触发登录确认拦截（weread / 公众号 exporter 都中招）。本流水线不登录，只抓公开文章页，规避此问题。
4. GetNote 列表/详情端点：`/knowledge/list` 必须是 **GET**（POST 才 404，别因此以为列表端点都废）。图片是否真入库的权威验证端点是 `GET /note/detail?id={note_id}`（`?id=` 查询参数）。`/note/list`、`/note/get` 等盲猜形态仍 404。**不要靠盲猜 API 验证写入**；最终请用户在网页/App 肉眼确认。
5. ⚠️ 图片上传（情况 B）正确做法，必修：GetNote 图片不能内联 base64 到 `/note/save`——那样会返回 200+note_id 但**静默丢弃图片（假成功）**，本流水线就曾因此被用户发现"图片存入失败"。正确三步：①`GET /image/upload_token?count=1&mime_type=jpg` 取 OSS 凭证；②严格按 `key→OSSAccessKeyId→policy→signature→callback→Content-Type→file` 顺序 POST 到 OSS host，拿 `access_url`；③`POST /note/save` 用 `note_type:"img_text"` + `image_urls:[access_url]`，返回 `data.tasks[0].task_id`，**轮询** `/note/task/progress` 到 success。`src/getnote_client.py` 的 `upload_image()` + `save_note_with_images()` 已实现。图片凭证端点叫 `/image/upload_token`（GET），不是 `/image/upload`（404）。完整形态见 `references/getnote_api.md`。
6. 验证图片真进了库（避免假成功）：不能用「save 返回 200」当证据。必须用 `GET /note/detail?id={note_id}`，看 `data.note.content` 是否出现 AI 识别文本（图片被后端处理才会有）。本轮实测真实截图存后 detail 出现"李轩群A股大盘周评：大开大合、择机价差"总结 → 证明图真进去了。纯色块等无意义图后端会失败 `生成笔记失败，请手动重试`（后端拒收，非 bug）。
7. img_text 标题会被 AI 重写（吞掉日期前缀）：图片笔记异步处理完成后，得到服务端会用图片识别结果重写 note 标题，覆盖你 save 时传的 title（含日期前缀）。修复：轮询成功后 `GET /note/detail?id=` 取回最终 title，若不以当天 `YYYY-MM-DD` 开头则 `POST /note/update {"note_id":..,"title":"日期 原title"}` 补回前缀（已固化进 save_note_with_images）。`/note/save` 仅新建不支持编辑，改标题用 `/note/update`。链接笔记（link 类型）同样会被服务端改写标题 → 同一补前缀逻辑也适用，manual_ingest 改 link 类型时要加。
8. 流程升级（得到 AI 总结）：三类素材统一"存即得 AI 总结/原样"。
  - 链接：`note_type:"link"` + `link_url` + 轮询 → 得到服务端**异步抓原文 + AI 总结**（实测 1700-2300 字真实总结，远超本地能抓的）。manual_ingest 已改为 save_link。
  - 图片：`note_type:"img_text"` + OSS上传 + 轮询 → 得到 AI 识别图+总结（标题会被 AI 重写，需补日期前缀，见第9条）。
  - 文字：用户规定不总结，plain_text 原样存（save_plain_text）。
  - "追加笔记"= 链接/图片保存时服务端已把总结写进笔记本体，存入即完成。
9. 去重注意：note_exists 按"同库同名标题"判重（GET /knowledge/notes）。链接笔记是异步入库，KB 列表有短暂延迟；同一链接不要连发。日常不同链接不会重复。手动重跑测试可能造重复，需肉眼/列表核对后删多余条。
10. 文字类得到的 AI 不总结：GetNote 仅对 link(抓URL)/img(视觉) 做 AI 总结，plain_text 无总结接口。要总结文字只能用外部模型（本流程按用户规定不对文字总结）。
11. 反幻觉：异步任务（链接/图片）必须轮询到 success/failed，不得假设完成；`success:false` 必须报告不得静默；未实际调用不得声称"已保存"。
12. ⚠️ 新建笔记的 detail 有 1-2s 读延迟（验证假阴性陷阱）：笔记刚 `save` 成功（即使同步 plain_text），`GET /note/detail?id=` 在头 1-2s 可能返回 `data.note.note_type: None`、content 为空（后端异步落库延迟）。ad-hoc 验证脚本若只 `time.sleep(2)` 后读 detail 就断言，会误报"类型丢失/内容未原样"。正确写法：轮询 `for _ in range(10): time.sleep(1); detail=...; if note.get('note_type'): break` 直到 `note_type` 非空再断言。本会话因此把第一次 ad-hoc 验证误判失败、复跑轮询版才 PASS。链接/图片异步笔记读 detail 同样要等轮询任务完成。

> GetNote API 的端点、参数形态、限流、反幻觉边界全部实测/官方整理在 **`references/getnote_api.md`**（知识库），改客户端逻辑前先读它。

待办（用户已知、尚未实现）

- [x] ~~`manual_ingest.py`情况 A 由"链接占位"改为`note_type:"link"` + 轮询~~ **已完成**（save_link + 补日期前缀已固化）。
- [x] ~~`manual_save.py`纯文字（无图）改走`save_plain_text`（原样存，不总结）~~ **已完成**（曾误走 img_text 被 AI 处理，已修复：有图→img_text / 无图→plain_text 分支）。
- [x] ~~封装 `scripts/search.py`（全局/指定库 recall）~~ **已完成**（见 scripts/search.py，支持 `--kb 库名|kb_id` 指定库 / 缺省全局；语义搜索入口）。

运行记录（实测证据，非占位）

- 情况 A（链接）：`https://mp.weixin.qq.com/s/f0Mome7gBuS5IqlhoIZMfA` → 提取"情绪流老钱" → 投资库 → `note_type:link` 得到 AI 总结 1417 字 → note_id=1915307562190880224 ✅
- 情况 B（图片）：用户截图（李轩群A股周评）→ 投资库 → `img_text` 得到 AI 识别+总结 → note_id=1915304091857305056 ✅
- 情况 C（文字）：用户发"【7月10日收盘观点】…" → 投资库 → `plain_text` 原样 303 字 → note_id=1915308044301009776 ✅（detail 核对 note_type=plain_text、content 开头一致）
- 验证脚本：经 `manual_save.py` CLI 入口（`--kb 投资 -`，stdin 喂文字）复验无图分支 → note_id=1915308458765488328，detail 轮询得 `note_type=plain_text`、content 原样、delete 成功 → `CLI_BRANCH_VERIFY_OK: True`。

验证方式（无测试套件，用 ad-hoc 临时脚本）

1. 编译：`.venv/bin/python -m py_compile scripts/manual_ingest.py scripts/manual_save.py`
2. 可复用冒烟脚本：`scripts/probe_flow.py`（已随 skill 提供，覆盖 plain/link/img 三态）——真实写入→detail轮询核验→清理，绝不留测试笔记。链接/图片异步会 sleep 65s，**务必后台跑**（命令加 `background=true` + `notify_on_complete=true`）。复制修改它而非每次手敲。
3. 真实 e2e：临时脚本 fetch 真实链接 -> extract_info -> match -> save_link -> add_note_to_kb -> 清理删除；断言关键值（昵称/alias/归类/写成功/AI总结长度）。跑完即删临时脚本，并在测试后删掉写入的测试笔记（确认 delete 返回成功）。
4. 不要依赖浏览器/盲猜 API 做"证明"；让用户肉眼确认。图片是否真入库必须用 `GET /note/detail?id=`。
5. ⚠️ ad-hoc 验证读 detail 必须轮询：断言 `note_type`/content 前，循环 `GET /note/detail?id=` 直到 `note.get('note_type')` 非空（最多 ~10s），否则 1-2s 读延迟会导致假阴性（见 pitfall #15）。不要只 `time.sleep(2)` 就断言。
6. 经真实 CLI 入口验证最稳：验证 `manual_save.py` 分支时，直接 `echo "..." | .venv/bin/python scripts/manual_save.py --kb 投资 -`（而非只调 helper），解析其打印的 `note_id`，再 detail 轮询 + delete。这样覆盖的是真实入口而非内部函数。
7. 这是 ad-hoc 验证，非 suite-green（本项目无正式测试套件）。临时脚本放 `/tmp`（OS 安全路径），跑完即删，不留项目里。

> 配套文件（随 skill 提供，均已补齐）：
>
> - `references/getnote_api.md` — GetNote API 实测参考（端点/限流/三种 note_type/图片OSS上传/recall）。改 `src/getnote_client.py` 前先读。
> - `scripts/probe_flow.py` — 三态冒烟脚本（plain/link/img），真实写入→detail轮询核验→删除，绝不留测试笔记。
> - `scripts/search.py` — recall 语义搜索封装（`--kb 库名|kb_id` 指定库 / 缺省全局）。
> - `templates/pipeline.yaml` — 分类表+知识库配置模板（已验证的 KB ID 与 12 个公众号分类），复制修改即可复用。  
> skill 脚本统一引用项目固定路径 `ROOT=/root/apps/wechat-article-pipeline`（见各脚本头部），无需复制到项目内。  
> 汇总表：公众号 | 归类库 | note_id | 状态；未归类号明确标 SKIP+原因。
