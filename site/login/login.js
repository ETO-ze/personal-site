(() => {
  "use strict";

  const API_ROOT = "/api/auth";
  const tabs = Array.from(document.querySelectorAll("[data-tab]"));
  const panels = Array.from(document.querySelectorAll("[data-panel]"));
  const serviceNote = document.querySelector("[data-service-note]");
  const registerTab = document.querySelector('[data-tab="register"]');
  const resendButton = document.querySelector("[data-resend-verification]");
  const oauthGrid = document.querySelector("[data-oauth-grid]");
  const oauthDivider = document.querySelector("[data-oauth-divider]");
  const oauthNote = document.querySelector("[data-oauth-note]");
  const oauthButtons = Array.from(document.querySelectorAll("[data-oauth-provider]"));
  const query = new URLSearchParams(window.location.search);
  const resetToken = query.get("reset");
  const verifyToken = query.get("verify");
  const oauthError = query.get("oauth_error");
  let csrfToken = "";

  const activateTab = (name, focus = false) => {
    tabs.forEach((tab) => {
      const active = tab.dataset.tab === name;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
      if (active && focus) tab.focus();
    });
    panels.forEach((panel) => {
      panel.hidden = panel.dataset.panel !== name;
    });
  };

  const showStatus = (formName, message, error = false) => {
    const status = document.querySelector(`[data-form-status="${formName}"]`);
    if (!status) return;
    status.textContent = message;
    status.classList.toggle("error", error);
  };

  const setBusy = (form, busy) => {
    form.querySelectorAll("button, input").forEach((control) => {
      control.disabled = busy;
    });
    form.classList.toggle("is-busy", busy);
  };

  const safeNext = () => {
    const target = query.get("next") || "/account/";
    return target.startsWith("/") && !target.startsWith("//") ? target : "/account/";
  };

  const getCsrf = async (force = false) => {
    if (csrfToken && !force) return csrfToken;
    const response = await fetch(`${API_ROOT}/csrf`, {
      credentials: "same-origin",
      cache: "no-store",
      headers: { Accept: "application/json" },
    });
    if (!response.ok) throw new Error("账户服务暂时不可用。");
    const data = await response.json();
    csrfToken = data.csrf_token || "";
    if (!csrfToken) throw new Error("无法建立安全会话。");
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
    try {
      data = await response.json();
    } catch (_) {
      data = {};
    }
    if (!response.ok) {
      if (response.status === 403 && data.error === "csrf_rejected" && retry) {
        await getCsrf(true);
        return api(path, options, false);
      }
      const error = new Error(data.message || "请求没有完成，请稍后再试。");
      error.code = data.error || "request_failed";
      error.status = response.status;
      throw error;
    }
    return data;
  };

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => {
      if (tab.disabled) return;
      activateTab(tab.dataset.tab);
    });
    tab.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      event.preventDefault();
      const enabledTabs = tabs.filter((item) => !item.disabled);
      const current = enabledTabs.indexOf(tab);
      const direction = event.key === "ArrowRight" ? 1 : -1;
      const next = (current + direction + enabledTabs.length) % enabledTabs.length;
      activateTab(enabledTabs[next].dataset.tab, true);
    });
  });

  document.querySelectorAll("[data-switch-tab]").forEach((button) => {
    button.addEventListener("click", () => activateTab(button.dataset.switchTab, true));
  });

  document.querySelectorAll("[data-password-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = button.parentElement.querySelector("input");
      const revealing = input.type === "password";
      input.type = revealing ? "text" : "password";
      button.textContent = revealing ? "隐藏" : "显示";
      button.setAttribute("aria-label", revealing ? "隐藏密码" : "显示密码");
    });
  });

  document.querySelector("[data-forgot-password]")?.addEventListener("click", () => {
    const loginEmail = document.querySelector('[data-auth-form="login"] [name="email"]');
    const forgotEmail = document.querySelector('[data-auth-form="forgot"] [name="email"]');
    if (loginEmail?.value) forgotEmail.value = loginEmail.value;
    activateTab("forgot");
    forgotEmail?.focus();
  });

  document.querySelectorAll("[data-auth-form]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const formName = form.dataset.authForm;
      if (!form.checkValidity()) {
        form.reportValidity();
        showStatus(formName, "请先完整填写并检查表单内容。", true);
        return;
      }
      const formData = new FormData(form);
      setBusy(form, true);
      showStatus(formName, "正在安全处理…");
      if (resendButton) resendButton.hidden = true;
      try {
        if (formName === "login") {
          await api("/login", {
            method: "POST",
            body: JSON.stringify({
              email: formData.get("email"),
              password: formData.get("password"),
              remember: formData.get("remember") === "on",
            }),
          });
          showStatus("login", "登录成功，正在进入账户中心。", false);
          window.location.assign(safeNext());
          return;
        }
        if (formName === "register") {
          const data = await api("/register", {
            method: "POST",
            body: JSON.stringify({
              display_name: formData.get("display_name"),
              email: formData.get("email"),
              password: formData.get("password"),
            }),
          });
          form.reset();
          showStatus("register", data.message, false);
          return;
        }
        if (formName === "forgot") {
          const data = await api("/password/forgot", {
            method: "POST",
            body: JSON.stringify({ email: formData.get("email") }),
          });
          showStatus("forgot", data.message, false);
          return;
        }
        if (formName === "reset") {
          if (formData.get("password") !== formData.get("confirmation")) {
            throw new Error("两次输入的密码不一致。");
          }
          const data = await api("/password/reset", {
            method: "POST",
            body: JSON.stringify({ token: resetToken, password: formData.get("password") }),
          });
          window.history.replaceState({}, "", "/login/");
          showStatus("reset", data.message, false);
          window.setTimeout(() => window.location.assign(safeNext()), 700);
        }
      } catch (error) {
        showStatus(formName, error.message, true);
        if (formName === "login" && error.code === "email_not_verified" && resendButton) {
          resendButton.hidden = false;
        }
      } finally {
        setBusy(form, false);
      }
    });
  });

  resendButton?.addEventListener("click", async () => {
    const email = document.querySelector('[data-auth-form="login"] [name="email"]')?.value;
    if (!email) return;
    resendButton.disabled = true;
    try {
      const data = await api("/resend-verification", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      showStatus("login", data.message, false);
      resendButton.hidden = true;
    } catch (error) {
      showStatus("login", error.message, true);
    } finally {
      resendButton.disabled = false;
    }
  });

  const bootstrap = async () => {
    if (resetToken) activateTab("reset");
    else activateTab("login");

    try {
      const config = await api("/config");
      const oauthProviders = config.oauth_providers || {};
      let oauthCount = 0;
      oauthButtons.forEach((button) => {
        const provider = button.dataset.oauthProvider;
        const enabled = oauthProviders[provider] === true;
        button.hidden = !enabled;
        if (enabled) {
          const params = new URLSearchParams({ next: safeNext() });
          button.href = `${API_ROOT}/oauth/${provider}/start?${params}`;
          oauthCount += 1;
        }
      });
      if (oauthGrid) oauthGrid.hidden = oauthCount === 0;
      if (oauthDivider) oauthDivider.hidden = oauthCount === 0;
      if (oauthNote) oauthNote.hidden = oauthProviders.google !== true;

      if (config.registration_available) {
        serviceNote.innerHTML = "<span></span>邮箱账户服务已连接";
      } else {
        serviceNote.innerHTML = "<span></span>账户后端已连接 · 邮件通道等待配置";
        if (registerTab) {
          registerTab.disabled = true;
          registerTab.title = "邮件通道配置后开放注册";
        }
      }
      await getCsrf();

      if (oauthError) {
        const messages = {
          access_denied: "你取消了平台授权，没有登录账户。",
          oauth_not_configured: "该一键登录方式尚未配置。",
          invalid_oauth_state: "一键登录请求已过期，请重新尝试。",
          oauth_account_conflict: "此账户已经关联了另一个同类登录身份。",
          account_disabled: "账户不可用，请联系站点维护者。",
        };
        showStatus("login", messages[oauthError] || "一键登录没有完成，请重新尝试。", true);
        query.delete("oauth_error");
        const cleanQuery = query.toString();
        window.history.replaceState({}, "", `${window.location.pathname}${cleanQuery ? `?${cleanQuery}` : ""}`);
      }

      if (verifyToken) {
        activateTab("login");
        showStatus("login", "正在验证邮箱…");
        try {
          const data = await api("/verify-email", {
            method: "POST",
            body: JSON.stringify({ token: verifyToken }),
          });
          window.history.replaceState({}, "", "/login/");
          showStatus("login", data.message, false);
          window.setTimeout(() => window.location.assign(safeNext()), 800);
          return;
        } catch (error) {
          showStatus("login", error.message, true);
        }
      }

      const session = await api("/session");
      if (session.authenticated) {
        showStatus("login", `已登录为 ${session.user.display_name}，正在返回。`);
        window.location.replace(safeNext());
      }
    } catch (error) {
      serviceNote.innerHTML = "<span></span>账户服务暂时不可用";
      serviceNote.classList.add("error");
      showStatus(resetToken ? "reset" : "login", error.message, true);
    }
  };

  bootstrap();
})();
