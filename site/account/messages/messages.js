(() => {
  "use strict";

  const API_ROOT = "/api/auth";
  const PAGE_PATH = "/account/messages/";
  const form = document.querySelector("[data-message-form]");
  const userList = document.querySelector("[data-user-list]");
  let csrfToken = "";
  let messages = [];
  let users = [];
  let selectedUserIds = new Set();
  let editingPublished = false;

  const getCsrf = async (force = false) => {
    if (csrfToken && !force) return csrfToken;
    const response = await fetch(`${API_ROOT}/csrf`, { credentials: "same-origin", cache: "no-store", headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error("无法建立安全会话。");
    csrfToken = (await response.json()).csrf_token || "";
    return csrfToken;
  };

  const api = async (path, options = {}, retry = true) => {
    const method = options.method || "GET";
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    if (!["GET", "HEAD"].includes(method)) {
      headers["Content-Type"] = "application/json";
      headers["X-CSRF-Token"] = await getCsrf();
    }
    const response = await fetch(`${API_ROOT}${path}`, { ...options, method, headers, credentials: "same-origin", cache: "no-store" });
    let data = {};
    try { data = await response.json(); } catch (_) { data = {}; }
    if (!response.ok) {
      if (response.status === 403 && data.error === "csrf_rejected" && retry) {
        await getCsrf(true);
        return api(path, options, false);
      }
      const error = new Error(data.message || "请求没有完成。");
      error.status = response.status;
      throw error;
    }
    return data;
  };

  const setAccess = (state, title, copy) => {
    const card = document.querySelector("[data-access]");
    card.dataset.state = state;
    document.querySelector("[data-access-title]").textContent = title;
    document.querySelector("[data-access-copy]").textContent = copy;
  };

  const setStatus = (message, error = false) => {
    const target = document.querySelector("[data-form-status]");
    target.textContent = message;
    target.classList.toggle("error", error);
  };

  const userId = (user) => String(user.id || user.user_id || "");
  const formatTime = (value) => {
    if (!value) return "尚未发布";
    const date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return new Intl.DateTimeFormat("zh-CN", { year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }).format(date);
  };

  const validLink = (value) => {
    if (!value) return true;
    if (value.startsWith("/") && !value.startsWith("//")) return true;
    try { return new URL(value).protocol === "https:"; } catch (_) { return false; }
  };

  const updateSelectedCount = () => {
    document.querySelector("[data-selected-count]").textContent = `已选择 ${selectedUserIds.size} 人`;
  };

  const renderUsers = () => {
    const query = document.querySelector("[data-user-search]").value.trim().toLowerCase();
    const visible = users.filter((user) => `${user.display_name || ""} ${user.email || ""}`.toLowerCase().includes(query));
    if (!visible.length) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = users.length ? "没有找到匹配的会员。" : "目前没有可选择的会员。";
      userList.replaceChildren(empty);
      updateSelectedCount();
      return;
    }
    userList.replaceChildren(...visible.map((user) => {
      const id = userId(user);
      const label = document.createElement("label");
      label.className = "user-option";
      const input = document.createElement("input");
      input.type = "checkbox";
      input.value = id;
      input.checked = selectedUserIds.has(id);
      input.addEventListener("change", () => {
        if (input.checked) selectedUserIds.add(id);
        else selectedUserIds.delete(id);
        updateSelectedCount();
      });
      const mark = document.createElement("span");
      mark.setAttribute("aria-hidden", "true");
      const copy = document.createElement("b");
      const name = document.createElement("span");
      name.textContent = user.display_name || "未命名会员";
      const email = document.createElement("small");
      email.textContent = user.email || id;
      copy.append(name, email);
      label.append(input, mark, copy);
      return label;
    }));
    updateSelectedCount();
  };

  const syncAudience = () => {
    document.querySelector("[data-audience-picker]").hidden = form.elements.audience.value !== "selected";
  };

  const syncPublishOption = () => {
    const published = form.elements.status.value === "published";
    form.elements.status.querySelector('option[value="draft"]').disabled = editingPublished;
    form.elements.send_email_on_publish.disabled = !published || editingPublished;
    if (!published || editingPublished) form.elements.send_email_on_publish.checked = false;
    document.querySelector("[data-submit]").textContent = published ? "发布站内信" : "保存草稿";
  };

  const resetForm = () => {
    form.reset();
    form.elements.id.value = "";
    editingPublished = false;
    selectedUserIds = new Set();
    document.querySelector("[data-form-title]").textContent = "编写新消息";
    document.querySelector("[data-body-count]").textContent = "0";
    document.querySelector("[data-user-search]").value = "";
    setStatus("");
    syncAudience();
    syncPublishOption();
    renderUsers();
  };

  const editMessage = (message) => {
    form.elements.id.value = message.id;
    form.elements.title.value = message.title || "";
    form.elements.body.value = message.body || "";
    form.elements.link_url.value = message.link_url || "";
    form.elements.audience.value = message.audience === "selected" ? "selected" : "all";
    form.elements.status.value = message.status === "published" ? "published" : "draft";
    editingPublished = message.status === "published";
    form.elements.send_email_on_publish.checked = false;
    selectedUserIds = new Set((message.selected_user_ids || []).map(String));
    document.querySelector("[data-form-title]").textContent = "编辑消息";
    document.querySelector("[data-body-count]").textContent = String(form.elements.body.value.length);
    document.querySelector("[data-user-search]").value = "";
    syncAudience();
    syncPublishOption();
    renderUsers();
    setStatus("正在编辑；已发布消息不会因为编辑而自动重发邮件。");
    form.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const audienceCopy = (message) => message.audience === "selected"
    ? `指定 ${(message.selected_user_ids || []).length} 人`
    : "全部会员";

  const renderHistory = () => {
    const list = document.querySelector("[data-history-list]");
    document.querySelector("[data-record-count]").textContent = `${messages.length} 条`;
    if (!messages.length) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = "还没有站内信。可以先编写一条草稿。";
      list.replaceChildren(empty);
      return;
    }
    list.replaceChildren(...messages.map((message) => {
      const card = document.createElement("article");
      card.className = "message-record";
      const top = document.createElement("div");
      top.className = "record-top";
      const state = document.createElement("span");
      state.className = `record-state ${message.status === "published" ? "published" : ""}`;
      state.textContent = message.status === "published" ? "已发布" : "草稿";
      const time = document.createElement("time");
      time.className = "record-time";
      time.textContent = formatTime(message.published_at || message.updated_at || message.created_at);
      top.append(state, time);
      const title = document.createElement("h3");
      title.textContent = message.title || "无标题";
      const body = document.createElement("p");
      body.textContent = message.body || "";
      const meta = document.createElement("div");
      meta.className = "record-meta";
      const audience = document.createElement("span");
      audience.textContent = audienceCopy(message);
      const mail = document.createElement("span");
      const emailCount = Number(message.email_delivery_count || message.email_sent_count || message.sent_email_count || 0);
      mail.textContent = emailCount ? `已同步邮件 ${emailCount} 封` : "未同步邮件";
      meta.append(audience, mail);
      const actions = document.createElement("div");
      actions.className = "record-actions";
      const edit = document.createElement("button");
      edit.type = "button";
      edit.textContent = "编辑";
      edit.addEventListener("click", () => editMessage(message));
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "删除";
      remove.addEventListener("click", async () => {
        if (!window.confirm(`确定删除“${message.title}”？已送达的站内信也会从会员收件箱移除。`)) return;
        remove.disabled = true;
        try {
          await api(`/admin/messages/${encodeURIComponent(message.id)}`, { method: "DELETE", body: JSON.stringify({}) });
          if (form.elements.id.value === String(message.id)) resetForm();
          await loadMessages();
        } catch (error) { setStatus(error.message, true); }
        finally { remove.disabled = false; }
      });
      actions.append(edit, remove);
      card.append(top, title, body, meta, actions);
      return card;
    }));
  };

  const loadMessages = async () => {
    const data = await api("/admin/messages");
    messages = data.messages || [];
    users = data.users || data.members || [];
    renderHistory();
    renderUsers();
  };

  form.elements.audience.addEventListener("change", syncAudience);
  form.elements.status.addEventListener("change", syncPublishOption);
  form.elements.body.addEventListener("input", () => {
    document.querySelector("[data-body-count]").textContent = String(form.elements.body.value.length);
  });
  document.querySelector("[data-user-search]").addEventListener("input", renderUsers);
  document.querySelector("[data-reset]").addEventListener("click", resetForm);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.checkValidity()) return form.reportValidity();
    const link = form.elements.link_url.value.trim();
    if (!validLink(link)) {
      form.elements.link_url.focus();
      setStatus("相关链接必须是本站相对地址或 HTTPS 链接。", true);
      return;
    }
    const audience = form.elements.audience.value;
    if (audience === "selected" && !selectedUserIds.size) {
      setStatus("请选择至少一位接收站内信的会员。", true);
      return;
    }
    const id = form.elements.id.value;
    const payload = {
      title: form.elements.title.value.trim(),
      body: form.elements.body.value.trim(),
      link_url: link,
      audience,
      selected_user_ids: audience === "selected" ? Array.from(selectedUserIds) : [],
      status: form.elements.status.value,
      send_email_on_publish: form.elements.status.value === "published" && form.elements.send_email_on_publish.checked,
    };
    const button = document.querySelector("[data-submit]");
    button.disabled = true;
    setStatus(payload.status === "published" ? "正在发布并投递……" : "正在保存草稿……");
    try {
      const result = await api(id ? `/admin/messages/${encodeURIComponent(id)}` : "/admin/messages", {
        method: id ? "PATCH" : "POST",
        body: JSON.stringify(payload),
      });
      await loadMessages();
      resetForm();
      const email = result.email_notification || result.notification || {};
      const count = Number(email.recipient_count || email.sent_count || 0);
      const emailCopy = payload.send_email_on_publish ? (email.status === "sent" ? `，并已发送 ${count} 封邮件` : "；站内信已发布，邮件结果请查看记录") : "";
      setStatus(payload.status === "published" ? `站内信已发布${emailCopy}。` : "草稿已保存。");
    } catch (error) {
      if (error.status === 401) return window.location.assign(`/login/?next=${encodeURIComponent(PAGE_PATH)}`);
      setStatus(error.message, true);
    } finally { button.disabled = false; }
  });

  const bootstrap = async () => {
    try {
      await getCsrf();
      const session = await api("/session");
      if (!session.authenticated || !session.user) {
        window.location.replace(`/login/?next=${encodeURIComponent(PAGE_PATH)}`);
        return;
      }
      if (session.user.role !== "owner") {
        setAccess("error", "没有发布权限", "这个入口只允许站点 owner 账户访问。");
        return;
      }
      document.querySelector("[data-access]").hidden = true;
      document.querySelector("[data-message-admin]").hidden = false;
      await loadMessages();
      resetForm();
    } catch (error) {
      setAccess("error", "消息服务暂不可用", error.message);
    }
  };

  bootstrap();
})();
