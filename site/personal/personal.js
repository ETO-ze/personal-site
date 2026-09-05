// Lightweight progressive enhancement used before the Anime.js experiment.
(() => {
      const root = document.documentElement;
      const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      const desktopPointer = window.matchMedia("(min-width: 768px) and (pointer: fine)").matches;

      const updatePointer = (x, y) => {
        root.style.setProperty("--mx", `${x}px`);
        root.style.setProperty("--my", `${y}px`);
      };

      if (!reducedMotion && desktopPointer) {
        updatePointer(window.innerWidth * 0.5, window.innerHeight * 0.2);

        window.addEventListener("pointermove", (event) => {
          updatePointer(event.clientX, event.clientY);
        }, { passive: true });

        window.addEventListener("mouseleave", () => {
          updatePointer(window.innerWidth * 0.5, window.innerHeight * 0.2);
        });
      }

      const revealItems = Array.from(document.querySelectorAll(".reveal"));
      if (reducedMotion || !("IntersectionObserver" in window)) {
        revealItems.forEach((element) => element.classList.add("in-view"));
        return;
      }

      const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("in-view");
            observer.unobserve(entry.target);
          }
        });
      }, { threshold: 0.12 });

      revealItems.forEach((element, index) => {
        element.style.transitionDelay = `${Math.min(index * 42, 260)}ms`;
        observer.observe(element);
      });
    })();

// Shared account state and the first public guestbook surface.
(() => {
  "use strict";

  const API_ROOT = "/api/auth";
  const authLink = document.querySelector("[data-auth-link]");
  const authLabel = document.querySelector("[data-auth-label]");
  const avatar = document.querySelector("[data-auth-avatar]");
  const avatarImage = document.querySelector("[data-auth-avatar-image]");
  const avatarInitial = document.querySelector("[data-auth-avatar-initial]");
  const form = document.querySelector("[data-guestbook-form]");
  const signIn = document.querySelector("[data-guestbook-signin]");
  const list = document.querySelector("[data-guestbook-list]");
  const status = document.querySelector("[data-guestbook-status]");
  const textarea = form?.querySelector("textarea");
  const counter = document.querySelector("[data-guestbook-count]");
  let currentUser = null;
  let csrfToken = "";

  const jsonRequest = async (path, options = {}, retry = true) => {
    const method = options.method || "GET";
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    if (method !== "GET" && method !== "HEAD") {
      if (!csrfToken) {
        const csrfResponse = await fetch(`${API_ROOT}/csrf`, {
          credentials: "same-origin",
          cache: "no-store",
          headers: { Accept: "application/json" },
        });
        if (!csrfResponse.ok) throw new Error("无法建立安全会话。");
        csrfToken = (await csrfResponse.json()).csrf_token || "";
      }
      headers["Content-Type"] = "application/json";
      headers["X-CSRF-Token"] = csrfToken;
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
        csrfToken = "";
        return jsonRequest(path, options, false);
      }
      const error = new Error(data.message || "请求没有完成，请稍后再试。");
      error.status = response.status;
      throw error;
    }
    return data;
  };

  const initialFor = (name) => Array.from((name || "D").trim())[0]?.toUpperCase() || "D";

  const renderAccount = (session) => {
    currentUser = session.authenticated ? session.user : null;
    if (!authLink || !authLabel) return;
    if (!currentUser) {
      authLink.href = `/login/?next=${encodeURIComponent(`${location.pathname}${location.hash}`)}`;
      authLink.dataset.authenticated = "false";
      authLabel.textContent = "Login";
      if (avatar) avatar.hidden = true;
      if (form) form.hidden = true;
      if (signIn) signIn.hidden = false;
      return;
    }
    authLink.href = "/account/";
    authLink.dataset.authenticated = "true";
    authLink.title = `${currentUser.display_name} · 个人主页`;
    authLabel.textContent = currentUser.display_name;
    if (avatar) avatar.hidden = false;
    if (avatarInitial) avatarInitial.textContent = initialFor(currentUser.display_name);
    if (avatarImage && currentUser.avatar_url) {
      avatarImage.src = currentUser.avatar_url;
      avatarImage.hidden = false;
      avatarImage.addEventListener("error", () => { avatarImage.hidden = true; }, { once: true });
    }
    if (form) form.hidden = false;
    if (signIn) signIn.hidden = true;
  };

  const makeAvatar = (author) => {
    const shell = document.createElement("span");
    shell.className = "guestbook-avatar";
    const fallback = document.createElement("span");
    fallback.textContent = initialFor(author.display_name);
    shell.append(fallback);
    if (author.avatar_url) {
      const image = document.createElement("img");
      image.src = author.avatar_url;
      image.alt = "";
      image.referrerPolicy = "no-referrer";
      image.addEventListener("error", () => image.remove(), { once: true });
      shell.append(image);
    }
    return shell;
  };

  const renderEntries = (entries) => {
    if (!list) return;
    list.replaceChildren();
    if (!entries.length) {
      const empty = document.createElement("p");
      empty.className = "guestbook-empty";
      empty.textContent = "还没有留言。";
      list.append(empty);
      return;
    }
    entries.forEach((entry) => {
      const article = document.createElement("article");
      article.className = "guestbook-entry";
      const head = document.createElement("header");
      head.append(makeAvatar(entry.author));
      const identity = document.createElement("div");
      const name = document.createElement("strong");
      name.textContent = entry.author.display_name;
      const time = document.createElement("time");
      time.dateTime = new Date(entry.created_at * 1000).toISOString();
      time.textContent = new Intl.DateTimeFormat("zh-CN", {
        month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
      }).format(new Date(entry.created_at * 1000));
      identity.append(name, time);
      head.append(identity);
      if (entry.can_delete) {
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "guestbook-delete";
        remove.textContent = "删除";
        remove.addEventListener("click", async () => {
          remove.disabled = true;
          try {
            await jsonRequest(`/guestbook/${encodeURIComponent(entry.id)}`, { method: "DELETE" });
            article.remove();
            if (status) status.textContent = "留言已删除。";
          } catch (error) {
            remove.disabled = false;
            if (status) status.textContent = error.message;
          }
        });
        head.append(remove);
      }
      const body = document.createElement("p");
      body.textContent = entry.body;
      article.append(head, body);
      list.append(article);
    });
  };

  textarea?.addEventListener("input", () => {
    if (counter) counter.textContent = String(textarea.value.length);
  });

  form?.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!currentUser) return location.assign("/login/?next=/%23guestbook");
    if (!form.checkValidity()) return form.reportValidity();
    const button = form.querySelector("button[type='submit']");
    button.disabled = true;
    if (status) status.textContent = "正在发布……";
    try {
      const result = await jsonRequest("/guestbook", {
        method: "POST",
        body: JSON.stringify({ body: textarea.value }),
      });
      textarea.value = "";
      if (counter) counter.textContent = "0";
      const listing = await jsonRequest("/guestbook");
      renderEntries(listing.entries || [result.entry]);
      if (status) status.textContent = "留言已发布。";
    } catch (error) {
      if (error.status === 401) return location.assign("/login/?next=/%23guestbook");
      if (status) status.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });

  if (!authLink && !list) return;
  Promise.all([
    jsonRequest("/session"),
    list ? jsonRequest("/guestbook") : Promise.resolve({ entries: [] }),
  ]).then(([session, guestbook]) => {
    renderAccount(session);
    renderEntries(guestbook.entries || []);
  }).catch(() => {
    renderAccount({ authenticated: false });
    if (status) status.textContent = "留言暂时无法加载。";
  });
})();
