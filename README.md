# 聊天室系统 · Система чата

Python Web 开发课程设计项目：一个使用 **Django 5.2 + SQLite + SSE** 实现的双语实时聊天网站。

界面文字同时显示 **中文和俄语**（格式为“中文 / Русский”），不需要切换。项目只依赖 Django，不需要 Redis、Node.js 或其他额外的服务，使用普通的 `runserver` 就能运行。

## 功能

- 注册、登录、退出；密码使用 Django 的密码哈希，不保存明文。
- 公共聊天室：所有登录用户可以进入，支持新建房间。
- 私聊：任意两个用户之间的一对一聊天，自动复用同一条会话。
- 实时消息：新消息通过 Server-Sent Events 立即推送，不需要刷新页面。
- 历史消息：保存到 SQLite；每个聊天加载最近 50 条，可以继续加载更早的消息。
- 在线状态：显示私聊对象和公共房间成员是否在线。
- “正在输入…”提示。
- 中文 / 俄语双语界面：标题、按钮、表单标签、占位提示、错误信息和实时提示都同时显示两种语言。
- 响应式布局：桌面端使用侧边栏，手机端使用抽屉式侧边栏。
- 基础安全：CSRF 保护、权限检查、输入长度限制、XSS 安全渲染。

## 快速开始

要求：Python 3.11 或更新版本，Django 5.2。

```powershell
cd chat_system
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python manage.py migrate
python manage.py seed_demo        # 可选：创建演示账号和演示聊天
python manage.py runserver 127.0.0.1:8001
```

然后打开 <http://127.0.0.1:8001/>。

Windows 下也可以直接双击 `run.bat`，或者在终端运行：

```powershell
.\run.bat
```

脚本会优先使用项目里的 `.venv`，没有虚拟环境时使用系统中的 Python，并先执行数据库迁移。

如果使用现有的演示数据库（工作区里的 `db.sqlite3`），可以先直接启动；重新初始化时删除 `db.sqlite3`，再执行 `migrate` 和 `seed_demo`。

### 演示账号

运行 `python manage.py seed_demo` 后会创建：

| 用户名 | 密码 |
| --- | --- |
| `demo1` | `DemoPass123!` |
| `demo2` | `DemoPass123!` |

演示账号只用于课程演示，**不要用于公开部署**。

## Git 仓库

项目目录已初始化为本地 Git 仓库，主分支为 `main`。如果还没有配置远程仓库，可以先在 GitHub / GitLab / 学校的 Git 服务上创建一个空仓库，然后执行：

```powershell
git remote add origin <仓库地址>
git push -u origin main
```

查看当前状态：

```powershell
git status
git log --oneline
```

## 界面语言

- 页面上所有界面文字都同时显示中文和俄语，用 ` / ` 分隔，例如：`登录 / Вход`、`新建房间 / Новая комната`。
- 消息内容由用户自己输入，不会被翻译或修改。
- 日期分隔符同时显示中文日期和俄语日期；消息时间使用 24 小时制。
- 原有的语言切换按钮已经移除，页面不需要刷新即可同时阅读两种语言。

## 实时方案

项目使用 **Server-Sent Events（SSE）** 推送实时事件：

1. 每个浏览器标签页打开一个 `/events/?tab=...` 的长连接。
2. Django 视图创建一个订阅者队列（`chat/events.py`）。
3. 发送消息、创建房间、输入状态等 HTTP 请求写入数据库后，把事件放入相关用户的队列。
4. 浏览器通过 `EventSource` 收到 `data: {...}`，更新界面。

这样做的原因：

- 普通 Django `runserver` 就可以直接运行，不需要安装 Channels、Daphne 或 Redis。
- 聊天中所有操作都通过普通 HTTP POST + CSRF 完成，容易用 Django 测试客户端测试。
- 实时推送由 SSE 负责；页面重新连接时会重新拉取房间和消息，避免漏消息。

限制：在线状态和事件队列保存在单个 Python 进程的内存中。使用多个 worker 部署时，应把 `chat/events.py` 换成 Redis pub/sub 或 Django Channels 等共享方案。

## 项目结构

