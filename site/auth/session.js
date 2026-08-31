(() => {
  "use strict";

  const API_ROOT = "/api/auth";
  const statusCard = document.querySelector("[data-session-status]");
  const statusTitle = document.querySelector("[data-status-title]");
  const statusCopy = document.querySelector("[data-status-copy]");
  let csrfToken = "";
  let memberMessages = [];
  let activeMessageId = "";

  const setStatus = (state, title, copy) => {
    if (statusCard) statusCard.dataset.state = state;
    if (statusTitle) statusTitle.textContent = title;
    if (statusCopy) statusCopy.textContent = copy;
  };

  const setText = (selector, value, fallback = "—") => {
    document.querySelectorAll(selector).forEach((target) => {
      target.textContent = value || fallback;
    });
  };

  const getCsrf = async (force = false) => {
    if (csrfToken && !force) return csrfToken;
    const response = await fetch(`${API_ROOT}/csrf`, {
      credentials: "same-origin",
      cache: "no-store",
      headers: { Accept: "application/json" },
    });
    if (!response.ok) throw new Error("无法建立安全会话。");
    const data = await response.json();
    csrfToken = data.csrf_token || "";
    return csrfToken;
  };

  const api = async (path, options = {}, retry = true) => {
    const method = options.method || "GET";
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    if (method !== "GET" && method !== "HEAD") {
      headers["Content-Type"] = "application/json";
      headers["X-CSRF-Token"] = await getCsrf();
    }
    const response = await fetch(`${API_ROOT}${path}`, {
      ...options,
      method,
      headers,
      credentials: "same-origin",
      cache: "no-store",
    });
    let data = {};
    try { data = await response.json(); } catch (_) { data = {}; }
    if (!response.ok) {
      if (response.status === 403 && data.error === "csrf_rejected" && retry) {
        await getCsrf(true);
        return api(path, options, false);
      }
      const error = new Error(data.message || "请求没有完成，请稍后再试。");
      error.status = response.status;
      throw error;
    }
    return data;
  };

  const renderIdentity = (user) => {
    const displayName = user.display_name || "DuskRain 用户";
    setText("[data-user-name]", displayName);
    setText("[data-user-initial]", displayName.slice(0, 1).toUpperCase());
    setText("[data-user-username]", user.id);
    setText("[data-user-email]", user.email, "未公开");
    setText("[data-user-location]", user.location, "未填写");
    setText("[data-user-groups]", user.role === "member" ? "社区成员" : user.role);
    document.querySelectorAll("[data-owner-tools]").forEach((target) => {
      target.hidden = user.role !== "owner";
    });
    setText(
      "[data-user-providers]",
      (user.connections || []).map((connection) => connection.provider).join(" · "),
      "邮箱",
    );
    const avatar = document.querySelector("[data-user-avatar]");
    if (avatar && user.avatar_url) {
      avatar.src = user.avatar_url;
      avatar.hidden = false;
      avatar.addEventListener("error", () => { avatar.hidden = true; }, { once: true });
    }
    const nameInput = document.querySelector('[data-profile-form] [name="display_name"]');
    if (nameInput) nameInput.value = displayName;
    const bioInput = document.querySelector('[data-profile-form] [name="bio"]');
    const locationInput = document.querySelector('[data-profile-form] [name="location"]');
    const websiteInput = document.querySelector('[data-profile-form] [name="website_url"]');
    if (bioInput) bioInput.value = user.bio || "";
    if (locationInput) locationInput.value = user.location || "";
    if (websiteInput) websiteInput.value = user.website_url || "";
    setText("[data-connection-email]", user.email);
    renderConnections(user.connections || []);
  };

  const renderConnections = (connections) => {
    const byProvider = new Map(connections.map((connection) => [connection.provider, connection]));
    document.querySelectorAll("[data-connection]").forEach((item) => {
      const connection = byProvider.get(item.dataset.connection);
      const detail = item.querySelector("[data-connection-detail]");
      const action = item.querySelector("a");
      item.classList.toggle("is-connected", Boolean(connection));
      if (detail) detail.textContent = connection ? connection.email : "未绑定";
      if (action) action.textContent = connection ? "已绑定" : "绑定";
    });
  };

  const formatTime = (timestamp) => new Intl.DateTimeFormat("zh-CN", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(timestamp * 1000));

  const renderDevices = (sessions) => {
    const list = document.querySelector("[data-device-list]");
    if (!list) return;
    list.replaceChildren();
    sessions.forEach((session) => {
      const item = document.createElement("article");
      item.className = "device-item";
      const icon = document.createElement("div");
      icon.className = "device-icon";
      icon.textContent = session.system?.includes("iOS") || session.system === "Android" ? "M" : "PC";
      const copy = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = session.device_label || "Unknown device";
      const meta = document.createElement("span");
      meta.textContent = `${session.current ? "当前设备 · " : ""}${session.network || "网络未知"} · ${formatTime(session.last_seen_at)}`;
      if (session.current) meta.className = "device-current";
      copy.append(title, meta);
      item.append(icon, copy);
      if (session.current) {
        const state = document.createElement("span");
        state.className = "device-current";
        state.textContent = "当前会话";
        item.append(state);
      } else {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = "退出";
        button.addEventListener("click", async () => {
          button.disabled = true;
          try {
            await api(`/sessions/${encodeURIComponent(session.id)}`, { method: "DELETE", body: JSON.stringify({}) });
            await loadDevices();
          } catch (error) {
            setFormStatus("[data-session-action-status]", error.message, true);
          } finally {
            button.disabled = false;
          }
        });
        item.append(button);
      }
      list.append(item);
    });
  };

  const loadDevices = async () => {
    const data = await api("/sessions");
    renderDevices(data.sessions || []);
  };

  const messageIsRead = (message) => Boolean(message.is_read || message.read_at || message.read === true);

  const formatMessageTime = (value) => {
    if (!value) return "";
    const date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return new Intl.DateTimeFormat("zh-CN", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }).format(date);
  };

  const trustedMessageLink = (value) => {
    if (!value) return null;
    if (value.startsWith("/") && !value.startsWith("//")) return value;
    try {
      const url = new URL(value);
      return url.protocol === "https:" ? url.href : null;
    } catch (_) { return null; }
  };

  const updateUnreadBadge = () => {
    const badge = document.querySelector("[data-unread-badge]");
    if (!badge) return;
    const count = memberMessages.filter((message) => !messageIsRead(message)).length;
    badge.textContent = `${count} 条未读`;
    badge.hidden = count === 0;
  };

  const showMessageDetail = (message) => {
    activeMessageId = String(message.id);
    const detail = document.querySelector("[data-message-detail]");
    const label = document.createElement("span");
    label.className = "mini-label";
    label.textContent = formatMessageTime(message.published_at || message.created_at) || "Member message";
    const title = document.createElement("h4");
    title.textContent = message.title || "无标题";
    const body = document.createElement("p");
    body.className = "message-detail-body";
    body.textContent = message.body || "";
    const children = [label, title, body];
    const href = trustedMessageLink(message.link_url);
    if (href) {
      const link = document.createElement("a");
      link.className = "message-detail-link";
      link.href = href;
      link.textContent = "查看相关内容 →";
      if (!href.startsWith("/")) {
        link.target = "_blank";
        link.rel = "noreferrer";
      }
      children.push(link);
    }
    detail.replaceChildren(...children);
    renderMemberMessageList();
    if (!messageIsRead(message)) markMessageRead(message);
  };

  const markMessageRead = async (message) => {
    try {
      const result = await api(`/messages/${encodeURIComponent(message.id)}/read`, { method: "PATCH", body: JSON.stringify({}) });
      message.is_read = true;
      message.read = true;
      message.read_at = result.read_at || message.read_at || new Date().toISOString();
      updateUnreadBadge();
      renderMemberMessageList();
    } catch (error) {
      setFormStatus("[data-message-status]", `已显示消息，但未读状态暂未同步：${error.message}`, true);
    }
  };

  function renderMemberMessageList() {
    const list = document.querySelector("[data-message-list]");
    if (!list) return;
    if (!memberMessages.length) {
      const empty = document.createElement("p");
      empty.className = "inbox-empty";
      empty.textContent = "目前没有站内信。";
      list.replaceChildren(empty);
      updateUnreadBadge();
      return;
    }
    list.replaceChildren(...memberMessages.map((message) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "inbox-message";
      button.classList.toggle("is-unread", !messageIsRead(message));
      button.classList.toggle("is-active", activeMessageId === String(message.id));
      const top = document.createElement("span");
      top.className = "inbox-message-top";
      const title = document.createElement("strong");
      title.textContent = message.title || "无标题";
      const time = document.createElement("time");
      time.textContent = formatMessageTime(message.published_at || message.created_at);
      top.append(title, time);
      const excerpt = document.createElement("span");
      excerpt.className = "inbox-message-excerpt";
      excerpt.textContent = message.body || "";
      button.append(top, excerpt);
      button.addEventListener("click", () => showMessageDetail(message));
      return button;
    }));
    updateUnreadBadge();
  }

  const loadMemberMessages = async () => {
    const data = await api("/messages");
    memberMessages = data.messages || [];
    renderMemberMessageList();
  };

  const setFormStatus = (selector, message, error = false) => {
    const target = document.querySelector(selector);
    if (!target) return;
    target.textContent = message;
    target.classList.toggle("error", error);
  };

  document.querySelector("[data-profile-form]")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.checkValidity()) return form.reportValidity();
    const button = form.querySelector("button");
    button.disabled = true;
    try {
      const data = await api("/profile", {
        method: "PATCH",
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      });
      setText("[data-user-name]", data.display_name);
      setText("[data-user-initial]", data.display_name.slice(0, 1).toUpperCase());
      setText("[data-user-location]", data.location, "未填写");
      setFormStatus("[data-profile-status]", data.message);
    } catch (error) {
      if (error.status === 401) return window.location.assign("/login/?next=/account/");
      setFormStatus("[data-profile-status]", error.message, true);
    } finally {
      button.disabled = false;
    }
  });

  document.querySelector("[data-password-form]")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.checkValidity()) return form.reportValidity();
    const data = new FormData(form);
    const button = form.querySelector("button");
    button.disabled = true;
    try {
      const result = await api("/password/change", {
        method: "POST",
        body: JSON.stringify({
          current_password: data.get("current_password"),
          password: data.get("password"),
        }),
      });
      form.reset();
      setFormStatus("[data-password-status]", result.message);
    } catch (error) {
      if (error.status === 401) return window.location.assign("/login/?next=/account/");
      setFormStatus("[data-password-status]", error.message, true);
    } finally {
      button.disabled = false;
    }
  });

  document.querySelector("[data-revoke-sessions]")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    try {
      const result = await api("/sessions/revoke-others", {
        method: "POST",
        body: JSON.stringify({}),
      });
      setFormStatus("[data-session-action-status]", result.message);
    } catch (error) {
      setFormStatus("[data-session-action-status]", error.message, true);
    } finally {
      button.disabled = false;
    }
  });

  document.querySelectorAll("[data-logout]").forEach((button) => {
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        await api("/logout", { method: "POST", body: JSON.stringify({}) });
      } finally {
        window.location.assign("/login/");
      }
    });
  });

  const bootstrap = async () => {
    try {
      await getCsrf();
      const session = await api("/session");
      if (!session.authenticated || !session.user) {
        window.location.replace("/login/?next=/account/");
        return;
      }
      renderIdentity(session.user);
      try {
        await loadDevices();
      } catch (error) {
        const list = document.querySelector("[data-device-list]");
        if (list) list.textContent = "设备记录暂时无法加载，请稍后重试。";
        setFormStatus("[data-session-action-status]", error.message, true);
      }
      try {
        await loadMemberMessages();
      } catch (error) {
        const list = document.querySelector("[data-message-list]");
        if (list) list.textContent = "站内信暂时无法加载，请稍后重试。";
        setFormStatus("[data-message-status]", error.message, true);
      }
      const expiry = new Date(session.session.expires_at * 1000);
      setStatus(
        "authenticated",
        `已登录为 ${session.user.display_name}`,
        `邮箱已验证；当前会话有效至 ${expiry.toLocaleString("zh-CN")}。`,
      );
      const query = new URLSearchParams(window.location.search);
      if (query.get("connection") === "complete") {
        setFormStatus("[data-connection-status]", "登录方式已经绑定。");
        window.history.replaceState({}, "", "/account/");
      }
    } catch (error) {
      console.error("Unable to read account session", error);
      setStatus("error", "账户服务暂不可用", "请稍后重试，或返回主站继续浏览公开内容。");
    }
  };

  bootstrap();
})();
