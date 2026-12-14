# 聊天室系统 — 设计说明

课程：Разработка веб-приложений на Python（Python Web 应用开发）  
题目：Система чата（聊天室系统）  
技术栈：Python 3.11、Django 5.2、SQLite、Server-Sent Events、原生 JavaScript。

## 1. 总体架构

```mermaid
flowchart LR
    B["浏览器<br/>HTML + CSS + JS"] -->|"GET 页面 / 历史消息"| V["Django Views"]
    B -->|"POST 消息 / 房间 / 输入状态<br/>CSRF token"| V
    B <-->|"SSE 长连接 /events/"| S["StreamingHttpResponse"]
    V -->|"Service 层"| DB[("SQLite<br/>users / rooms / messages")]
    V -->|"broadcast(user_ids, event)"| E["内存事件总线<br/>chat/events.py"]
    S -->|"queue.get()"| E
    V --> C["session / auth<br/>数据库认证"]
```

浏览器和 Django 之间有两种通道：

- **普通 HTTP**：页面、注册登录、房间和消息的读取与写入。
- **SSE 长连接**：服务器把 `message.new`、`room.created`、`typing`、`presence.update` 等事件主动推送给浏览器。

选择 SSE 而不是 WebSocket 的原因是当前课程项目只需要“服务器向浏览器推送”；发送消息、创建房间等操作仍使用普通 POST，可以自然地使用 Django 的会话、CSRF 和权限系统。这样不需要额外的 ASGI 服务器和 Redis，普通 `runserver` 即可运行。

### 界面双语设计

`chat/i18n.py` 保存中文和俄语两套字典，并生成统一的 `BILINGUAL` 字典，每个值都是 `中文 / Русский` 的形式。模板上下文、表单标签与错误、JavaScript 字典和服务端 JSON 错误信息都从同一个字典取值，因此页面不需要切换语言，所有界面文字都会同时显示中俄两种语言。

消息正文、用户名和用户自己创建的房间名属于用户输入，不参与翻译。

## 2. 数据库设计

```mermaid
erDiagram
    USER ||--o{ ROOMMEMBER : has
    ROOM ||--o{ ROOMMEMBER : contains
    USER ||--o{ MESSAGE : writes
    ROOM ||--o{ MESSAGE : contains

    USER {
        int id PK
        string username
        string password
        boolean is_active
    }
    ROOM {
        int id PK
        string name
        string kind "group / direct"
        string direct_key "唯一，如 3:17"
        int created_by_id FK
        datetime created_at
    }
    ROOMMEMBER {
        int id PK
        int room_id FK
        int user_id FK
        datetime joined_at
    }
    MESSAGE {
        int id PK
        int room_id FK
        int author_id FK
        text body
        datetime created_at
    }
```

### Room

- `kind = group`：公共房间，所有登录用户都能看到和进入。
- `kind = direct`：私聊房间，只有成员能访问。
- `direct_key`：把两个用户 id 排序后拼成 `最小值:最大值`，并加唯一约束，保证同一对用户只有一个私聊房间。
- 公共房间不依赖 `RoomMember`；私聊一定通过 `RoomMember` 判断权限。

### Message

- 保存原始文本，不在数据库层做 HTML 转义；显示时由前端用 `textContent` 输出，避免 XSS。
- 索引 `(room_id, created_at)` 用于按房间读取历史消息。

## 3. 发送消息的流程

```mermaid
sequenceDiagram
    participant A as Alice (浏览器)
    participant V as Django View
    participant DB as SQLite
    participant E as 事件总线
    participant S as Alice/Bob 的 SSE
    participant B as Bob (浏览器)

    A->>V: POST /rooms/1/messages/ {body}
    V->>V: 检查登录、CSRF、房间权限、长度
    V->>DB: 保存 Message
    V->>E: broadcast(recipient_ids, message.new)
    E->>S: 放入每个在线订阅者的队列
    V-->>A: 201 {message}
    S-->>A: data: {"type":"message.new", ...}
    S-->>B: data: {"type":"message.new", ...}
    B->>B: DOM 插入消息 / 更新侧边栏
```

