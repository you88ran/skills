GetNote（得到大脑）API 实测参考

> 整理自官方 `home/.openclaw/workspace/skills/getnote/references/*` + 本项目 `/root/apps/wechat-article-pipeline` 实测。
> 改 `src/getnote_client.py` 前先读本文件。

Base / 前缀

- base: `https://openapi.biji.com`
- 所有资源端点前缀：`/open/api/v1/resource`
- 鉴权头：`X-Client-ID: {GETNOTE_CLIENT_ID}`、`Authorization: {GETNOTE_API_KEY}`
- 凭证在 `~/.hermes/profiles/dedao/.env`，**不要明文写进项目文件**。

限流（实测硬限）

- 新建笔记：1 篇/分钟（429 / 错误码 10202）。脚本每篇必须 `sleep >= 60s`（getnote_client 内置 `min_interval=60`）。前台命令 60s 上限，长流程（65s sleep + 轮询）**必须后台跑**。
- 错误码表：10000 参数错误 / 10001 鉴权失败 / 10100 数据不存在 / 10202 QPS 限流 / 42900 配额限流 / 50000 系统错误。
- `success:false` 必须向上报告，**不得静默**。

新建笔记 `POST /open/api/v1/resource/note/save`

请求体字段：


| 字段           | 必填          | 说明                                     |
| ------------ | ----------- | -------------------------------------- |
| `title`      | 否           | 标题                                     |
| `content`    | 否           | Markdown 正文                            |
| `note_type`  | 否           | `plain_text`(默认) / `link` / `img_text` |
| `link_url`   | link 必填     | 链接 URL                                 |
| `image_urls` | img_text 必填 | OSS `access_url` 列表                    |
| `tags`       | 否           | 标签名数组                                  |


返回行为：

- `plain_text`：**同步**，`data.note_id` 直接返回。
- `link`（分享链接 biji.com/...）：同步返回。
- `link`（普通链接）/ `img_text`：返回 `data.tasks[0].task_id`，**必须轮询** `GET /open/api/v1/resource/note/task/progress?task_id=..` 到 `status=success/failed`。

三种 note_type 的「得到 AI 行为」（本项目关键规则）


| 类型           | 得到服务端行为                 | 本项目用途                          |
| ------------ | ----------------------- | ------------------------------ |
| `plain_text` | 无 AI 总结，内容原样            | 用户发纯文字（情况 C）→ 原样存，不总结          |
| `link`       | 服务端抓取原文 + AI 总结，异步      | 公众号链接（情况 A）→ save_link         |
| `img_text`   | 服务端识别图 + AI 总结，异步，会重写标题 | 用户发图片（情况 B）→ 上传 OSS + img_text |


⚠️ 文字类要总结只能用外部模型；GetNote 只对 link/img 做 AI 总结，plain_text 无总结接口。

图片上传（img_text 必走，两步 OSS）

1. `GET /open/api/v1/resource/image/upload_token?count=1&mime_type=jpg` → 取 `data.tokens[0]`（host/object_key/accessid/policy/signature/callback/access_url/oss_content_type）。
2. `POST {host}`，**字段顺序严格**：`key → OSSAccessKeyId → policy → signature → callback → Content-Type → file`（multipart form-data），拿 `access_url`。
3. `note_type:img_text` + `image_urls:[access_url]` 保存，轮询任务。

⚠️ **绝不用 base64 内联 `images` 到 /note/save**：返回 200+note_id 但**静默丢图（假成功）**。凭证端点是 `/image/upload_token`（GET），不是 `/image/upload`（404）。

标题被 AI 重写（img_text / link 异步）

异步处理完成后，服务端用识别/抓取值重写标题，吞掉你传入的 `YYYY-MM-DD`  前缀。修复：轮询成功后 `GET /note/detail?id=` 取回最终 title，若不以当天日期开头则 `POST /note/update {"note_id":..,"title":"日期 原title"}` 补回。`/note/save` 仅新建不支持编辑，改标题用 `/note/update`。

详情 / 列表（验证写成功用这些，别盲猜）

- `GET /open/api/v1/resource/note/detail?id={note_id}` —— 看 `data.note.content`/`note_type`/`title`。**权威验证端点**。
- `GET /open/api/v1/resource/knowledge/list` —— **必须是 GET**（POST 会 404）。
- `GET /open/api/v1/resource/knowledge/notes?topic_id={kb_id}&limit=50` —— 取库内笔记（去重核对）。
- ⚠️ `/note/list`、`/note/get` 等形态 404，别用。
- 新建笔记 detail 有 1-2s 读延迟：刚 save 成功，`GET /note/detail` 可能返回 `note_type:None`/空 content（异步落库）。验证脚本要**轮询 detail 直到 `note_type` 非空**（最多 ~10s）再断言，否则假阴性。

删除

- `POST /open/api/v1/resource/note/delete {"note_id":..}` → `success:true` 即删除成功。测试笔记务必清理。

语义搜索 recall（「调用得到的 AI」能力出口）

- 全局：`POST /open/api/v1/resource/recall {"query":..,"top_k":..}` → 返回 title + content 摘要 + note_id，语义级。
- 指定库：`POST /open/api/v1/resource/recall/knowledge {"topic_id":..,"query":..,"top_k":..}`。
- scope：`note.recall.read` / `note.topic.recall.read`。
- 封装建议：`scripts/search.py`（本项目尚未实现，待办）。
