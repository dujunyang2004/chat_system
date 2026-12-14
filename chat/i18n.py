"""Small hand-written dictionary for the bilingual interface.

Django's own gettext catalogs would also work, but keeping the course project
self-contained makes it possible to run without compiling .po/.mo files.
"""

from __future__ import annotations

TRANSLATIONS: dict[str, dict[str, str]] = {
    "zh": {
        "brand": "聊天室",
        "tagline": "实时聊天课程项目",
        "login": "登录",
        "register": "注册",
        "logout": "退出",
        "username": "用户名",
        "password": "密码",
        "password2": "重复密码",
        "username_placeholder": "请输入用户名",
        "password_placeholder": "请输入密码",
        "password2_placeholder": "请再次输入密码",
        "login_title": "欢迎回来",
        "login_subtitle": "登录后开始聊天",
        "register_title": "创建账户",
        "register_subtitle": "注册新用户并开始聊天",
        "no_account": "还没有账户？",
        "have_account": "已有账户？",
        "go_register": "去注册",
        "go_login": "去登录",
        "submit_login": "登录",
        "submit_register": "注册并进入",
        "invalid_login": "用户名或密码错误",
        "inactive_account": "该账户已被停用",
        "username_required": "请输入用户名",
        "username_invalid": "用户名只能包含字母、数字以及 @ . + - _",
        "username_taken": "用户名已被使用",
        "username_too_long": "用户名不能超过 150 个字符",
        "password_required": "请输入密码",
        "password_too_short": "密码至少 8 位",
        "password_all_numeric": "密码不能全是数字",
        "password_mismatch": "两次输入的密码不一致",
        "password2_required": "请再次输入密码",
        "feature_realtime": "实时消息",
        "feature_history": "历史记录",
        "feature_rooms": "公共房间与私聊",
        "feature_presence": "在线状态",
        "chat": "聊天",
        "rooms": "聊天列表",
        "new_room": "新建房间",
        "new_direct": "发起私聊",
        "no_rooms": "还没有聊天",
        "no_rooms_hint": "点击上方按钮创建房间或发起私聊",
        "select_room": "选择一个聊天开始",
        "select_room_hint": "从左侧选择房间，或创建新的聊天",
        "group": "公共房间",
        "direct": "私聊",
        "members": "位成员",
        "online": "在线",
        "offline": "离线",
        "connection_connected": "已连接",
        "connection_reconnecting": "重新连接中…",
        "connection_offline": "已断开",
        "send_placeholder": "输入消息，按 Enter 发送",
        "send": "发送",
        "load_older": "加载更早的消息",
        "loading_older": "加载中…",
        "no_messages": "还没有消息，发送第一条吧",
        "today": "今天",
        "yesterday": "昨天",
        "typing_one": "{name} 正在输入…",
        "typing_many": "多人正在输入…",
        "new_room_title": "新建公共房间",
        "new_room_label": "房间名称",
        "room_name_placeholder": "例如：学习讨论",
        "create": "创建",
        "cancel": "取消",
        "close": "关闭",
        "new_direct_title": "发起私聊",
        "new_direct_label": "选择用户",
        "search_users_placeholder": "搜索用户名…",
        "no_users": "暂无其他用户",
        "no_search_results": "没有匹配的用户",
        "start_chat": "开始聊天",
        "room_name_required": "请输入房间名称",
        "room_name_too_long": "房间名称不能超过 80 个字符",
        "room_name_taken": "已存在同名房间",
        "room_created": "房间已创建",
        "direct_created": "私聊已创建",
        "room_not_found": "聊天不存在或你没有权限",
        "room_forbidden": "你没有权限访问该聊天",
        "message_empty": "消息不能为空",
        "message_too_long": "消息不能超过 2000 个字符",
        "self_direct": "不能和自己私聊",
        "user_not_found": "用户不存在",
        "unknown_action": "未知操作",
        "invalid_payload": "请求格式错误",
        "send_failed": "发送失败",
        "error_generic": "操作失败，请稍后重试",
        "messages_load_failed": "加载消息失败",
        "loading": "加载中…",
        "auth_required": "请先登录",
        "menu": "菜单",
        "search": "搜索",
        "language": "语言",
        "account": "账户",
    },
    "ru": {
        "brand": "Чат",
        "tagline": "Учебный проект чата в реальном времени",
        "login": "Вход",
        "register": "Регистрация",
        "logout": "Выйти",
        "username": "Имя пользователя",
        "password": "Пароль",
        "password2": "Повторите пароль",
        "username_placeholder": "Введите имя пользователя",
        "password_placeholder": "Введите пароль",
        "password2_placeholder": "Повторите пароль",
        "login_title": "С возвращением",
        "login_subtitle": "Войдите, чтобы начать общение",
        "register_title": "Создать аккаунт",
        "register_subtitle": "Зарегистрируйтесь и начинайте общаться",
        "no_account": "Нет аккаунта?",
        "have_account": "Уже есть аккаунт?",
        "go_register": "Зарегистрироваться",
        "go_login": "Войти",
        "submit_login": "Войти",
        "submit_register": "Зарегистрироваться и войти",
        "invalid_login": "Неверное имя пользователя или пароль",
        "inactive_account": "Этот аккаунт отключён",
        "username_required": "Введите имя пользователя",
        "username_invalid": "Имя пользователя может содержать только буквы, цифры и символы @ . + - _",
        "username_taken": "Это имя пользователя уже занято",
        "username_too_long": "Имя пользователя не должно превышать 150 символов",
        "password_required": "Введите пароль",
        "password_too_short": "Пароль должен содержать не менее 8 символов",
        "password_all_numeric": "Пароль не может состоять только из цифр",
        "password_mismatch": "Пароли не совпадают",
        "password2_required": "Повторите пароль",
        "feature_realtime": "Сообщения в реальном времени",
        "feature_history": "История сообщений",
        "feature_rooms": "Общие комнаты и личные чаты",
        "feature_presence": "Статус онлайн",
        "chat": "Чаты",
        "rooms": "Список чатов",
        "new_room": "Новая комната",
        "new_direct": "Новый личный чат",
        "no_rooms": "Чатов пока нет",
        "no_rooms_hint": "Нажмите кнопку выше, чтобы создать комнату или начать личный чат",
        "select_room": "Выберите чат, чтобы начать",
        "select_room_hint": "Выберите комнату слева или создайте новый чат",
        "group": "Общая комната",
        "direct": "Личный чат",
        "members": "участников",
        "online": "в сети",
        "offline": "не в сети",
        "connection_connected": "Подключено",
        "connection_reconnecting": "Переподключение…",
        "connection_offline": "Нет соединения",
        "send_placeholder": "Введите сообщение, Enter — отправить",
        "send": "Отправить",
        "load_older": "Загрузить более ранние сообщения",
        "loading_older": "Загрузка…",
        "no_messages": "Сообщений пока нет — отправьте первое",
        "today": "Сегодня",
        "yesterday": "Вчера",
        "typing_one": "{name} печатает…",
        "typing_many": "Несколько человек печатают…",
        "new_room_title": "Новая общая комната",
        "new_room_label": "Название комнаты",
        "room_name_placeholder": "Например: Учёба",
        "create": "Создать",
        "cancel": "Отмена",
        "close": "Закрыть",
        "new_direct_title": "Начать личный чат",
        "new_direct_label": "Выберите пользователя",
        "search_users_placeholder": "Поиск по имени…",
        "no_users": "Других пользователей пока нет",
        "no_search_results": "Пользователи не найдены",
        "start_chat": "Начать чат",
        "room_name_required": "Введите название комнаты",
        "room_name_too_long": "Название комнаты не должно превышать 80 символов",
        "room_name_taken": "Комната с таким названием уже существует",
        "room_created": "Комната создана",
        "direct_created": "Личный чат создан",
        "room_not_found": "Чат не найден или нет доступа",
        "room_forbidden": "У вас нет доступа к этому чату",
        "message_empty": "Сообщение не может быть пустым",
        "message_too_long": "Сообщение не должно превышать 2000 символов",
        "self_direct": "Нельзя начать личный чат с самим собой",
        "user_not_found": "Пользователь не найден",
        "unknown_action": "Неизвестное действие",
        "invalid_payload": "Некорректные данные запроса",
        "send_failed": "Не удалось отправить",
        "error_generic": "Что-то пошло не так. Попробуйте ещё раз",
        "messages_load_failed": "Не удалось загрузить сообщения",
        "loading": "Загрузка…",
        "auth_required": "Сначала войдите",
        "menu": "Меню",
        "search": "Поиск",
        "language": "Язык",
        "account": "Аккаунт",
    },
}