要点：

- 消息先写数据库再广播，保证刷新页面后历史记录不丢失。
- 发送者自己也会收到 `message.new`；前端按消息 id 去重，避免和 POST 响应重复显示。
- 如果 SSE 连接断开，消息仍然会保存；重新连接后页面会重新请求最近 50 条消息。

## 4. SSE 事件

`GET /events/?tab=<tab_id>` 返回 `text/event-stream`。每次订阅时服务器先发送：

```json
{"type": "presence.snapshot", "online_ids": [1, 2]}
```

之后可能收到：

| 事件 `type` | 数据 | 说明 |
| --- | --- | --- |
| `presence.update` | `user_id`, `online` | 用户上线或离线 |
| `message.new` | `message` | 新消息 |
| `room.created` | `room` | 新公共房间或新私聊 |
| `typing` | `room_id`, `user_id`, `username`, `is_typing` | 输入中状态 |

浏览器端使用：

```js
const source = new EventSource(`/events/?tab=${tabId}`);
source.onmessage = (event) => {
    const data = JSON.parse(event.data);
    // 根据 data.type 更新界面
};
```

EventSource 在断线后会自动重连；重连成功后，前端会重新获取聊天列表和当前聊天的历史消息。

## 5. 在线状态与多标签页

`chat/events.py` 维护：

```text
_subscribers[user_id][subscriber_id] = Subscriber(queue, tab_id)
```

- 一个浏览器标签页对应一个订阅者。
- 同一用户打开多个标签页时，只有第一个标签页让用户变为在线；最后一个标签页关闭后才广播离线。
- 每个 SSE 请求约每 15 秒发送一次 `: keep-alive` 注释，用于检测浏览器是否已经断开。
- 页面关闭时前端通过 `fetch(..., {keepalive: true})` 通知 `/presence/leave/`，使状态尽快变为离线。
- 退出登录时服务器直接清理该用户的全部订阅。

## 6. 权限与安全

| 风险 | 处理方式 |
| --- | --- |
| 明文密码 | 使用 Django 认证系统与内置密码哈希 |
| CSRF | 所有 POST 使用 Django CSRF 中间件，前端从模板读取 token 并放入 `X-CSRFToken` |
| 越权读取私聊 | 每个读取/写入请求都检查 `Room.can_access(user)` |
| XSS | 消息、用户名、房间名均通过 `textContent` 写入 DOM |
| SQL 注入 | 使用 Django ORM，不拼接 SQL |
| 过长输入 | 服务端限制房间名 80 字符、消息 2000 字符 |
| 非授权创建私聊 | 不能和自己私聊；目标用户必须存在且处于激活状态 |
| 会话安全 | Django 默认 session cookie；`HttpOnly` 和 `SameSite=Lax` 已显式设置 |

课程项目未加入登录限流、邮箱验证和消息删除权限；这些可以作为后续扩展。

## 7. 测试策略

测试位于 `chat/tests.py`，使用 Django 自带的测试运行器和内存 SQLite 数据库。

- **页面/认证测试**：注册、重复用户名、密码不一致、登录、退出、中俄双语页面和错误信息。
- **业务/API 测试**：公共房间、私聊、重复房间、私聊幂等、消息分页、消息长度、权限隔离、用户列表。
- **事件总线测试**：在线状态生命周期、多标签页、离开标签页、广播只到达指定用户。
- **密码测试**：数据库中不是明文密码，且哈希可以验证正确/错误密码。

运行：

```powershell
python manage.py test chat
```

## 8. 已知限制与扩展方向

- 事件和在线状态保存在单进程内存中：多 worker 部署需要 Redis 或 Channels。
- 用户列表在打开“发起私聊”时会刷新；如果用户已经打开弹窗，需要重新打开才能看到刚注册的用户。
- 没有附件、消息编辑/删除、未读数和登录限流。
- 使用 SQLite 适合课程演示；生产可以切换到 PostgreSQL，只需修改 `DATABASES` 配置。
- 公共房间对所有激活用户可见，没有“加入/退出房间”的概念，便于课程演示。
