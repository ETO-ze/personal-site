(() => {
  "use strict";

  const API = "/api/auth/investment/portfolio";
  const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
  const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 6 });
  const PAGE_SIZE = 10;
  const money = (value) => currency.format(Number(value || 0));
  const signedMoney = (value) => `${Number(value || 0) > 0 ? "+" : ""}${money(value)}`;
  const signedPercent = (value) => `${Number(value || 0) > 0 ? "+" : ""}${Number(value || 0).toFixed(2)}%`;
  const tone = (element, value) => {
    element.classList.toggle("positive", Number(value || 0) > 0);
    element.classList.toggle("negative", Number(value || 0) < 0);
  };
  const setValue = (selector, value, toneValue) => {
    const element = document.querySelector(selector);
    if (!element) return;
    element.textContent = value;
    if (toneValue !== undefined) tone(element, toneValue);
  };

  const drawAllocation = (accounts) => {
    const canvas = document.querySelector("[data-allocation-chart]");
    if (!canvas) return;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    const bounds = canvas.getBoundingClientRect();
    canvas.width = Math.max(1, Math.round(bounds.width * ratio));
    canvas.height = Math.max(1, Math.round(bounds.height * ratio));
    const context = canvas.getContext("2d");
    context.scale(ratio, ratio);
    const radius = Math.min(bounds.width, bounds.height) * .34;
    const segments = accounts.flatMap((account, accountIndex) => [
      { label: `${account.name} · 持仓`, value: Math.max(0, Number(account.summary.market_value)), accountIndex, cash: false },
      { label: `${account.name} · 现金`, value: Math.max(0, Number(account.summary.cash)), accountIndex, cash: true },
    ]);
    const values = segments.map((segment) => segment.value);
    const total = values.reduce((sum, value) => sum + value, 0);
    const styles = getComputedStyle(document.documentElement);
    const baseColors = [styles.getPropertyValue("--cyan").trim(), styles.getPropertyValue("--lime").trim()];
    const colors = segments.map((segment) => segment.cash
      ? (segment.accountIndex ? "rgba(195,238,130,.38)" : "rgba(109,231,215,.38)")
      : baseColors[segment.accountIndex % baseColors.length]);
    context.lineWidth = Math.max(18, radius * .18);
    context.strokeStyle = "rgba(202,233,227,.08)";
    context.beginPath();
    context.arc(bounds.width / 2, bounds.height / 2, radius, 0, Math.PI * 2);
    context.stroke();
    if (total) {
      let start = -Math.PI / 2;
      values.forEach((value, index) => {
        const arc = value / total * Math.PI * 2;
        if (!arc) return;
        context.strokeStyle = colors[index % colors.length];
        context.beginPath();
        context.arc(bounds.width / 2, bounds.height / 2, radius, start + .014, start + arc - .014);
        context.stroke();
        start += arc;
      });
    }
    const legend = document.querySelector("[data-allocation-legend]");
    legend.replaceChildren(...segments.map((segment, index) => {
      const item = document.createElement("div");
      const name = document.createElement("span");
      name.style.setProperty("--legend-color", colors[index]);
      name.textContent = segment.label;
      const value = document.createElement("strong");
      value.textContent = money(segment.value);
      item.append(name, value);
      return item;
    }));
  };

  const renderValueBars = (accounts) => {
    const target = document.querySelector("[data-value-bars]");
    const accountColors = ["#6de7d7", "#a78bfa", "#ffb46a", "#7dd3fc"];
    const grouped = new Map();
    accounts.forEach((account, accountIndex) => {
      account.holdings.forEach((holding) => {
        const entry = grouped.get(holding.symbol) || { symbol: holding.symbol, cost: 0, market: 0, segments: [] };
        const cost = Number(holding.total_cost || 0);
        const market = Number(holding.market_value || 0);
        entry.cost += cost;
        entry.market += market;
        entry.segments.push({ accountName: account.name, accountIndex, cost, market });
        grouped.set(holding.symbol, entry);
      });
    });
    const holdings = [...grouped.values()].sort((a, b) => b.market - a.market || a.symbol.localeCompare(b.symbol));
    if (!holdings.length) {
      const empty = document.createElement("p");
      empty.className = "chart-empty";
      empty.textContent = "暂无持仓";
      target.replaceChildren(empty);
      return;
    }
    const legend = document.createElement("div");
    legend.className = "value-legend";
    accounts.forEach((account, accountIndex) => {
      const item = document.createElement("span");
      item.style.setProperty("--account-color", accountColors[accountIndex % accountColors.length]);
      item.textContent = account.name;
      legend.append(item);
    });
    const list = document.createElement("div");
    list.className = "value-bars-list";
    if (holdings.length > 7) list.classList.add("is-scrollable");
    const maximum = Math.max(...holdings.flatMap((holding) => [holding.cost, holding.market]), 1);
    list.replaceChildren(...holdings.map((holding) => {
      const row = document.createElement("div");
      row.className = "value-row";
      const head = document.createElement("div");
      const name = document.createElement("strong");
      name.textContent = holding.symbol;
      const account = document.createElement("small");
      account.textContent = holding.segments.length > 1 ? `${holding.segments.length} 个账户合并` : holding.segments[0].accountName;
      head.append(name, account);
      const bars = document.createElement("div");
      bars.className = "bar-pair";
      [["成本", holding.cost, "cost"], ["市值", holding.market, "market"]].forEach(([label, value, kind]) => {
        const line = document.createElement("div");
        const caption = document.createElement("span");
        caption.textContent = label;
        const track = document.createElement("i");
        holding.segments.forEach((segment) => {
          const segmentValue = Number(segment[kind] || 0);
          if (segmentValue <= 0) return;
          const fill = document.createElement("b");
          fill.className = kind;
          fill.style.width = `${segmentValue / maximum * 100}%`;
          fill.style.setProperty("--account-color", accountColors[segment.accountIndex % accountColors.length]);
          fill.title = `${segment.accountName} · ${label} ${money(segmentValue)}`;
          track.append(fill);
        });
        const amount = document.createElement("em");
        amount.textContent = money(value);
        line.append(caption, track, amount);
        bars.append(line);
      });
      row.append(head, bars);
      return row;
    }));
    target.replaceChildren(legend, list);
  };

  const drawSparkline = (canvas, history, positive) => {
    const bounds = canvas.getBoundingClientRect();
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.max(1, Math.round(bounds.width * ratio));
    canvas.height = Math.max(1, Math.round(bounds.height * ratio));
    const context = canvas.getContext("2d");
    context.scale(ratio, ratio);
    const points = (history || []).map((entry) => Number(entry[1])).filter(Number.isFinite);
    if (points.length < 2) return;
    const low = Math.min(...points);
    const high = Math.max(...points);
    const spread = high - low || 1;
    context.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue(positive ? "--lime" : "--red").trim();
    context.lineWidth = 1.5;
    context.beginPath();
    points.forEach((point, index) => {
      const x = 2 + index / (points.length - 1) * (bounds.width - 4);
      const y = 3 + (high - point) / spread * (bounds.height - 6);
      index ? context.lineTo(x, y) : context.moveTo(x, y);
    });
    context.stroke();
  };

  const cell = (label, value, className = "") => {
    const element = document.createElement("td");
    element.dataset.label = label;
    element.textContent = value;
    element.className = className;
    return element;
  };

  const attachPager = (host, items, renderPage) => {
    let page = 0;
    const pageCount = Math.max(1, Math.ceil(items.length / PAGE_SIZE));
    const pager = document.createElement("nav");
    pager.className = "list-pager";
    pager.setAttribute("aria-label", "分页");
    const previous = document.createElement("button");
    previous.type = "button";
    previous.textContent = "上一页";
    const state = document.createElement("span");
    const next = document.createElement("button");
    next.type = "button";
    next.textContent = "下一页";
    const draw = () => {
      renderPage(items.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE));
      state.textContent = `${page + 1} / ${pageCount}`;
      previous.disabled = page === 0;
      next.disabled = page >= pageCount - 1;
    };
    previous.addEventListener("click", () => { if (page > 0) { page -= 1; draw(); } });
    next.addEventListener("click", () => { if (page < pageCount - 1) { page += 1; draw(); } });
    if (pageCount > 1) {
      pager.append(previous, state, next);
      host.append(pager);
    }
    draw();
  };

  const renderHolding = (holding) => {
    const row = document.createElement("tr");
    const identity = document.createElement("td");
    identity.dataset.label = "股票";
    const ticker = document.createElement("div");
    ticker.className = "ticker";
    const mark = document.createElement("span");
    mark.className = "ticker-mark";
    mark.textContent = holding.symbol.slice(0, 3);
    const symbol = document.createElement("strong");
    symbol.textContent = holding.symbol;
    ticker.append(mark, symbol);
    identity.append(ticker);
    row.append(identity, cell("数量", number.format(Number(holding.quantity))), cell("平均成本", money(holding.average_cost)));
    const latest = document.createElement("td");
    latest.dataset.label = "最新价";
    latest.className = "latest-quote";
    const latestPrice = document.createElement("strong");
    latestPrice.textContent = money(holding.current_price);
    const sessionLabels = { overnight: "夜盘", pre: "盘前", regular: "常规盘", post: "盘后" };
    const latestSession = document.createElement("small");
    latestSession.textContent = `（${sessionLabels[holding.quote_session] || "最新"}）`;
    latest.append(latestPrice, latestSession);
    row.append(latest, cell("市值", money(holding.market_value)));
    const pnl = cell("未实现盈亏", `${signedMoney(holding.unrealized)} · ${signedPercent(holding.unrealized_percent)}`);
    tone(pnl, holding.unrealized);
    row.append(pnl);
    const chartCell = document.createElement("td");
    chartCell.dataset.label = "30D";
    const canvas = document.createElement("canvas");
    canvas.className = "sparkline";
    canvas.setAttribute("aria-label", `${holding.symbol} 近一个月价格走势`);
    chartCell.append(canvas);
    row.append(chartCell);
    requestAnimationFrame(() => drawSparkline(canvas, holding.history, Number(holding.current_price) >= Number(holding.average_cost)));
    return row;
  };

  const buildTradeList = (trades) => {
    const panel = document.createElement("div");
    panel.className = "trade-panel";
    if (!trades.length) {
      const empty = document.createElement("p");
      empty.className = "empty-trades";
      empty.textContent = "暂无买卖记录";
      panel.append(empty);
      return panel;
    }
    const rows = document.createElement("div");
    panel.append(rows);
    const labels = { deposit: "入金", withdrawal: "出金", buy: "买入", sell: "卖出" };
    attachPager(panel, trades, (pageItems) => {
      rows.replaceChildren(...pageItems.map((trade) => {
        const row = document.createElement("article");
        row.className = "trade-row";
        const date = document.createElement("time");
        date.dateTime = `${trade.date}T${trade.time || "00:00"}`;
        date.textContent = `${trade.date} ${trade.time || ""}`;
        const action = document.createElement("div");
        const badge = document.createElement("span");
        badge.className = `trade-badge ${trade.type}`;
        badge.textContent = labels[trade.type] || trade.type;
        const symbol = document.createElement("strong");
        symbol.textContent = trade.symbol || "USD";
        action.append(badge, symbol);
        const detail = document.createElement("span");
        detail.textContent = ["buy", "sell"].includes(trade.type)
          ? `${number.format(Number(trade.quantity))} 股 × ${money(trade.unit_price)}`
          : "账户资金流水";
        const amount = document.createElement("strong");
        const direction = trade.type === "withdrawal" ? -1 : 1;
        amount.textContent = ["deposit", "withdrawal"].includes(trade.type)
          ? signedMoney(direction * Number(trade.amount))
          : money(trade.amount);
        if (["deposit", "withdrawal"].includes(trade.type)) tone(amount, direction);
        row.append(date, action, detail, amount);
        return row;
      }));
    });
    return panel;
  };

  const buildCalendar = (entries) => {
    const wrapper = document.createElement("div");
    wrapper.className = "calendar-stack";
    const entryMap = new Map(entries.map((entry) => [entry.date, entry]));
    const cursor = new Date();
    cursor.setDate(1);
    const calendar = document.createElement("section");
    calendar.className = "pnl-calendar";
    const draw = () => {
      const year = cursor.getFullYear();
      const month = cursor.getMonth() + 1;
      const key = `${year}-${String(month).padStart(2, "0")}`;
      const heading = document.createElement("header");
      heading.className = "calendar-toolbar";
      const controls = document.createElement("div");
      const previous = document.createElement("button");
      previous.type = "button";
      previous.setAttribute("aria-label", "上一个月");
      previous.textContent = "‹";
      const title = document.createElement("h5");
      title.textContent = `${year} 年 ${month} 月`;
      const next = document.createElement("button");
      next.type = "button";
      next.setAttribute("aria-label", "下一个月");
      next.textContent = "›";
      previous.addEventListener("click", () => { cursor.setMonth(cursor.getMonth() - 1); draw(); });
      next.addEventListener("click", () => { cursor.setMonth(cursor.getMonth() + 1); draw(); });
      controls.append(previous, title, next);
      const monthEntries = entries.filter((entry) => entry.date.startsWith(key));
      const monthProfitValue = monthEntries.reduce((sum, entry) => sum + Number(entry.profit || 0), 0);
      const monthProfit = document.createElement("strong");
      monthProfit.textContent = `月度总盈亏 ${signedMoney(monthProfitValue)}`;
      tone(monthProfit, monthProfitValue);
      heading.append(controls, monthProfit);
      const weekdays = document.createElement("div");
      weekdays.className = "calendar-weekdays";
      ["日", "一", "二", "三", "四", "五", "六"].forEach((day) => {
        const label = document.createElement("span");
        label.textContent = day;
        weekdays.append(label);
      });
      const days = document.createElement("div");
      days.className = "calendar-days";
      const firstDay = new Date(year, month - 1, 1).getDay();
      const dayCount = new Date(year, month, 0).getDate();
      for (let index = 0; index < firstDay; index += 1) {
        const blank = document.createElement("span");
        blank.className = "calendar-blank";
        days.append(blank);
      }
      for (let day = 1; day <= dayCount; day += 1) {
        const date = `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
        const entry = entryMap.get(date);
        const cell = document.createElement("div");
        cell.className = "calendar-day";
        const dayNumber = document.createElement("span");
        dayNumber.textContent = String(day);
        cell.append(dayNumber);
        if (entry) {
          const profit = document.createElement("strong");
          profit.textContent = signedMoney(entry.profit);
          tone(profit, entry.profit);
          const cumulative = document.createElement("small");
          cumulative.textContent = `累计 ${signedMoney(entry.cumulative_profit)}`;
          tone(cumulative, entry.cumulative_profit);
          cell.append(profit, cumulative);
          cell.classList.add("has-pnl");
        }
        days.append(cell);
      }
      calendar.append(heading, weekdays, days);
      calendar.replaceChildren(heading, weekdays, days);
    };
    draw();
    wrapper.append(calendar);
    return wrapper;
  };

  const renderAccount = (account) => {
    const block = document.createElement("section");
    block.className = "account-block";
    const panel = document.createElement("article");
    panel.className = "account-panel";
    const header = document.createElement("header");
    header.className = "account-panel-head";
    const title = document.createElement("h3");
    title.textContent = account.name;
    const summary = document.createElement("div");
    summary.className = "account-summary";
    summary.innerHTML = `<span>总资产 <strong>${money(account.summary.total_assets)}</strong></span><span>现金 <strong>${money(account.summary.cash)}</strong></span>`;
    const pnl = document.createElement("span");
    pnl.textContent = `投资收益 ${signedMoney(account.summary.investment_profit)}`;
    tone(pnl, account.summary.investment_profit);
    summary.append(pnl);
    header.append(title, summary);
    panel.append(header);
    if (!account.holdings.length) {
      const empty = document.createElement("div");
      empty.className = "empty-account";
      empty.textContent = "暂无持仓";
      panel.append(empty);
    } else {
      const table = document.createElement("table");
      table.className = "holding-table";
      const thead = document.createElement("thead");
      const headRow = document.createElement("tr");
      ["股票", "数量", "平均成本", "最新价", "市值", "未实现盈亏", "30D"].forEach((text) => {
        const heading = document.createElement("th");
        heading.textContent = text;
        headRow.append(heading);
      });
      thead.append(headRow);
      const tbody = document.createElement("tbody");
      table.append(thead, tbody);
      panel.append(table);
      attachPager(panel, account.holdings, (pageItems) => {
        tbody.replaceChildren(...pageItems.map(renderHolding));
      });
    }
    const records = document.createElement("section");
    records.className = "account-subsection";
    const recordsHead = document.createElement("header");
    recordsHead.innerHTML = `<h4>买卖与资金记录</h4><span>${(account.trades || []).length} 笔</span>`;
    records.append(recordsHead, buildTradeList(account.trades || []));
    const pnlSection = document.createElement("section");
    pnlSection.className = "account-subsection";
    const pnlHead = document.createElement("header");
    pnlHead.innerHTML = "<h4>每日盈亏</h4><span>按月历</span>";
    pnlSection.append(pnlHead, buildCalendar(account.daily_pnl || []));
    block.append(panel, records, pnlSection);
    return block;
  };

  const render = (data) => {
    setValue("[data-total-assets]", money(data.summary.total_assets));
    setValue("[data-allocation-total]", money(data.summary.total_assets));
    setValue("[data-total-cost]", money(data.summary.total_cost));
    setValue("[data-total-profit]", signedMoney(data.summary.investment_profit), data.summary.investment_profit);
    const grid = document.querySelector("[data-account-grid]");
    grid.replaceChildren(...data.accounts.map(renderAccount));
    renderValueBars(data.accounts);
    const holdingCount = data.accounts.reduce((sum, account) => sum + account.holdings.length, 0);
    document.querySelector("[data-empty-state]").hidden = holdingCount !== 0;
    document.querySelector(".account-section").hidden = holdingCount === 0;
    const updated = data.quotes.market_time ? new Date(data.quotes.market_time * 1000) : null;
    document.querySelector("[data-quote-state]").dataset.stale = String(Boolean(data.quotes.stale));
    document.querySelector("[data-updated]").textContent = updated ? `${data.quotes.stale ? "缓存行情" : "行情"} · ${updated.toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" })}` : "账本已同步";
    requestAnimationFrame(() => drawAllocation(data.accounts));
  };

  let loading = false;
  const load = async () => {
    if (loading) return;
    loading = true;
    document.querySelector("[data-error-state]").hidden = true;
    try {
      const response = await fetch(API, { headers: { Accept: "application/json" }, cache: "no-store" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.message || "无法读取持仓数据。");
      render(data);
    } catch (error) {
      document.querySelector("[data-error-state]").hidden = false;
      document.querySelector("[data-error-copy]").textContent = error.message;
      document.querySelector("[data-updated]").textContent = "数据服务暂不可用";
    } finally {
      loading = false;
    }
  };

  document.querySelector("[data-retry]")?.addEventListener("click", load);
  let resizeTimer;
  window.addEventListener("resize", () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(load, 180); });
  window.setInterval(load, 60_000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
  load();
})();