SUPPORTED_LANGUAGES = ("zh", "ru")
DEFAULT_LANGUAGE = "zh"

# The interface displays both languages at once: "中文 / Русский".
# Every key used by templates, forms, JavaScript and JSON error responses is
# looked up here, so all visible text stays bilingual without switching.
BILINGUAL: dict[str, str] = {}
for _key, _zh_value in TRANSLATIONS["zh"].items():
    _ru_value = TRANSLATIONS["ru"].get(_key, "")
    BILINGUAL[_key] = (
        f"{_zh_value} / {_ru_value}" if _ru_value else _zh_value
    )


def resolve_language(session_language: str | None, accept_language: str = "") -> str:
    """Pick a supported language from the session or the browser header."""
    if session_language in SUPPORTED_LANGUAGES:
        return session_language
    if accept_language and accept_language.lower().startswith("ru"):
        return "ru"
    return DEFAULT_LANGUAGE


def get_language(request) -> str:
    session = getattr(request, "session", None)
    session_language = session.get("lang") if session is not None else None
    accept_language = request.headers.get("Accept-Language", "") if hasattr(request, "headers") else ""
    return resolve_language(session_language, accept_language)


def translate(lang: str, key: str) -> str:
    """Return the bilingual text for a message key.

    ``lang`` is kept for backwards compatibility with callers; the interface
    now always shows Chinese and Russian together.
    """
    return BILINGUAL.get(key, key)