```text
chat_system/
├─ config/                     Django 配置
│  ├─ settings.py
│  ├─ urls.py
│  ├─ asgi.py
│  └─ wsgi.py
├─ chat/
│  ├─ models.py                Room / RoomMember / Message
│  ├─ services.py              数据库业务逻辑
│  ├─ events.py                SSE 事件与在线状态（内存）
│  ├─ views.py                 页面、REST API、SSE 流
│  ├─ forms.py                 注册 / 登录表单
│  ├─ i18n.py                  中俄翻译字典
│  ├─ tests.py                 自动化测试
│  ├─ templates/chat/          页面模板
│  ├─ static/chat/             CSS / JavaScript
│  └─ management/commands/     seed_demo 命令
├─ docs/architecture.md        详细设计说明
├─ docs/application_pages.md   页面、路由和原型说明（俄语）
├─ docs/application_pages.docx 同一说明的 Word 版本
├─ docs/application_models.md  模型、字段、关系和限制说明（俄语）
├─ docs/application_models.docx 同一说明的 Word 版本
├─ docs/er_diagram_models.png  模型的 ER 图
├─ docs/application_templates.md 模板、继承关系和上下文说明（俄语）
├─ docs/application_templates.docx 同一说明的 Word 版本
├─ docs/templates_structure.png 模板继承图
├─ docs/application_users.md   用户、角色、认证和权限说明（俄语）
├─ docs/application_users.docx 同一说明的 Word 版本
├─ docs/users_roles.png        用户角色和权限图
├─ docs/use_case_diagram.png   用例图
├─ docs/architecture_scheme.png 应用架构图
├─ docs/chat_system_presentation.pptx 项目答辩 PPT（15 页，俄语）
├─ docs/predmetnaya_oblast.docx 课程报告章节《Предметная область》（俄语）
├─ requirements.txt
├─ run.bat                     Windows 快速启动脚本
└─ manage.py
```

## 主要接口

| 方法 | 地址 | 作用 |
| --- | --- | --- |
| GET | `/` | 聊天主页面，需要登录 |
| GET/POST | `/login/` | 登录 |
| GET/POST | `/register/` | 注册 |
| POST | `/logout/` | 退出 |
| GET | `/events/?tab=...` | SSE 实时事件流 |
| GET | `/rooms/` | 获取当前用户的聊天列表 |
| POST | `/rooms/create/` | 新建公共房间 |
| POST | `/rooms/<id>/messages/` | 发送消息 |
| GET | `/rooms/<id>/messages/` | 获取历史消息，支持 `limit`、`before` |
| POST | `/direct/<user_id>/` | 获取或创建私聊 |
| POST | `/typing/` | 发送“正在输入”状态 |
| POST | `/presence/leave/` | 页面关闭时移除在线状态 |

所有 POST 接口都需要登录，并要求 Django 的 CSRF token。历史消息接口会检查用户是否有权访问对应聊天。

## 测试

```powershell
python manage.py test chat
```

当前包含 24 个测试，覆盖：

- 注册、登录、退出、密码哈希、中俄双语页面和错误信息。
- 公共房间、私聊、重复房间、私聊幂等性。
- 消息保存、广播、长度限制、分页。
- 私聊权限隔离。
- SSE 事件分发、在线状态、多标签页、页面离开。
- API 的未登录保护。

## 安全说明

- 使用 Django 的认证系统和密码哈希。
- 所有修改操作都经过 CSRF 校验。
- 私聊房间只有两个成员可以访问。
- 消息和用户名在前端使用 `textContent` 渲染，避免把消息当 HTML 执行。
- 服务端检查消息长度、房间名称长度、用户名规则。
- 默认 `DEBUG=True`，适合本地答辩演示；上线前必须设置自己的 `DJANGO_SECRET_KEY`、关闭 `DEBUG` 并配置 `ALLOWED_HOSTS`。

## 可以继续扩展

- 消息编辑、删除和撤回。
- 文件 / 图片上传。
- 未读消息数量。
- 管理员角色和禁言。
- 搜索历史消息。
- Redis 事件总线 + 多进程部署。
- 邮箱验证、登录限流、找回密码。

## 答辩演示建议

1. 用普通窗口登录 `demo1`，用无痕窗口登录 `demo2`。
2. 在公共房间中互相发送中俄双语消息，展示实时出现、历史记录和在线状态。
3. 用 `demo1` 发起私聊，展示 `demo2` 的聊天列表中自动出现会话，而第三个用户无法读取。
4. 展示「正在输入…」、创建公共房间、刷新页面后消息仍然存在。
5. 展示 `python manage.py test chat` 全部通过，以及 `db.sqlite3` 中的消息记录。

---

## Кратко по-русски

Учебный проект **«Система чата»** на Django 5.2. Реализованы регистрация и вход, общие комнаты, личные чаты, история сообщений, статус онлайн, индикатор «печатает…» и двуязычный интерфейс: все надписи одновременно показаны на китайском и русском языках в формате **中文 / Русский**.

Запуск:

```powershell
cd chat_system
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8001
```

Открыть <http://127.0.0.1:8001/>. Демо-пользователи: `demo1` / `DemoPass123!` и `demo2` / `DemoPass123!` (только для демонстрации).

Тесты: `python manage.py test chat`.

В проекте используется **SSE (Server-Sent Events)** вместо WebSocket, чтобы всё работало на обычном Django `runserver` без Redis и Channels. Подробное устройство описано в [docs/architecture.md](docs/architecture.md).
