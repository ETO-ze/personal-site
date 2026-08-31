(() => {
  "use strict";

  const API_ROOT = "/api/auth";
  const form = document.querySelector("[data-backer-form]");
  const records = document.querySelector("[data-backer-records]");
  const content = document.querySelector("[data-admin-content]");
  let csrfToken = "";
  let backers = [];

  const setAccessStatus = (state, title, copy) => {
    const card = document.querySelector("[data-admin-status]");
    if (card) card.dataset.state = state;
    const titleTarget = document.querySelector("[data-status-title]");
    const copyTarget = document.querySelector("[data-status-copy]");
    if (titleTarget) titleTarget.textContent = title;
    if (copyTarget) copyTarget.textContent = copy;
  };

  const setFormStatus = (message, error = false) => {
    const target = document.querySelector("[data-form-status]");
    if (!target) return;
    target.textContent = message;
    target.classList.toggle("error", error);
  };

  const getCsrf = async (force = false) => {
    if (csrfToken && !force) return csrfToken;
    const response = await fetch(`${API_ROOT}/csrf`, {
      credentials: "same-origin",
      cache: "no-store",
      headers: { Accept: "application/json" },
    });
    if (!response.ok) throw new Error("无法建立安全会话。");
    csrfToken = (await response.json()).csrf_token || "";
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

  const resetForm = () => {
    form?.reset();
    if (form) {
      form.elements.id.value = "";
      form.elements.display_order.value = "100";
      form.elements.currency.value = "CNY";
      form.elements.visible.checked = true;
    }
    const title = document.querySelector("[data-editor-title]");
    const button = document.querySelector("[data-save-button]");
    if (title) title.textContent = "新增记录";
    if (button) button.textContent = "保存记录";
    setFormStatus("");
  };

  const editBacker = (backer) => {
    if (!form) return;
    form.elements.id.value = backer.id;
    form.elements.display_name.value = backer.display_name;
    form.elements.amount.value = backer.amount;
    form.elements.currency.value = backer.currency;
    form.elements.display_order.value = backer.display_order;
    form.elements.website_url.value = backer.website_url || "";
    form.elements.note.value = backer.note || "";
    form.elements.visible.checked = backer.visible;
    document.querySelector("[data-editor-title]").textContent = "编辑记录";
    document.querySelector("[data-save-button]").textContent = "更新记录";
    form.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  const renderRecords = () => {
    if (!records) return;
    records.replaceChildren();
    const count = document.querySelector("[data-record-count]");
    if (count) count.textContent = `${backers.length} 条`;
    if (!backers.length) {
      const empty = document.createElement("p");
      empty.className = "empty-records";
      empty.textContent = "还没有赞助记录。";
      records.append(empty);
      return;
    }
    backers.forEach((backer) => {
      const item = document.createElement("article");
      item.className = `backer-record${backer.visible ? "" : " is-hidden"}`;
      const copy = document.createElement("div");
      copy.className = "record-copy";
      const name = document.createElement("strong");
      name.textContent = backer.display_name;
      const meta = document.createElement("span");
      meta.textContent = `排序 ${backer.display_order} · ${backer.visible ? "公开" : "已隐藏"}`;
      copy.append(name, meta);
      const amount = document.createElement("span");
      amount.className = "record-amount";
      amount.textContent = `${backer.amount} ${backer.currency}`;
      const actions = document.createElement("div");
      actions.className = "record-actions";
      const edit = document.createElement("button");
      edit.type = "button";
      edit.textContent = "编辑";
      edit.addEventListener("click", () => editBacker(backer));
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "delete-button";
      remove.textContent = "删除";
      remove.addEventListener("click", async () => {
        if (!window.confirm(`确定删除 ${backer.display_name} 的赞助记录？`)) return;
        remove.disabled = true;
        try {
          await api(`/admin/backers/${encodeURIComponent(backer.id)}`, { method: "DELETE" });
          await loadBackers();
          if (form?.elements.id.value === backer.id) resetForm();
        } catch (error) {
          setFormStatus(error.message, true);
        } finally {
          remove.disabled = false;
        }
      });
      actions.append(edit, remove);
      item.append(copy, amount, actions);
      records.append(item);
    });
  };

  const loadBackers = async () => {
    const data = await api("/admin/backers");
    backers = data.backers || [];
    renderRecords();
  };

  form?.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.checkValidity()) return form.reportValidity();
    const values = new FormData(form);
    const id = String(values.get("id") || "");
    const payload = {
      display_name: values.get("display_name"),
      amount: values.get("amount"),
      currency: values.get("currency"),
      display_order: Number(values.get("display_order")),
      website_url: values.get("website_url"),
      note: values.get("note"),
      visible: form.elements.visible.checked,
    };
    const button = document.querySelector("[data-save-button]");
    button.disabled = true;
    setFormStatus("正在保存…");
    try {
      await api(id ? `/admin/backers/${encodeURIComponent(id)}` : "/admin/backers", {
        method: id ? "PATCH" : "POST",
        body: JSON.stringify(payload),
      });
      await loadBackers();
      resetForm();
      setFormStatus(id ? "记录已更新。" : "记录已添加。主页会自动读取最新数据。");
    } catch (error) {
      if (error.status === 401) return window.location.assign("/login/?next=/account/backers/");
      setFormStatus(error.message, true);
    } finally {
      button.disabled = false;
    }
  });

  document.querySelector("[data-reset-form]")?.addEventListener("click", resetForm);

  const bootstrap = async () => {
    try {
      await getCsrf();
      const session = await api("/session");
      if (!session.authenticated || !session.user) {
        window.location.replace("/login/?next=/account/backers/");
        return;
      }
      if (session.user.role !== "owner") {
        setAccessStatus("error", "没有管理权限", "这个入口只对站点 owner 账户开放。");
        return;
      }
      setAccessStatus("authenticated", `已验证：${session.user.display_name}`, "你可以管理主页公开显示的赞助记录。");
      if (content) content.hidden = false;
      await loadBackers();
    } catch (error) {
      setAccessStatus("error", "管理服务暂不可用", error.message);
    }
  };

  bootstrap();
})();
