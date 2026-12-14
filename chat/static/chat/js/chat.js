(function () {
    "use strict";

    const configNode = document.getElementById("chat-config");
    if (!configNode) {
        return;
    }

    let config;
    try {
        config = JSON.parse(configNode.textContent);
    } catch (error) {
        return;
    }

    const t = config.t || {};
    const lang = config.lang === "ru" ? "ru" : "zh";
    const locale = lang === "ru" ? "ru-RU" : "zh-CN";
    const currentUser = {
        id: Number(config.currentUser.id),
        username: String(config.currentUser.username),
    };

    const csrfToken = (
        document.querySelector('meta[name="csrf-token"]') || { content: "" }
    ).content;
    const ROOMS_URL = "/rooms/";
    const USERS_URL = "/users/";
    const MESSAGES_URL = (roomId) => `/rooms/${roomId}/messages/`;
    const EVENTS_URL = (tabId) => `/events/?tab=${encodeURIComponent(tabId)}`;
    const ACTIVE_ROOM_KEY = `chat_active_room_${currentUser.id}`;

    const el = (tag, className, text) => {
        const node = document.createElement(tag);
        if (className) {
            node.className = className;
        }
        if (text !== undefined) {
            node.textContent = text;
        }
        return node;
    };

    const initial = (name) => {
        const value = String(name || "?").trim();
        return value ? value.charAt(0).toUpperCase() : "?";
    };

    const makeTabId = () => {
        try {
            if (window.crypto && typeof window.crypto.randomUUID === "function") {
                return window.crypto.randomUUID();
            }
        } catch (error) {
            // Fall back below.
        }
        return `tab-${Date.now()}-${Math.random().toString(16).slice(2)}`;
    };

    // A new page load intentionally gets a new id. Old pagehide beacons can
    // therefore never remove the subscription created by the new page.
    const tabId = makeTabId();

    const normalizeMessage = (message) => ({
        id: Number(message.id),
        room_id: Number(message.room_id),
        author_id: Number(message.author_id),
        author_username: String(message.author_username || ""),
        body: String(message.body || ""),
        created_at: message.created_at,
    });

    const normalizeRoom = (room) => ({
        id: Number(room.id),
        kind: room.kind === "direct" ? "direct" : "group",
        name: String(room.name || ""),
        member_count: Number(room.member_count || 0),
        peer_id: room.peer_id === null || room.peer_id === undefined ? null : Number(room.peer_id),
        peer_username: room.peer_username || "",
        last_message: room.last_message ? normalizeMessage(room.last_message) : null,
        created_at: room.created_at,
    });

    const parseDate = (value) => {
        const date = new Date(value);
        return Number.isNaN(date.getTime()) ? new Date() : date;
    };

    const startOfDay = (date) => new Date(date.getFullYear(), date.getMonth(), date.getDate());
    const sameDay = (left, right) =>
        startOfDay(left).getTime() === startOfDay(right).getTime();
    const dayKey = (date) =>
        `${date.getFullYear()}-${date.getMonth() + 1}-${date.getDate()}`;

    const timeFormatter = new Intl.DateTimeFormat(locale, {
        hour: "2-digit",
        minute: "2-digit",
    });
    const dateFormatterZh = new Intl.DateTimeFormat("zh-CN", {
        year: "numeric",
        month: "long",
        day: "numeric",
    });
    const dateFormatterRu = new Intl.DateTimeFormat("ru-RU", {
        year: "numeric",
        month: "long",
        day: "numeric",
    });
    const fullFormatterZh = new Intl.DateTimeFormat("zh-CN", {
        year: "numeric",
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
    });
    const fullFormatterRu = new Intl.DateTimeFormat("ru-RU", {
        year: "numeric",
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
    });
    const pad2 = (value) => String(value).padStart(2, "0");

    const formatTime = (date) => timeFormatter.format(date);

    const formatDateLabel = (date) => {
        const today = new Date();
        if (sameDay(date, today)) {
            return t.today;
        }
        const yesterday = new Date(today);
        yesterday.setDate(today.getDate() - 1);
        if (sameDay(date, yesterday)) {
            return t.yesterday;
        }
        return `${dateFormatterZh.format(date)} / ${dateFormatterRu.format(date)}`;
    };

    const formatSidebarTime = (value) => {
        if (!value) {
            return "";
        }
        const date = parseDate(value);
        const now = new Date();
        if (sameDay(date, now)) {
            return timeFormatter.format(date);
        }
        const monthDay = `${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
        if (date.getFullYear() === now.getFullYear()) {
            return monthDay;
        }
        return `${date.getFullYear()}-${monthDay}`;
    };

    const state = {
        rooms: new Map(),
        users: (config.users || []).map((user) => ({
            id: Number(user.id),
            username: String(user.username),
        })),
        online: new Set((config.onlineIds || []).map(Number)),
        activeRoomId: null,
        messages: [],
        messageIds: new Set(),
        hasMore: false,
        oldestId: null,
        loadToken: 0,
        stream: null,
        hasConnectedBefore: false,
        intentionalClose: false,
        hasLeftPresence: false,
        connection: "reconnecting",
        typingUsers: new Map(),
        typingSent: false,
        typingRoomId: null,
        lastTypingSentAt: 0,
        typingStopTimer: null,
        pendingRoomCreate: false,
        pendingDirectId: null,
        lastFailedBody: "",
        toastTimer: null,
    };

    for (const room of config.rooms || []) {
        const normalized = normalizeRoom(room);
        state.rooms.set(normalized.id, normalized);
    }

    const dom = {
        sidebar: document.getElementById("sidebar"),
        sidebarToggle: document.getElementById("sidebar-toggle"),
        sidebarBackdrop: document.getElementById("sidebar-backdrop"),
        newRoomBtn: document.getElementById("new-room-btn"),
        newDirectBtn: document.getElementById("new-direct-btn"),
        roomList: document.getElementById("room-list"),
        connectionDot: document.getElementById("connection-dot"),
        connectionLabel: document.getElementById("connection-label"),
        emptyState: document.getElementById("empty-state"),
        chatView: document.getElementById("chat-view"),
        chatHeaderAvatar: document.getElementById("chat-header-avatar"),
        chatTitle: document.getElementById("chat-title"),
        chatSubtitle: document.getElementById("chat-subtitle"),
        messagesScroll: document.getElementById("messages-scroll"),
        messageList: document.getElementById("message-list"),
        loadOlder: document.getElementById("load-older"),
        noMessages: document.getElementById("no-messages"),
        typingIndicator: document.getElementById("typing-indicator"),
        composer: document.getElementById("composer"),
        messageInput: document.getElementById("message-input"),
        sendButton: document.getElementById("send-button"),
        roomDialog: document.getElementById("room-dialog"),
        roomForm: document.getElementById("room-form"),
        roomName: document.getElementById("room-name"),
        roomError: document.getElementById("room-error"),
        directDialog: document.getElementById("direct-dialog"),
        userSearch: document.getElementById("user-search"),
        userPicker: document.getElementById("user-picker"),
        toast: document.getElementById("toast"),
        logoutForm: document.getElementById("logout-form"),
    };
    const roomSubmitButton = dom.roomForm.querySelector('button[type="submit"]');

    const getActiveRoom = () => (
        state.activeRoomId ? state.rooms.get(state.activeRoomId) : undefined
    );

    const isOnline = (userId) => state.online.has(Number(userId));

    const roomActivity = (room) => {
        const value = room.last_message ? room.last_message.created_at : room.created_at;
        return parseDate(value).getTime();
    };

    const sortedRooms = () => Array.from(state.rooms.values()).sort(
        (left, right) => roomActivity(right) - roomActivity(left) || right.id - left.id
    );

    const saveActiveRoom = () => {
        try {
            if (state.activeRoomId) {
                window.localStorage.setItem(ACTIVE_ROOM_KEY, String(state.activeRoomId));
            }
        } catch (error) {
            // localStorage may be unavailable in private mode.
        }
    };

    const readActiveRoom = () => {
        try {
            const value = Number(window.localStorage.getItem(ACTIVE_ROOM_KEY));
            return Number.isFinite(value) && value > 0 ? value : null;
        } catch (error) {
            return null;
        }
    };

    const formatPreview = (room) => {
        if (!room.last_message) {
            return t.no_messages;
        }
        const body = String(room.last_message.body || "").replace(/\s+/g, " ").trim();
        if (room.kind === "group") {
            return `${room.last_message.author_username}: ${body}`;
        }
        return body;
    };

    const showToast = (text) => {
        window.clearTimeout(state.toastTimer);
        dom.toast.textContent = text;
        dom.toast.hidden = false;
        state.toastTimer = window.setTimeout(() => {
            dom.toast.hidden = true;
        }, 3600);
    };

    const showRoomError = (text) => {
        dom.roomError.textContent = text;
        dom.roomError.hidden = false;
    };

    const hideRoomError = () => {
        dom.roomError.textContent = "";
        dom.roomError.hidden = true;
    };

    const setRoomBusy = (busy) => {
        roomSubmitButton.disabled = busy;
        dom.roomName.disabled = busy;
    };

    const setSidebarOpen = (open) => {
        dom.sidebar.classList.toggle("open", open);
        dom.sidebarToggle.setAttribute("aria-expanded", String(open));
        dom.sidebarBackdrop.hidden = !open;
    };

    const closeSidebar = () => setSidebarOpen(false);

    const updateConnection = (status) => {
        state.connection = status;
        dom.connectionDot.className = `connection-dot ${status}`;
        if (status === "connected") {
            dom.connectionLabel.textContent = t.connection_connected;
        } else if (status === "offline") {
            dom.connectionLabel.textContent = t.connection_offline;
        } else {
            dom.connectionLabel.textContent = t.connection_reconnecting;
        }
    };

    const updateComposer = () => {
        const hasText = dom.messageInput.value.trim().length > 0;
        dom.sendButton.disabled = !state.activeRoomId || !hasText;
    };

    const resizeInput = () => {
        dom.messageInput.style.height = "auto";
        dom.messageInput.style.height = `${Math.min(dom.messageInput.scrollHeight, 160)}px`;
    };

    const isNearBottom = () => {
        const element = dom.messagesScroll;
        return element.scrollHeight - element.scrollTop - element.clientHeight < 140;
    };

    const scrollToBottom = (force) => {
        if (!force && !isNearBottom()) {
            return;
        }
        window.requestAnimationFrame(() => {
            dom.messagesScroll.scrollTop = dom.messagesScroll.scrollHeight;
        });
    };

    const updateNoMessages = () => {
        const hasMessages = state.messages.length > 0;
        dom.noMessages.hidden = hasMessages;
        if (!hasMessages) {
            dom.noMessages.textContent = t.no_messages;
        }
    };

    const updateLoadOlder = () => {
        dom.loadOlder.hidden = !(
            state.activeRoomId && state.messages.length > 0 && state.hasMore
        );
        dom.loadOlder.disabled = false;
        dom.loadOlder.textContent = t.load_older;
    };

    const createRoomItem = (room) => {
        const button = el("button", `room-item${room.id === state.activeRoomId ? " active" : ""}`);
        button.type = "button";
        button.dataset.roomId = String(room.id);

        const avatar = el(
            "span",
            `room-avatar ${room.kind}`,
            room.kind === "group" ? "#" : initial(room.name || room.peer_username)
        );
        if (room.kind === "direct") {
            const online = room.peer_id !== null && isOnline(room.peer_id);
            const dot = el("span", `presence-dot ${online ? "online" : "offline"}`);
            dot.title = online ? t.online : t.offline;
            avatar.append(dot);
        }

        const main = el("span", "room-main");
        const topline = el("span", "room-topline");
        const name = el("span", "room-name", room.name || (room.kind === "group" ? t.group : t.direct));
        const time = el(
            "span",
            "room-time",
            formatSidebarTime(room.last_message ? room.last_message.created_at : room.created_at)
        );
        topline.append(name, time);

        const preview = el("span", "room-preview", formatPreview(room));
        main.append(topline, preview);
        button.append(avatar, main);
        button.addEventListener("click", () => selectRoom(room.id));
        return button;
    };

    function renderRoomList() {
        dom.roomList.replaceChildren();
        const rooms = sortedRooms();
        if (!rooms.length) {
            const empty = el("div", "room-empty");
            empty.append(
                el("strong", "", t.no_rooms),
                el("span", "", t.no_rooms_hint)
            );
            dom.roomList.append(empty);
            return;
        }
        for (const room of rooms) {
            dom.roomList.append(createRoomItem(room));
        }
    }

    const updateChatHeader = () => {
        const room = getActiveRoom();
        if (!room) {
            dom.chatView.hidden = true;
            dom.emptyState.hidden = false;
            return;
        }

        dom.emptyState.hidden = true;
        dom.chatView.hidden = false;
        dom.chatTitle.textContent = room.name || (room.kind === "group" ? t.group : t.direct);
        dom.chatHeaderAvatar.textContent = room.kind === "group" ? "#" : initial(room.name || room.peer_username);
        dom.chatHeaderAvatar.className = `chat-header-avatar ${room.kind}`;

        if (room.kind === "group") {
            dom.chatSubtitle.textContent =
                `${room.member_count} ${t.members} · ${state.online.size} ${t.online}`;
        } else {
            const online = room.peer_id !== null && isOnline(room.peer_id);
            dom.chatSubtitle.textContent = `${t.direct} · ${online ? t.online : t.offline}`;
        }
    };

    const renderTyping = () => {
        if (!state.typingUsers.size) {
            dom.typingIndicator.hidden = true;
            dom.typingIndicator.textContent = "";
            return;
        }
        const names = Array.from(state.typingUsers.values()).map((item) => item.username);
        dom.typingIndicator.textContent = names.length === 1
            ? t.typing_one.replace("{name}", () => names[0])
            : t.typing_many;
        dom.typingIndicator.hidden = false;
    };

    const clearTypingUsers = () => {
        for (const item of state.typingUsers.values()) {
            window.clearTimeout(item.timer);
        }
        state.typingUsers.clear();
        renderTyping();
    };

    const createMessageRow = (message, date) => {
        const own = message.author_id === currentUser.id;
        const row = el("div", `message-row${own ? " own" : ""}`);

        const avatar = el("span", "message-avatar", initial(message.author_username));
        const main = el("div", "message-main");
        const meta = el("div", "message-meta");
        const author = el("span", "message-author", message.author_username);
        const time = el("time", "message-time", formatTime(date));
        time.dateTime = message.created_at;
        time.title = `${fullFormatterZh.format(date)} / ${fullFormatterRu.format(date)}`;
        meta.append(author, time);

        const bubble = el("div", "message-bubble", message.body);
        main.append(meta, bubble);
        row.append(avatar, main);
        return row;
    };

    const renderMessages = () => {
        dom.messageList.replaceChildren();
        let previousDay = null;
        for (const message of state.messages) {
            const date = parseDate(message.created_at);
            const key = dayKey(date);
            if (key !== previousDay) {
                dom.messageList.append(el("div", "date-separator", formatDateLabel(date)));
                previousDay = key;
            }
            dom.messageList.append(createMessageRow(message, date));
        }
        updateNoMessages();
    };

    const appendLiveMessage = (message) => {
        if (state.messageIds.has(message.id)) {
            return;
        }
        if (message.room_id !== state.activeRoomId) {
            return;
        }
        const wasNearBottom = isNearBottom();
        const date = parseDate(message.created_at);
        const previous = state.messages.length
            ? state.messages[state.messages.length - 1]
            : null;
        if (!previous || dayKey(parseDate(previous.created_at)) !== dayKey(date)) {
            dom.messageList.append(el("div", "date-separator", formatDateLabel(date)));
        }
        dom.messageList.append(createMessageRow(message, date));
        state.messages.push(message);
        state.messageIds.add(message.id);
        updateNoMessages();
        if (message.author_id === currentUser.id || wasNearBottom) {
            scrollToBottom(true);
        }
    };

    const apiPost = async (url, payload) => {
        let response;
        try {
            response = await fetch(url, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    Accept: "application/json",
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body: JSON.stringify(payload || {}),
            });
        } catch (error) {
            throw new Error(t.error_generic);
        }

        let data = {};
        try {
            data = await response.json();
        } catch (error) {
            // Empty/non-JSON response (for example 204 or a CSRF error page).
        }
        if (response.status === 401) {
            window.location.href = config.loginUrl || "/login/";
            throw new Error(data.error || t.auth_required);
        }
        if (!response.ok) {
            throw new Error(data.error || t.error_generic);
        }
        return data;
    };

    const notifyTyping = (roomId, isTyping) => {
        apiPost("/typing/", {
            room_id: Number(roomId),
            is_typing: Boolean(isTyping),
        }).catch(() => {
            // Typing is best-effort; never show an error for it.
        });
    };

    const stopTyping = (notify) => {
        window.clearTimeout(state.typingStopTimer);
        state.typingStopTimer = null;
        if (notify && state.typingSent && state.typingRoomId) {
            notifyTyping(state.typingRoomId, false);
        }
        state.typingSent = false;
        state.typingRoomId = null;
        state.lastTypingSentAt = 0;
    };

    const fetchMessages = async (roomId, before) => {
        const params = new URLSearchParams({ limit: "50" });
        if (before) {
            params.set("before", String(before));
        }
        let response;
        try {
            response = await fetch(`${MESSAGES_URL(roomId)}?${params.toString()}`, {
                credentials: "same-origin",
                headers: { Accept: "application/json" },
                cache: "no-store",
            });
        } catch (error) {
            throw new Error(t.messages_load_failed);
        }
        let data = {};
        try {
            data = await response.json();
        } catch (error) {
            // The error below carries a user-friendly message.
        }
        if (response.status === 401) {
            window.location.href = config.loginUrl || "/login/";
            throw new Error(data.error || t.auth_required);
        }
        if (!response.ok) {
            throw new Error(data.error || t.messages_load_failed);
        }
        return data;
    };

    const loadInitialMessages = async (roomId) => {
        const token = ++state.loadToken;
        try {
            const data = await fetchMessages(roomId, null);
            if (token !== state.loadToken || state.activeRoomId !== roomId) {
                return;
            }
            const incoming = (data.messages || []).map(normalizeMessage);
            const merged = new Map();
            for (const message of state.messages) {
                if (message.room_id === roomId) {
                    merged.set(message.id, message);
                }
            }
            for (const message of incoming) {
                merged.set(message.id, message);
            }
            state.messages = Array.from(merged.values()).sort((left, right) => left.id - right.id);
            state.messageIds = new Set(state.messages.map((message) => message.id));
            state.hasMore = Boolean(data.has_more);
            state.oldestId = state.messages.length ? state.messages[0].id : null;
            renderMessages();
            updateLoadOlder();
            scrollToBottom(true);
        } catch (error) {
            if (token !== state.loadToken || state.activeRoomId !== roomId) {
                return;
            }
            showToast(error.message || t.messages_load_failed);
            state.messages = [];
            state.messageIds = new Set();
            state.hasMore = false;
            state.oldestId = null;
            dom.messageList.replaceChildren();
            dom.noMessages.hidden = false;
            dom.noMessages.textContent = t.messages_load_failed;
            dom.loadOlder.hidden = true;
        }
    };

    const loadOlderMessages = async () => {
        if (!state.activeRoomId || !state.oldestId || !state.hasMore) {
            return;
        }
        const roomId = state.activeRoomId;
        const before = state.oldestId;
        const token = state.loadToken;
        dom.loadOlder.disabled = true;
        dom.loadOlder.textContent = t.loading_older;
        const oldHeight = dom.messagesScroll.scrollHeight;
        const oldTop = dom.messagesScroll.scrollTop;

        try {
            const data = await fetchMessages(roomId, before);
            if (token !== state.loadToken || state.activeRoomId !== roomId) {
                return;
            }
            const incoming = (data.messages || [])
                .map(normalizeMessage)
                .filter((message) => !state.messageIds.has(message.id));
            state.messages = incoming.concat(state.messages).sort((left, right) => left.id - right.id);
            for (const message of incoming) {
                state.messageIds.add(message.id);
            }
            state.hasMore = Boolean(data.has_more);
            state.oldestId = state.messages.length ? state.messages[0].id : null;
            renderMessages();
            const newHeight = dom.messagesScroll.scrollHeight;
            dom.messagesScroll.scrollTop = oldTop + (newHeight - oldHeight);
        } catch (error) {
            if (token === state.loadToken) {
                showToast(error.message || t.messages_load_failed);
            }
        } finally {
            if (state.activeRoomId === roomId) {
                dom.loadOlder.disabled = false;
                dom.loadOlder.textContent = t.load_older;
                updateLoadOlder();
            }
        }
    };

    function selectRoom(roomId) {
        const room = state.rooms.get(Number(roomId));
        if (!room) {
            return;
        }
        if (state.activeRoomId === room.id) {
            closeSidebar();
            return;
        }

        stopTyping(true);
        clearTypingUsers();
        state.activeRoomId = room.id;
        saveActiveRoom();

        state.messages = [];
        state.messageIds = new Set();
        state.hasMore = false;
        state.oldestId = null;
        state.loadToken += 1;

        dom.emptyState.hidden = true;
        dom.chatView.hidden = false;
        dom.messageList.replaceChildren();
        dom.loadOlder.hidden = true;
        dom.noMessages.hidden = false;
        dom.noMessages.textContent = t.loading;

        renderRoomList();
        updateChatHeader();
        updateComposer();
        closeSidebar();
        dom.messageInput.focus();

        loadInitialMessages(room.id);
    }

    const upsertRoom = (rawRoom) => {
        const room = normalizeRoom(rawRoom);
        const existing = state.rooms.get(room.id);
        if (existing) {
            if (!room.last_message && existing.last_message) {
                room.last_message = existing.last_message;
            }
            state.rooms.set(room.id, { ...existing, ...room });
        } else {
            state.rooms.set(room.id, room);
        }
        return state.rooms.get(room.id);
    };

    const refreshRooms = async () => {
        let response;
        try {
            response = await fetch(ROOMS_URL, {
                credentials: "same-origin",
                headers: { Accept: "application/json" },
                cache: "no-store",
            });
        } catch (error) {
            return;
        }

        let data = {};
        try {
            data = await response.json();
        } catch (error) {
            // Ignore malformed responses.
        }
        if (response.status === 401) {
            window.location.href = config.loginUrl || "/login/";
            return;
        }
        if (!response.ok) {
            return;
        }

        const rooms = new Map();
        for (const rawRoom of data.rooms || []) {
            const room = normalizeRoom(rawRoom);
            const existing = state.rooms.get(room.id);
            if (existing && !room.last_message && existing.last_message) {
                room.last_message = existing.last_message;
            }
            rooms.set(room.id, room);
        }
        state.rooms = rooms;

        if (state.activeRoomId && !state.rooms.has(state.activeRoomId)) {
            state.activeRoomId = null;
            state.messages = [];
            state.messageIds = new Set();
            state.hasMore = false;
            state.oldestId = null;
            dom.messageList.replaceChildren();
            dom.chatView.hidden = true;
            dom.emptyState.hidden = false;
        }

        if (!state.activeRoomId) {
            const first = sortedRooms()[0];
            if (first) {
                renderRoomList();
                updateChatHeader();
                selectRoom(first.id);
                return;
            }
        }

        renderRoomList();
        updateChatHeader();
    };

    const handleNewMessage = (rawMessage) => {
        const message = normalizeMessage(rawMessage);
        const room = state.rooms.get(message.room_id);
        if (!room) {
            refreshRooms();
            return;
        }

        room.last_message = message;
        if (message.author_id === currentUser.id) {
            state.lastFailedBody = "";
        }
        renderRoomList();

        if (message.room_id === state.activeRoomId) {
            appendLiveMessage(message);
        }
    };

    const handleRoomCreated = (rawRoom) => {
        const room = upsertRoom(rawRoom);
        renderRoomList();
        if (state.activeRoomId === room.id) {
            updateChatHeader();
        }
    };

    const handlePresenceSnapshot = (onlineIds) => {
        state.online = new Set((onlineIds || []).map(Number));
        renderRoomList();
        updateChatHeader();
        if (dom.directDialog.open) {
            renderUserPicker();
        }
    };

    const handlePresenceUpdate = (data) => {
        const userId = Number(data.user_id);
        if (data.online) {
            state.online.add(userId);
        } else {
            state.online.delete(userId);
        }
        renderRoomList();
        updateChatHeader();
        if (dom.directDialog.open) {
            renderUserPicker();
        }
    };

    const handleTypingEvent = (data) => {
        const roomId = Number(data.room_id);
        const userId = Number(data.user_id);
        if (roomId !== state.activeRoomId || userId === currentUser.id) {
            return;
        }
        const existing = state.typingUsers.get(userId);
        if (existing) {
            window.clearTimeout(existing.timer);
        }
        if (data.is_typing) {
            const timer = window.setTimeout(() => {
                state.typingUsers.delete(userId);
                renderTyping();
            }, 4000);
            state.typingUsers.set(userId, {
                username: String(data.username || ""),
                timer,
            });
        } else {
            state.typingUsers.delete(userId);
        }
        renderTyping();
    };

    const handleServerEvent = (data) => {
        if (!data || typeof data !== "object") {
            return;
        }
        switch (data.type) {
            case "presence.snapshot":
                handlePresenceSnapshot(data.online_ids);
                break;
            case "presence.update":
                handlePresenceUpdate(data);
                break;
            case "message.new":
                handleNewMessage(data.message);
                break;
            case "room.created":
                handleRoomCreated(data.room);
                break;
            case "typing":
                handleTypingEvent(data);
                break;
            default:
                break;
        }
    };

    const connectEventStream = () => {
        if (state.intentionalClose) {
            return;
        }
        updateConnection("reconnecting");
        const source = new EventSource(EVENTS_URL(tabId));
        state.stream = source;

        source.onopen = () => {
            if (state.stream !== source) {
                return;
            }
            updateConnection("connected");
            if (state.hasConnectedBefore) {
                refreshRooms().then(() => {
                    if (state.activeRoomId) {
                        loadInitialMessages(state.activeRoomId);
                    }
                });
            }
            state.hasConnectedBefore = true;
        };

        source.onmessage = (event) => {
            if (state.stream !== source) {
                return;
            }
            let data;
            try {
                data = JSON.parse(event.data);
            } catch (error) {
                return;
            }
            handleServerEvent(data);
        };

        source.onerror = () => {
            if (state.stream !== source) {
                return;
            }
            // EventSource reconnects automatically; the browser sends a new
            // request after the retry interval below.
            updateConnection("reconnecting");
        };
    };

    const closeStream = () => {
        state.intentionalClose = true;
        if (state.stream) {
            state.stream.close();
            state.stream = null;
        }
    };

    const leavePresence = () => {
        if (state.hasLeftPresence) {
            return;
        }
        state.hasLeftPresence = true;
        try {
            fetch("/presence/leave/", {
                method: "POST",
                credentials: "same-origin",
                keepalive: true,
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body: JSON.stringify({ tab_id: tabId }),
            });
        } catch (error) {
            // Best effort.
        }
    };

    const renderUserPicker = () => {
        const query = dom.userSearch.value.trim().toLowerCase();
        dom.userPicker.replaceChildren();

        if (!state.users.length) {
            dom.userPicker.append(el("div", "empty-list", t.no_users));
            return;
        }

        const filtered = state.users.filter((user) =>
            user.username.toLowerCase().includes(query)
        );
        if (!filtered.length) {
            dom.userPicker.append(el("div", "empty-list", t.no_search_results));
            return;
        }

        for (const user of filtered) {
            const button = el("button", "user-row");
            button.type = "button";
            button.disabled = state.pendingDirectId !== null;

            const avatar = el("span", "user-row-avatar", initial(user.username));
            const info = el("span", "user-row-info");
            const name = el("span", "user-row-name", user.username);
            const online = isOnline(user.id);
            const hint = el("span", "user-row-hint");
            const dot = el("span", `presence-dot ${online ? "online" : "offline"}`);
            hint.append(dot, document.createTextNode(online ? t.online : t.offline));
            info.append(name, hint);
            button.append(avatar, info);
            button.addEventListener("click", () => startDirect(user.id));
            dom.userPicker.append(button);
        }
    };

    const refreshUsers = async () => {
        let data;
        try {
            const response = await fetch(USERS_URL, {
                credentials: "same-origin",
                headers: { Accept: "application/json" },
                cache: "no-store",
            });
            if (response.status === 401) {
                window.location.href = config.loginUrl || "/login/";
                return;
            }
            if (!response.ok) {
                return;
            }
            data = await response.json();
        } catch (error) {
            return;
        }
        state.users = (data.users || []).map((user) => ({
            id: Number(user.id),
            username: String(user.username),
        }));
        renderUserPicker();
    };

    const startDirect = async (peerId) => {
        if (state.pendingDirectId !== null) {
            return;
        }
        state.pendingDirectId = Number(peerId);
        renderUserPicker();
        try {
            const data = await apiPost(`/direct/${Number(peerId)}/`, {});
            const room = upsertRoom(data.room);
            state.pendingDirectId = null;
            if (dom.directDialog.open) {
                dom.directDialog.close();
            }
            renderUserPicker();
            renderRoomList();
            updateChatHeader();
            showToast(t.direct_created);
            selectRoom(room.id);
        } catch (error) {
            state.pendingDirectId = null;
            renderUserPicker();
            showToast(error.message || t.error_generic);
        }
    };

    const handleTypingInput = () => {
        updateComposer();
        resizeInput();
        if (!state.activeRoomId) {
            return;
        }

        const hasText = dom.messageInput.value.trim().length > 0;
        if (!hasText) {
            stopTyping(true);
            return;
        }

        const now = Date.now();
        if (
            !state.typingSent ||
            state.typingRoomId !== state.activeRoomId ||
            now - state.lastTypingSentAt > 1200
        ) {
            notifyTyping(state.activeRoomId, true);
            state.typingSent = true;
            state.typingRoomId = state.activeRoomId;
            state.lastTypingSentAt = now;
        }

        window.clearTimeout(state.typingStopTimer);
        state.typingStopTimer = window.setTimeout(() => stopTyping(true), 1800);
    };

    const sendCurrentMessage = async () => {
        if (!state.activeRoomId) {
            return;
        }
        const roomId = state.activeRoomId;
        const body = dom.messageInput.value.trim();
        if (!body) {
            return;
        }

        state.lastFailedBody = body;
        dom.messageInput.value = "";
        resizeInput();
        updateComposer();
        stopTyping(true);
        dom.messageInput.focus();

        try {
            const data = await apiPost(`/rooms/${roomId}/messages/`, { body });
            state.lastFailedBody = "";
            handleNewMessage(data.message);
        } catch (error) {
            showToast(error.message || t.send_failed);
            if (!dom.messageInput.value.trim() && state.lastFailedBody) {
                dom.messageInput.value = state.lastFailedBody;
                state.lastFailedBody = "";
                resizeInput();
                updateComposer();
            }
        }
    };

    // --------------------------------------------------------------- events

    dom.newRoomBtn.addEventListener("click", () => {
        if (dom.roomDialog.open) {
            return;
        }
        hideRoomError();
        if (!state.pendingRoomCreate) {
            dom.roomName.value = "";
            setRoomBusy(false);
        }
        dom.roomDialog.showModal();
        window.setTimeout(() => dom.roomName.focus(), 0);
    });

    dom.roomForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (state.pendingRoomCreate) {
            return;
        }
        const name = dom.roomName.value.trim();
        hideRoomError();

        if (!name) {
            showRoomError(t.room_name_required);
            return;
        }
        if (name.length > 80) {
            showRoomError(t.room_name_too_long);
            return;
        }

        state.pendingRoomCreate = true;
        setRoomBusy(true);
        try {
            const data = await apiPost("/rooms/create/", { name });
            const room = upsertRoom(data.room);
            state.pendingRoomCreate = false;
            setRoomBusy(false);
            hideRoomError();
            dom.roomForm.reset();
            if (dom.roomDialog.open) {
                dom.roomDialog.close();
            }
            renderRoomList();
            updateChatHeader();
            showToast(t.room_created);
            selectRoom(room.id);
        } catch (error) {
            state.pendingRoomCreate = false;
            setRoomBusy(false);
            if (dom.roomDialog.open) {
                showRoomError(error.message || t.error_generic);
            } else {
                showToast(error.message || t.error_generic);
            }
        }
    });

    dom.newDirectBtn.addEventListener("click", () => {
        dom.userSearch.value = "";
        renderUserPicker();
        if (!dom.directDialog.open) {
            dom.directDialog.showModal();
        }
        window.setTimeout(() => dom.userSearch.focus(), 0);
        refreshUsers();
    });

    dom.userSearch.addEventListener("input", renderUserPicker);

    dom.composer.addEventListener("submit", (event) => {
        event.preventDefault();
        sendCurrentMessage();
    });

    dom.messageInput.addEventListener("input", handleTypingInput);
    dom.messageInput.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
            event.preventDefault();
            sendCurrentMessage();
        }
    });

    dom.loadOlder.addEventListener("click", loadOlderMessages);

    for (const button of document.querySelectorAll("[data-close-dialog]")) {
        button.addEventListener("click", () => {
            const dialog = document.getElementById(button.dataset.closeDialog);
            if (dialog) {
                dialog.close();
            }
        });
    }

    for (const dialog of [dom.roomDialog, dom.directDialog]) {
        dialog.addEventListener("click", (event) => {
            if (event.target === dialog) {
                dialog.close();
            }
        });
    }

    dom.roomDialog.addEventListener("close", () => {
        hideRoomError();
        if (!state.pendingRoomCreate) {
            setRoomBusy(false);
            dom.roomName.value = "";
        }
    });

    dom.sidebarToggle.addEventListener("click", () => {
        setSidebarOpen(!dom.sidebar.classList.contains("open"));
    });
    dom.sidebarBackdrop.addEventListener("click", closeSidebar);

    window.addEventListener("resize", () => {
        if (window.matchMedia("(min-width: 861px)").matches) {
            closeSidebar();
        }
    });

    dom.logoutForm.addEventListener("submit", () => {
        closeStream();
        leavePresence();
    });

    window.addEventListener("pagehide", () => {
        closeStream();
        leavePresence();
    });

    window.addEventListener("pageshow", (event) => {
        if (event.persisted) {
            window.location.reload();
        }
    });

    // ------------------------------------------------------------- start up

    renderRoomList();
    updateChatHeader();
    updateConnection("reconnecting");
    updateComposer();
    connectEventStream();

    const storedRoomId = readActiveRoom();
    if (storedRoomId && state.rooms.has(storedRoomId)) {
        selectRoom(storedRoomId);
    } else {
        const firstRoom = sortedRooms()[0];
        if (firstRoom) {
            selectRoom(firstRoom.id);
        }
    }
})();
