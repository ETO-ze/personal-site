(() => {
  "use strict";

  const API_ROOT = "/api/auth";
  const ADMIN_PATH = "/account/investment-d889d1f5240580696d85/";
  const form = document.querySelector("[data-transaction-form]");
  let csrfToken = "";
  let accounts = [];
  let transactions = [];
  let feeSchedule = null;
  let tradeNotification = { recipients: [], enabled: false };
  const deliveryPanel = document.querySelector("[data-trade-delivery]");
  const sendEmailToggle = form.elements.send_email;

  const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
  const typeLabels = {
    deposit: "入金", withdrawal: "出金", buy: "买入", sell: "卖出",
    dividend: "股息", fee: "费用", tax: "税费",
  };

  const setAccess = (state, title, copy) => {
    const card = document.querySelector("[data-admin-status]");
    card.dataset.state = state;
    document.querySelector("[data-status-title]").textContent = title;
    document.querySelector("[data-status-copy]").textContent = copy;
  };
  const setStatus = (message, error = false) => {
    const target = document.querySelector("[data-form-status]");
    target.textContent = message;
    target.classList.toggle("error", error);
  };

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

  const today = () => new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Hong_Kong" });
  const currentTime = () => {
    const parts = new Intl.DateTimeFormat("en-GB", {
      timeZone: "Asia/Hong_Kong", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
    }).formatToParts(new Date());
    const value = Object.fromEntries(parts.map((part) => [part.type, part.value]));
    return `${value.hour}:${value.minute}`;
  };

  const isNewTrade = () => !form.elements.id.value && ["buy", "sell"].includes(form.elements.transaction_type.value);

  const selectedNotificationRecipients = () => Array.from(
    document.querySelectorAll('[data-transaction-recipients] input[type="checkbox"]:checked'),
    (input) => input.value,
  );

  const syncDeliveryControls = () => {
    const enabled = isNewTrade() && sendEmailToggle.checked;
    document.querySelectorAll('[data-transaction-recipients] input[type="checkbox"]').forEach((input) => {
      input.disabled = !enabled;
    });
    document.querySelector("[data-transaction-recipients]")?.classList.toggle("is-disabled", !enabled);
  };

  const renderTransactionRecipients = (selectAll = true) => {
    const list = document.querySelector("[data-transaction-recipients]");
    const recipients = tradeNotification.recipients || [];
    if (!recipients.length) {
      const empty = document.createElement("p");
      empty.className = "recipient-empty";
      empty.textContent = "通知通讯录为空。请先在右侧添加邮箱地址。";
      list.replaceChildren(empty);
      syncDeliveryControls();
      return;
    }
    const previous = new Set(selectedNotificationRecipients());
    list.replaceChildren(...recipients.map((email) => {
      const label = document.createElement("label");
      const input = document.createElement("input");
      input.type = "checkbox";
      input.value = email;
      input.checked = selectAll || previous.has(email);
      const mark = document.createElement("span");
      mark.setAttribute("aria-hidden", "true");
      const text = document.createElement("b");
      text.textContent = email;
      label.append(input, mark, text);
      return label;
    }));
    syncDeliveryControls();
  };

  const updateDelivery = (resetSelection = false) => {
    const eligible = isNewTrade();
    deliveryPanel.hidden = !eligible;
    if (!eligible) {
      sendEmailToggle.checked = false;
    } else if (resetSelection) {
      sendEmailToggle.checked = true;
      renderTransactionRecipients(true);
    }
    syncDeliveryControls();
  };

  const updateFields = (resetDelivery = false) => {
    const type = form.elements.transaction_type.value;
    const trade = ["buy", "sell"].includes(type);
    const symbol = ["buy", "sell", "dividend"].includes(type);
    const amount = !trade;
    const tax = ["buy", "sell", "dividend"].includes(type);
    const feeMode = trade;
    document.querySelector('[data-field="symbol"]').hidden = !symbol;
    document.querySelector('[data-field="quantity"]').hidden = !trade;
    document.querySelector('[data-field="unit_price"]').hidden = !trade;
    document.querySelector('[data-field="amount"]').hidden = !amount;
    document.querySelector('[data-field="tax"]').hidden = !tax;
    document.querySelector('[data-field="fee_mode"]').hidden = !feeMode;
    document.querySelector('[data-field="fee"]').hidden = !(type === "dividend" || (trade && form.elements.fee_mode.value === "manual"));
    form.elements.symbol.required = symbol;
    form.elements.quantity.required = trade;
    form.elements.unit_price.required = trade;
    form.elements.amount.required = amount;
    document.querySelector("[data-amount-label]").textContent = type === "dividend" ? "税前股息（USD）" : "金额（USD）";
    updateDelivery(resetDelivery);
    updatePreview();
  };

  const updatePreview = () => {
    const type = form.elements.transaction_type.value;
    const quantity = Number(form.elements.quantity.value || 0);
    const price = Number(form.elements.unit_price.value || 0);
    const gross = quantity * price;
    let fee = 0;
    let copy = "Trade25 买入佣金为 $0。";
    let grossLabel = "预计成交金额";
    let feeLabel = "自动手续费";
    if (type === "sell" && form.elements.fee_mode.value === "auto" && gross > 0) {
      const sec = Math.ceil(gross * Number(feeSchedule?.sec_rate || .0000206) * 100) / 100;
      const tafRaw = quantity * Number(feeSchedule?.finra_per_share || .000119);
      const taf = Math.ceil(Math.min(5.95, Math.max(.01, tafRaw)) * 100) / 100;
      fee = sec + taf;
      copy = `SEC ${money.format(sec)} + FINRA TAF ${money.format(taf)}`;
    } else if (["buy", "sell"].includes(type) && form.elements.fee_mode.value === "manual") {
      fee = Number(form.elements.fee.value || 0);
      copy = "将按汇丰账单中的实际费用保存。";
    } else if (!(["buy", "sell"].includes(type))) {
      grossLabel = "流水金额";
      feeLabel = "费用";
      copy = ({
        deposit: "入金只增加现金，不计入投资收益。",
        withdrawal: "出金只减少现金，不计入投资亏损。",
        dividend: "股息按税费后的净额计入投资收益。",
        fee: "独立费用会从现金和投资收益中扣除。",
        tax: "独立税费会从现金和投资收益中扣除。",
      })[type] || "金额将进入对应账户流水。";
    }
    document.querySelector("[data-preview-gross-label]").textContent = grossLabel;
    document.querySelector("[data-preview-fee-label]").textContent = feeLabel;
    document.querySelector("[data-preview-gross]").textContent = money.format(gross || Number(form.elements.amount.value || 0));
    document.querySelector("[data-preview-fee]").textContent = money.format(fee);
    document.querySelector("[data-preview-copy]").textContent = copy;
  };

  const defaultDividendTax = () => {
    if (form.elements.transaction_type.value !== "dividend") return;
    const amount = Number(form.elements.amount.value || 0);
    form.elements.tax.value = amount > 0 ? (amount * 0.10).toFixed(6) : "0.000000";
  };

  const renderAccounts = () => {
    const select = document.querySelector("[data-account-select]");
    const selected = select.value;
    select.replaceChildren(...accounts.map((account) => {
      const option = document.createElement("option");
      option.value = account.id;
      option.textContent = account.name;
      return option;
    }));
    if (accounts.some((account) => account.id === selected)) select.value = selected;

    const balances = document.querySelector("[data-account-balances]");
    balances.replaceChildren(...accounts.map((account) => {
      const card = document.createElement("article");
      card.className = "balance-card";
      const label = document.createElement("span");
      label.textContent = account.name;
      const value = document.createElement("strong");
      value.textContent = money.format(Number(account.cash));
      const caption = document.createElement("small");
      caption.textContent = "账本现金余额 · USD";
      const flow = document.createElement("div");
      flow.className = "balance-flow";
      const net = document.createElement("span");
      net.textContent = `净入金 ${money.format(Number(account.net_contributions || 0))}`;
      const breakdown = document.createElement("small");
      breakdown.textContent = `入金 ${money.format(Number(account.deposits || 0))} · 出金 ${money.format(Number(account.withdrawals || 0))}`;
      flow.append(net, breakdown);
      card.append(label, value, caption, flow);
      return card;
    }));

    const editors = document.querySelector("[data-account-editors]");
    editors.replaceChildren(...accounts.map((account) => {
      const accountForm = document.createElement("form");
      accountForm.className = "account-name-form";
      const label = document.createElement("label");
      const caption = document.createElement("span");
      caption.textContent = `账户 ${account.display_order === 10 ? "A" : "B"}`;
      const input = document.createElement("input");
      input.name = "name";
      input.maxLength = 48;
      input.required = true;
      input.value = account.name;
      label.append(caption, input);
      const button = document.createElement("button");
      button.type = "submit";
      button.className = "quiet-button";
      button.textContent = "更新名称";
      accountForm.append(label, button);
      accountForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        button.disabled = true;
        try {
          await api(`/admin/investment/accounts/${encodeURIComponent(account.id)}`, { method: "PATCH", body: JSON.stringify({ name: input.value }) });
          await loadLedger();
        } catch (error) { setStatus(error.message, true); }
        finally { button.disabled = false; }
      });
      return accountForm;
    }));
  };

  const transactionSummary = (transaction) => {
    if (["buy", "sell"].includes(transaction.transaction_type)) {
      return `${transaction.quantity.replace(/\.?0+$/, "")} 股 × ${money.format(Number(transaction.unit_price))}`;
    }
    return transaction.symbol || transaction.note || "USD 流水";
  };

  const editTransaction = (transaction) => {
    form.elements.id.value = transaction.id;
    form.elements.account_id.value = transaction.account_id;
    form.elements.transaction_type.value = transaction.transaction_type;
    form.elements.trade_date.value = transaction.trade_date;
    form.elements.trade_time.value = transaction.trade_time || currentTime();
    form.elements.symbol.value = transaction.symbol;
    form.elements.quantity.value = transaction.quantity;
    form.elements.unit_price.value = transaction.unit_price;
    form.elements.amount.value = transaction.amount;
    form.elements.fee.value = transaction.fee;
    form.elements.tax.value = transaction.tax;
    form.elements.fee_mode.value = transaction.fee_mode;
    form.elements.note.value = transaction.note;
    document.querySelector("[data-editor-title]").textContent = "编辑流水";
    document.querySelector("[data-save-button]").textContent = "更新流水";
    updateFields();
    form.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const renderTransactions = () => {
    const list = document.querySelector("[data-transaction-list]");
    document.querySelector("[data-record-count]").textContent = `${transactions.length} 条`;
    if (!transactions.length) {
      const empty = document.createElement("p");
      empty.className = "empty-history";
      empty.textContent = "还没有流水。先录入账户的第一笔入金或买入。";
      list.replaceChildren(empty);
      return;
    }
    list.replaceChildren(...transactions.map((transaction) => {
      const row = document.createElement("article");
      row.className = "transaction-row";
      const date = document.createElement("div");
      date.className = "transaction-date";
      date.textContent = `${transaction.trade_date} · ${transaction.trade_time}`;
      const main = document.createElement("div");
      main.className = "transaction-main";
      const title = document.createElement("strong");
      title.textContent = `${typeLabels[transaction.transaction_type]}${transaction.symbol ? ` · ${transaction.symbol}` : ""}`;
      const meta = document.createElement("small");
      meta.textContent = `${transaction.account_name} · ${transactionSummary(transaction)}`;
      main.append(title, meta);
      const amount = document.createElement("div");
      amount.className = "transaction-money";
      amount.textContent = money.format(Number(transaction.amount));
      const amountMeta = document.createElement("small");
      amountMeta.textContent = "成交/流水金额";
      amount.append(amountMeta);
      const fees = document.createElement("div");
      fees.className = "transaction-fees";
      fees.textContent = money.format(Number(transaction.fee) + Number(transaction.tax));
      const feeMeta = document.createElement("small");
      const breakdown = transaction.fee_breakdown || {};
      feeMeta.textContent = breakdown.sec ? `SEC ${breakdown.sec} · FINRA ${breakdown.finra_taf}` : "手续费 + 税费";
      fees.append(feeMeta);
      const actions = document.createElement("div");
      actions.className = "transaction-actions";
      const edit = document.createElement("button");
      edit.type = "button";
      edit.textContent = "编辑";
      edit.addEventListener("click", () => editTransaction(transaction));
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "删除";
      remove.addEventListener("click", async () => {
        if (!window.confirm(`确定删除 ${transaction.trade_date} 的${typeLabels[transaction.transaction_type]}记录？`)) return;
        remove.disabled = true;
        try {
          await api(`/admin/investment/transactions/${encodeURIComponent(transaction.id)}`, { method: "DELETE" });
          await loadLedger();
          if (form.elements.id.value === transaction.id) resetForm();
        } catch (error) { setStatus(error.message, true); }
        finally { remove.disabled = false; }
      });
      actions.append(edit, remove);
      row.append(date, main, amount, fees, actions);
      return row;
    }));
  };

  const loadLedger = async () => {
    const data = await api("/admin/investment");
    accounts = data.accounts || [];
    transactions = data.transactions || [];
    feeSchedule = data.fee_schedule || null;
    tradeNotification = data.trade_notification || { recipients: [], enabled: false };
    document.querySelector('[data-notification-form] textarea[name="recipients"]').value = (tradeNotification.recipients || []).join("\n");
    document.querySelector("[data-notification-count]").textContent = `${(tradeNotification.recipients || []).length} 个地址`;
    renderTransactionRecipients(true);
    renderAccounts();
    renderTransactions();
    updatePreview();
  };

  const resetForm = () => {
    form.reset();
    form.elements.id.value = "";
    form.elements.trade_date.value = today();
    form.elements.trade_time.value = currentTime();
    form.elements.tax.value = "0.00";
    form.elements.fee.value = "0.00";
    document.querySelector("[data-editor-title]").textContent = "新增流水";
    document.querySelector("[data-save-button]").textContent = "保存流水";
    setStatus("");
    updateFields(true);
  };

  form.addEventListener("input", updatePreview);
  form.elements.amount.addEventListener("input", defaultDividendTax);
  form.elements.transaction_type.addEventListener("change", () => {
    if (!form.elements.id.value) defaultDividendTax();
    updateFields(true);
  });
  form.elements.fee_mode.addEventListener("change", () => updateFields());
  sendEmailToggle.addEventListener("change", syncDeliveryControls);
  document.querySelector("[data-reset-form]").addEventListener("click", resetForm);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.checkValidity()) return form.reportValidity();
    const values = Object.fromEntries(new FormData(form));
    const id = values.id;
    delete values.id;
    delete values.send_email;
    const sendTradeEmail = !id && ["buy", "sell"].includes(values.transaction_type) && sendEmailToggle.checked;
    values.send_email = sendTradeEmail;
    values.notification_recipients = sendTradeEmail ? selectedNotificationRecipients() : [];
    const button = document.querySelector("[data-save-button]");
    button.disabled = true;
    setStatus("正在校验 FIFO 持仓并保存…");
    try {
      const result = await api(id ? `/admin/investment/transactions/${encodeURIComponent(id)}` : "/admin/investment/transactions", {
        method: id ? "PATCH" : "POST",
        body: JSON.stringify(values),
      });
      await loadLedger();
      resetForm();
      const notification = result.notification || {};
      const notificationStatus = notification.status || "skipped";
      const recipientCount = Number(notification.recipient_count || 0);
      const failedCount = Number(notification.failed_count || 0);
      let notificationCopy = "";
      if (!id && ["buy", "sell"].includes(values.transaction_type)) {
        if (!values.send_email) notificationCopy = "本次未发送邮件。";
        else if (notificationStatus === "sent") notificationCopy = `通知邮件已发送给 ${recipientCount} 个收件人。`;
        else if (["partial", "partially_sent"].includes(notificationStatus)) notificationCopy = `邮件已发送 ${recipientCount} 封，${failedCount} 封失败。`;
        else if (notificationStatus === "failed") notificationCopy = `流水已保存，但 ${failedCount || recipientCount || "所选"} 个收件人的邮件发送失败。`;
        else if (notificationStatus === "unavailable") notificationCopy = "流水已保存，但邮件服务当前不可用。";
        else notificationCopy = values.notification_recipients.length ? "流水已保存，邮件通知未执行。" : "流水已保存；本次没有选择收件人。";
      }
      setStatus(id ? "流水已更新。" : `流水已保存，公开持仓页会读取最新结果。${notificationCopy}`,
        ["failed", "partial", "partially_sent"].includes(notificationStatus));
    } catch (error) {
      if (error.status === 401) return window.location.assign(`/login/?next=${encodeURIComponent(ADMIN_PATH)}`);
      setStatus(error.message, true);
    } finally { button.disabled = false; }
  });

  document.querySelector("[data-notification-form]").addEventListener("submit", async (event) => {
    event.preventDefault();
    const notificationForm = event.currentTarget;
    const status = document.querySelector("[data-notification-status]");
    const button = notificationForm.querySelector("button");
    button.disabled = true;
    status.classList.remove("error");
    status.textContent = "正在保存…";
    try {
      const result = await api("/admin/investment/notification-settings", {
        method: "PATCH",
        body: JSON.stringify({ recipients: notificationForm.elements.recipients.value }),
      });
      tradeNotification = result.trade_notification;
      notificationForm.elements.recipients.value = (tradeNotification.recipients || []).join("\n");
      document.querySelector("[data-notification-count]").textContent = `${(tradeNotification.recipients || []).length} 个地址`;
      renderTransactionRecipients(true);
      status.textContent = tradeNotification.recipients.length
        ? `已保存 ${tradeNotification.recipients.length} 个收件邮箱，后续新增买卖将自动通知。`
        : "已清空收件邮箱，买卖通知已暂停。";
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    } finally { button.disabled = false; }
  });

  document.querySelector("[data-export]").addEventListener("click", () => {
    const headers = ["date", "time", "account", "type", "symbol", "quantity", "unit_price", "amount", "fee", "tax", "fee_mode", "note"];
    const escape = (value) => `"${String(value ?? "").replaceAll('"', '""')}"`;
    const rows = transactions.map((item) => [item.trade_date, item.trade_time, item.account_name, item.transaction_type, item.symbol, item.quantity, item.unit_price, item.amount, item.fee, item.tax, item.fee_mode, item.note]);
    const blob = new Blob(["\ufeff", [headers, ...rows].map((row) => row.map(escape).join(",")).join("\r\n")], { type: "text/csv;charset=utf-8" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `duskrain-investment-${today()}.csv`;
    link.click();
    URL.revokeObjectURL(link.href);
  });

  const bootstrap = async () => {
    try {
      await getCsrf();
      const session = await api("/session");
      if (!session.authenticated || !session.user) {
        window.location.replace(`/login/?next=${encodeURIComponent(ADMIN_PATH)}`);
        return;
      }
      if (session.user.role !== "owner") {
        setAccess("error", "没有管理权限", "该地址只允许站点 owner 账户访问。");
        return;
      }
      setAccess("authenticated", `已验证：${session.user.display_name}`, "管理权限有效。这里只显示给当前 owner。 ");
      document.querySelector("[data-admin-content]").hidden = false;
      await loadLedger();
      resetForm();
    } catch (error) {
      setAccess("error", "管理服务暂不可用", error.message);
    }
  };

  bootstrap();
})();
