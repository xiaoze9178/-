"use strict";
const $ = (s, root = document) => root.querySelector(s);
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const money = (cents) => (cents / 100).toFixed(2);
const dateText = (value) =>
  value
    ? new Date(value).toLocaleString("zh-CN", {
        hour12: false,
        timeZone: "Asia/Shanghai",
      })
    : "—";
const icons = {
  bag: "M6 7h12l2 13H4L6 7ZM9 8V6a3 3 0 0 1 6 0v2",
  user: "M20 21v-2a7 7 0 0 0-14 0v2M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8",
  search: "m21 21-5-5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0",
  plus: "M12 5v14M5 12h14",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  leaf: "M20 3C9 2 2 9 5 16s16 8 15-13ZM5 20 16 8",
  box: "m3 7 9-5 9 5v12l-9 4-9-4V7Zm0 0 9 5 9-5M12 12v11M7 4l10 5",
  shield: "m12 2 9 4v7c0 5-9 9-9 9s-9-4-9-9V6l9-4ZM8 12l3 3 5-6",
  mail: "M3 5h18v14H3V5Zm0 0 9 8 9-8",
  check: "m5 12 4 4L19 6",
  trash: "M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7",
  back: "M20 12H4m6-6-6 6 6 6",
  clock: "M12 7v5l4 2M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
  close: "m6 6 12 12M18 6 6 18",
  diagonal: "M6 18 18 6M8 6h10v10",
  chart: "M4 19h16M6 15l4-5 4 2 5-7",
  receipt: "M5 3h14v18l-3-2-4 2-4-2-3 2V3ZM9 8h6M9 12h6",
  download: "M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4",
};
const icon = (name) =>
  `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[name] || icons.leaf}"/></svg>`;
const statusNames = {
  pending: "待付款",
  paid: "待发货",
  shipped: "待收货",
  completed: "已完成",
  cancelled: "已取消",
};
const mailNames = {
  file: "本地邮件已生成",
  sent: "SMTP 已发送",
  failed: "投递失败",
  pending: "等待投递",
  sending: "正在投递",
};
const state = {
  user: null,
  csrf: "",
  categories: [],
  cart: [],
  products: [],
  q: "",
  category: "",
  sort: "featured",
  orders: [],
  orderFilter: "",
  mail_mode: "file",
  demo: false,
  routeSequence: 0,
};
let toastTimer,
  authMode = "login",
  checkoutKey = null;

async function api(path, method = "GET", body) {
  const response = await fetch("/api" + path, {
    method,
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRF-Token": state.csrf },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const result = await response
    .json()
    .catch(() => ({ error: "服务器返回了无法识别的响应" }));
  if (!response.ok) {
    const error = new Error(result.error || "操作失败，请稍后重试");
    error.status = response.status;
    throw error;
  }
  return result;
}
function toast(message, error = false) {
  const el = $("#toast");
  el.textContent = message;
  el.className = "visible" + (error ? " error" : "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.className = ""), 3600);
}
function routePath() {
  return location.hash.replace(/^#/, "") || "/";
}
function title(heading, subtitle = "", breadcrumb = "") {
  return `<header class="page-title">
    ${breadcrumb ? `<div class="breadcrumb">${breadcrumb}</div>` : ""}
    <h1>${heading}</h1>
    ${subtitle ? `<p>${subtitle}</p>` : ""}
  </header>`;
}
function empty(heading, detail, {
  symbol = "bag", button = "浏览好物", href = "#/shop", action,
} = {}) {
  const control = action
    ? `<button class="button" type="button" data-action="${action}">${button}${icon("arrow")}</button>`
    : `<a class="button" href="${href}">${button}${icon("arrow")}</a>`;
  return `<section class="empty">
    <span class="empty-icon">${icon(symbol)}</span><h2>${heading}</h2>
    <p>${detail}</p>${control}
  </section>`;
}
function updateHeader() {
  const route = routePath();
  const navigation = [
    ["#/", "首页", route === "/"],
    ["#/shop", "好物商城", route === "/shop"],
    ["#/orders", "我的订单", route === "/orders"],
  ];
  if (state.user?.role === "admin")
    navigation.push(["#/admin", "商店管理", route.startsWith("/admin")]);
  $("#navigation").innerHTML = navigation.map(([href, label, active]) =>
    `<a href="${href}" class="nav-link"${active ? ' aria-current="page"' : ""}>${label}</a>`,
  ).join("");

  const count = state.cart.reduce((sum, item) => sum + item.quantity, 0);
  const inCart = ["/cart", "/checkout"].includes(route);
  $("#account").innerHTML = `
    <a class="cart-link" href="#/cart" aria-label="购物车，${count}件商品"${inCart ? ' aria-current="page"' : ""}>
      ${icon("bag")}<span class="cart-label">购物车</span><span class="cart-count">${count}</span>
    </a>
    ${state.user
      ? `<div class="account-member"><span class="account-name">${esc(state.user.name)}</span>
         <button class="small-link" data-action="logout">退出</button></div>`
      : `<button class="account-entry" data-action="auth">${icon("user")}<span>登录 / 注册</span></button>`}`;
}
async function loadCart() {
  state.cart = state.user ? (await api("/cart")).items : [];
  updateHeader();
}
function showModal(content, className = "") {
  const modal = $("#modal");
  const alreadyOpen = modal.open;
  modal.className = className;
  modal.innerHTML = `<div class="modal-inner">${content}</div>`;
  modal.scrollTop = 0;
  if (alreadyOpen) {
    // Enter the replacement content when switching tabs or views within a dialog.
    modal.querySelector("[data-dialog-focus], .close-modal")?.focus();
  } else modal.showModal();
}
function closeModal() {
  $("#modal").close();
}
function closeButton() {
  return `<button class="close-modal" type="button" data-action="close" aria-label="关闭对话框">${icon("close")}</button>`;
}
function modalHeading(heading) {
  return `<div class="modal-heading"><h2 id="modal-title">${heading}</h2>${closeButton()}</div>`;
}
function auth(mode = "login") {
  authMode = mode;
  const registering = mode === "register";
  showModal(`
    <img class="auth-photo" src="/static/images/edition/cover.webp" alt="">
    <div class="auth-body">
      ${modalHeading(registering ? "注册纸间账号" : "登录纸间")}
      <div class="auth-tabs" aria-label="账号操作">
        <button data-action="auth-tab" data-mode="login" aria-pressed="${!registering}">登录</button>
        <button data-action="auth-tab" data-mode="register" aria-pressed="${registering}">注册新账户</button>
      </div>
      <form data-form="auth">
        ${registering ? `<label class="field">你的称呼<input name="name" autocomplete="nickname"
          required minlength="2" maxlength="40" data-dialog-focus autofocus></label>` : ""}
        <label class="field">电子邮箱<input name="email" type="email" autocomplete="email"
          required maxlength="190" placeholder="hello@example.com"${registering ? "" : " data-dialog-focus autofocus"}></label>
        <label class="field">密码<input name="password" type="password"
          autocomplete="${registering ? "new-password" : "current-password"}" required
          minlength="${registering ? 8 : 1}" maxlength="128">
          ${registering ? "<small>至少 8 位，包含字母和数字</small>" : ""}
        </label>
        <p class="form-error" role="alert"></p>
        <button class="button full-width" type="submit">${registering ? "创建账户" : "登录"}${icon("arrow")}</button>
      </form>
      ${state.demo ? `<div class="demo-login"><p>本地演示账户</p><div class="actions">
        <button class="button secondary small" data-action="demo-login" data-role="customer">填入顾客账户</button>
        <button class="button secondary small" data-action="demo-login" data-role="admin">填入管理员账户</button>
      </div></div>` : ""}
    </div>`, "auth-dialog");
}
function requireUser() {
  if (state.user) return true;
  auth();
  return false;
}
const productPhotos = [
  ["notebook", "手账本"], ["pen", "中性笔"], ["mug", "马克杯"],
  ["notes", "便签"], ["tray", "收纳盘"], ["bag", "帆布袋"],
  ["bookmark", "书签"], ["calendar", "台历"], ["markers", "荧光笔"],
  ["pouch", "笔袋"], ["planner", "计划本"], ["tape", "胶带"],
];
const productImages = new Map(productPhotos.map(([name]) => [
  `/static/images/${name}.svg`, `/static/images/edition/${name}.webp`,
]));
function photo(source) {
  return esc(productImages.get(source) || source);
}
function price(cents) {
  return `<span class="price"><small>¥</small>${money(cents)}</span>`;
}
function productCard(p) {
  return `<article class="product-card">
    <button class="product-image" data-action="product" data-id="${p.id}" aria-label="查看${esc(p.name)}">
      <img src="${photo(p.image)}" alt="" width="512" height="512" loading="lazy">
      ${p.stock === 0 ? '<span class="product-tag sold-out">已售罄</span>' :
        p.tag ? `<span class="product-tag">${esc(p.tag)}</span>` : ""}
    </button>
    <div class="product-body">
      <p class="product-category">${esc(p.category)}</p>
      <h3><button class="product-name" data-action="product" data-id="${p.id}">${esc(p.name)}</button></h3>
      <p class="product-subtitle">${esc(p.subtitle)}</p>
      <div class="product-bottom">${price(p.price_cents)}
        <button class="add-button" data-action="add" data-id="${p.id}" ${p.stock ? "" : "disabled"}
          aria-label="将${esc(p.name)}加入购物车" title="加入购物车">${icon("plus")}</button>
      </div>
    </div>
  </article>`;
}
function filterBar() {
  return `<div class="filters">
    <div class="category-tabs" aria-label="商品分类">${["", ...state.categories].map(category =>
      `<button class="chip" data-action="category" data-value="${esc(category)}" aria-pressed="${state.category === category}">
        ${esc(category || "全部好物")}
      </button>`).join("")}</div>
    <div class="search-tools">
      <form class="search-form" data-form="search">
        <input name="q" type="search" maxlength="100" value="${esc(state.q)}" placeholder="搜索商品" aria-label="搜索商品">
        <button aria-label="开始搜索">${icon("search")}</button>
      </form>
      <select id="product-sort" aria-label="商品排序">${[
        ["featured", "精选推荐"], ["newest", "最新上架"],
        ["price_asc", "低价优先"], ["price_desc", "高价优先"],
      ].map(([value, label]) => `<option value="${value}" ${state.sort === value ? "selected" : ""}>${label}</option>`).join("")}</select>
    </div>
  </div>`;
}
const categoryNotes = {
  "纸本手账": "手账、计划本与便签",
  "书写工具": "中性笔与荧光笔",
  "桌面好物": "台历、笔袋与收纳",
  "生活小物": "马克杯、帆布袋与纸胶带",
};
function homePage(products) {
  return `<div class="container home-page">
    <div class="collection-line"><span>文具与生活选物</span><span>全店免运费</span></div>
    <section class="hero" aria-labelledby="cover-title">
      <div class="hero-copy">
        <span class="hero-rule" aria-hidden="true"></span>
        <h1 id="cover-title">把日常，<br>写成喜欢的样子。</h1>
        <p>为书写、记录和整理，挑几件趁手的好物。</p>
        <a class="button hero-button" href="#/shop" data-action="browse-category" data-value="">逛逛商城${icon("arrow")}</a>
      </div>
      <div class="hero-art"><img src="/static/images/edition/cover.webp"
        alt="暖色日光下的雾绿布面手账、中性笔和陶瓷杯" width="1536" height="1024" fetchpriority="high"></div>
    </section>
    <nav class="category-index" aria-label="按商品类别浏览">
      ${state.categories.map(category => `<a href="#/shop" data-action="browse-category" data-value="${esc(category)}">
        <span><strong>${esc(category)}</strong><small>${esc(categoryNotes[category] || "")}</small></span>${icon("diagonal")}
      </a>`).join("")}
    </nav>
    <section class="featured" aria-labelledby="featured-title">
      <header class="section-heading">
        <h2 id="featured-title">纸间精选</h2>
        <a class="text-link" href="#/shop" data-action="browse-category" data-value="">查看全部好物${icon("arrow")}</a>
      </header>
      ${products.length ? `<div class="product-grid">${products.slice(0, 4).map(productCard).join("")}</div>` :
        empty("商品上架中", "欢迎稍后回来浏览。")}
    </section>
  </div>`;
}
async function shopPage(home, seq) {
  const params = new URLSearchParams({ q: state.q, category: state.category, sort: state.sort });
  const result = await api(home ? "/products" : "/products?" + params);
  if (seq !== state.routeSequence) return;
  state.products = result.products;
  $("#main").innerHTML = home ? homePage(result.products) : `<div class="container catalogue">
    ${title("好物商城", "手账、书写工具、桌面用品与生活小物。")}
    ${filterBar()}
    <section aria-label="商品列表">
      <div class="catalogue-count" aria-live="polite">
        <span>${state.q ? `「${esc(state.q)}」的搜索结果` : esc(state.category || "全部好物")}</span>
        <span>${result.products.length} 件商品</span>
      </div>
      ${result.products.length ? `<div class="product-grid">${result.products.map(productCard).join("")}</div>` :
        empty("没找到符合条件的好物", "可以换一个关键词，或查看全部分类。", {
          symbol: "search", button: "清除筛选", action: "clear-filters",
        })}
    </section>
  </div>`;
}
async function productDetail(id) {
  const { product: p } = await api("/products/" + id);
  showModal(`<div class="product-detail">
    <img src="${photo(p.image)}" alt="${esc(p.name)}" width="512" height="512">
    <div class="detail-copy">
      ${closeButton()}
      <p class="eyebrow">${esc(p.category)}</p>
      <h2 id="modal-title">${esc(p.name)}</h2>
      ${price(p.price_cents)}
      <p class="detail-description">${esc(p.description)}</p>
      <div class="detail-stock"><span>${p.stock ? `库存 ${p.stock} 件` : "已售罄"}</span><span>全店免运费</span></div>
      <button class="button full-width" data-action="add" data-id="${p.id}" ${p.stock ? "" : "disabled"}>
        ${icon("bag")}${p.stock ? "加入购物车" : "暂时售罄"}
      </button>
      <p class="detail-feedback" role="status"></p>
    </div>
  </div>`, "product-dialog");
}
async function addCart(id) {
  if (!requireUser()) return;
  const current = state.cart.find((x) => x.product.id === id);
  await api("/cart/" + id, "PUT", { quantity: (current?.quantity || 0) + 1 });
  await loadCart();
  const feedback = $(".product-dialog[open] .detail-feedback");
  if (feedback) {
    feedback.classList.remove("form-error");
    feedback.textContent = "已加入购物车";
  } else toast("已加入购物车");
}
function totals(items) {
  return items.reduce((sum, item) => sum + item.product.price_cents * item.quantity, 0);
}
function summaryHTML(checkout = false) {
  const total = totals(state.cart);
  const quantity = state.cart.reduce((sum, item) => sum + item.quantity, 0);
  return `<aside class="panel summary">
    <div class="summary-heading"><h2>订单摘要</h2><span>${quantity} 件</span></div>
    <div class="summary-row"><span>商品金额</span><span>¥${money(total)}</span></div>
    <div class="summary-row"><span>配送费用</span><span>免运费</span></div>
    <div class="summary-total"><span>合计</span>${price(total)}</div>
    ${checkout
      ? `<button type="submit" form="checkout-form" class="button">提交订单${icon("arrow")}</button>`
      : `<a class="button" href="#/checkout">前往结算${icon("arrow")}</a>`}
    <p class="caption">${icon("shield")} 模拟支付，不产生真实扣款</p>
  </aside>`;
}
function cartRow({ product: p, quantity }) {
  return `<div class="cart-row">
    <button class="cart-photo" data-action="product" data-id="${p.id}" aria-label="查看${esc(p.name)}" ${p.active ? "" : "disabled"}>
      <img class="cart-thumb" src="${photo(p.image)}" alt="" width="112" height="112">
    </button>
    <div class="cart-info">
      <h3>${esc(p.name)}</h3>
      <p class="caption">${esc(p.category)} · ${p.active ? `库存 ${p.stock} 件` : "已下架，请移除"}</p>
      <p class="unit-price">单价 ¥${money(p.price_cents)}</p>
    </div>
    <div class="cart-controls">
      ${price(p.price_cents * quantity)}
      <div class="quantity">
        <button type="button" data-action="quantity" data-id="${p.id}" data-quantity="${quantity - 1}" aria-label="减少${esc(p.name)}数量">−</button>
        <span>${quantity}</span>
        <button type="button" data-action="quantity" data-id="${p.id}" data-quantity="${quantity + 1}" aria-label="增加${esc(p.name)}数量"
          ${!p.active || quantity >= Math.min(99, p.stock) ? "disabled" : ""}>+</button>
      </div>
      <button class="small-link" data-action="quantity" data-id="${p.id}" data-quantity="0">移除</button>
    </div>
  </div>`;
}
async function cartPage(seq) {
  const signedIn = requireUser();
  if (signedIn) await loadCart();
  if (seq !== state.routeSequence) return;
  let content = empty("购物车是空的", "选好的商品会显示在这里。");
  if (!signedIn) content = empty("登录后查看购物车", "已加入的商品会随账号保存。", { action: "auth", button: "登录纸间" });
  else if (state.cart.length)
    content = `<div class="split-layout"><section class="panel cart-list" aria-label="购物车商品">${state.cart.map(cartRow).join("")}</section>${summaryHTML()}</div>`;
  $("#main").innerHTML = `<div class="container transaction-page">
    ${title("我的购物车", "", '<a href="#/shop">好物商城</a> / 购物车')}${content}
  </div>`;
}
async function checkoutPage(seq) {
  if (!state.user) return cartPage(seq);
  await loadCart();
  if (seq !== state.routeSequence) return;
  const heading = title("填写订单", "", '<a href="#/cart">购物车</a> / 填写订单');
  if (!state.cart.length) {
    $("#main").innerHTML = `<div class="container transaction-page">${heading}
      ${empty("购物车没有可结算的商品", "将商品加入购物车后，即可填写订单。")}
    </div>`;
    return;
  }
  checkoutKey ||= crypto.randomUUID();
  $("#main").innerHTML = `<div class="container transaction-page">
    ${heading}
    <ol class="steps" aria-label="结算步骤"><li class="is-complete">购物车</li><li aria-current="step">填写订单</li><li>模拟付款</li></ol>
    <div class="split-layout">
      <section class="panel checkout-panel">
        <h2>收货与通知</h2>
        <p class="caption">课程演示请填写测试资料。</p>
        <form id="checkout-form" data-form="checkout" class="spacer">
          <div class="form-grid">
            <label class="field">收货人<input name="recipient" required minlength="2" maxlength="40" autocomplete="name" value="${esc(state.user.name)}"></label>
            <label class="field">联系电话<input name="phone" type="tel" required minlength="6" maxlength="24" autocomplete="tel" placeholder="填写测试联系电话"></label>
          </div>
          <label class="field">收货地址<textarea name="address" required minlength="5" maxlength="300" autocomplete="street-address" placeholder="省市区、街道及详细地址"></textarea></label>
          <label class="field">通知邮箱<input name="email" type="email" required maxlength="190" autocomplete="email" value="${esc(state.user.email)}">
            <small>${state.mail_mode === "file" ? "订单内可预览付款与发货邮件。" : "付款、发货后将发送邮件通知。"}</small>
          </label>
          <div class="notice">提交订单后会预留库存，可在「我的订单」中付款或取消。</div>
          <p class="form-error" role="alert"></p>
        </form>
      </section>
      ${summaryHTML(true)}
    </div>
  </div>`;
}
function mailHTML(order, admin) {
  if (!order.notifications.length) return "";
  return `<details class="mail-block">
    <summary>${icon("mail")} 邮件通知 <span>${order.notifications.length} 封</span></summary>
    ${order.notifications.map(n => `<div class="mail-message">
      <strong>${esc(n.subject)}</strong>
      <span class="status ${esc(n.status)}">${mailNames[n.status] || esc(n.status)}</span>
      <p class="caption">收件人：${esc(n.recipient)} · ${dateText(n.created_at)}</p>
      <pre>${esc(n.body)}</pre>
      ${n.error ? `<p class="form-error">${esc(n.error)}</p>` : ""}
      ${admin && ["pending", "failed"].includes(n.status) ?
        `<button class="button small secondary" data-action="retry-mail" data-id="${n.id}">重试投递</button>` : ""}
    </div>`).join("")}
  </details>`;
}
function orderSteps(status) {
  const phases = ["pending", "paid", "shipped", "completed"];
  const current = phases.indexOf(status);
  if (current < 0) return "";
  return `<ol class="steps order-steps" aria-label="订单进度">${phases.map((phase, i) =>
    `<li${i < current ? ' class="is-complete"' : i === current ? ' aria-current="step"' : ""}>${statusNames[phase]}</li>`).join("")}</ol>`;
}
function orderActions(order, admin) {
  const id = order.id;
  if (admin) {
    return order.status === "paid"
      ? `<button class="button small" data-action="ship" data-id="${id}">${icon("box")}填写物流并发货</button>`
      : "";
  }
  if (order.status === "pending") return `
    <button class="button small secondary" data-action="cancel-order" data-id="${id}">取消订单</button>
    <button class="button small" data-action="pay" data-id="${id}">模拟付款</button>`;
  if (order.status === "shipped")
    return `<button class="button small" data-action="complete-order" data-id="${id}">确认收货</button>`;
  return "";
}
function orderCard(order, admin = false) {
  const o = order;
  const count = o.items.reduce((sum, item) => sum + item.quantity, 0);
  return `<article class="order-card">
    <div class="order-top">
      <div><h2>${esc(o.number)}</h2><p>${dateText(o.created_at)} · 北京时间</p></div>
      <span class="status ${esc(o.status)}">${statusNames[o.status]}</span>
    </div>
    <div class="order-content">
      ${orderSteps(o.status)}
      <div class="order-items">${o.items.map(i => `<div class="order-item">
        <img src="${photo(i.image)}" alt="" width="72" height="72" loading="lazy">
        <div><h3>${esc(i.name)}</h3><p>¥${money(i.price_cents)} × ${i.quantity}</p></div>
        <span>¥${money(i.price_cents * i.quantity)}</span>
      </div>`).join("")}</div>
      <div class="order-address">
        <div><span class="caption">收货信息</span><strong>${esc(o.recipient)} · ${esc(o.phone)}</strong><span>${esc(o.address)}</span></div>
        ${o.tracking ? `<div><span class="caption">物流单号</span><strong>${esc(o.tracking)}</strong></div>` : ""}
      </div>
      <div class="order-bottom">
        <div class="order-total"><span class="caption">共 ${count} 件 · 合计</span>${price(o.total_cents)}</div>
        <div class="actions">${orderActions(o, admin)}</div>
      </div>
      ${mailHTML(o, admin)}
    </div>
  </article>`;
}
async function ordersPage(seq, admin = false) {
  if (!requireUser()) {
    $("#main").innerHTML = `<div class="container transaction-page">${title("我的订单")}
      ${empty("登录后查看订单", "查看付款、物流与邮件通知。", { action: "auth", button: "登录纸间" })}
    </div>`;
    return;
  }
  const result = await api(admin ? "/admin/orders" : "/orders");
  if (seq !== state.routeSequence) return;
  state.orders = result.orders;
  const filtered = state.orders.filter(o => !state.orderFilter || o.status === state.orderFilter);
  const content = `<div class="toolbar order-toolbar">
    <div class="category-tabs" aria-label="按订单状态筛选">${[["", "全部订单"], ...Object.entries(statusNames)].map(([value, label]) =>
      `<button class="chip" aria-pressed="${state.orderFilter === value}" data-action="order-filter" data-value="${value}">${label}</button>`).join("")}</div>
    <span class="caption result-count">${filtered.length} 笔订单</span>
  </div>
  ${filtered.length ? `<div class="order-list">${filtered.map(o => orderCard(o, admin)).join("")}</div>` :
    empty(state.orderFilter ? "此状态暂无订单" : "还没有订单",
      state.orderFilter ? "切换筛选条件可查看其他订单。" : admin ? "顾客提交订单后可在这里处理发货。" : "提交订单后可在这里查看进度。",
      state.orderFilter ? { action: "clear-order-filter", button: "查看全部订单" } :
        admin ? { href: "#/admin/products", button: "查看商品管理" } : {})}`;
  $("#main").innerHTML = admin ? adminLayout("orders", "查看订单状态，处理发货与邮件通知。", content)
    : `<div class="container transaction-page">${title("我的订单", "查询订单状态、物流与通知。")}${content}</div>`;
}
const adminLinks = [
  ["stats", "经营概览", "#/admin", "chart"],
  ["products", "商品管理", "#/admin/products", "box"],
  ["orders", "订单管理", "#/admin/orders", "receipt"],
];
function adminLayout(active, subtitle, content) {
  const [, label] = adminLinks.find(([key]) => key === active);
  return `<div class="container admin-layout">
    <aside class="admin-sidebar">
      <p class="admin-label">商店管理</p>
      <nav aria-label="管理导航">${adminLinks.map(([key, name, href, symbol]) =>
        `<a href="${href}"${key === active ? ' aria-current="page"' : ""}>${icon(symbol)}<span>${name}</span></a>`).join("")}</nav>
      <a class="admin-back" href="#/shop">${icon("back")}返回商城</a>
    </aside>
    <div class="admin-content">${title(label, subtitle)}${content}</div>
  </div>`;
}
function chartHTML(series) {
  const peak = Math.max(0, ...series.map(day => day.revenue_cents));
  const max = Math.max(1, peak);
  const points = series.map((day, i) => {
    const x = series.length === 1 ? 300 : 20 + i * 560 / (series.length - 1);
    return `${x},${160 - (day.revenue_cents / max) * 130}`;
  });
  return `<div class="chart-wrap">
    <svg class="chart" viewBox="0 0 600 180" role="img" aria-label="每日模拟销售额，峰值 ${money(peak)} 元">
      <path class="chart-grid" d="M20 30H580M20 95H580M20 160H580"/>
      ${points.length > 1 ? `<path class="chart-area" d="M20 160L${points.join("L")}L580 160Z"/>` : ""}
      ${points.length ? `<path class="chart-line" d="M${points.join("L")}"/>` : ""}
      ${points.length === 1 ? `<circle class="chart-point" cx="300" cy="${points[0].split(",")[1]}" r="5"/>` : ""}
    </svg>
    <div class="chart-labels"><span>${series[0]?.date || ""}</span><span>峰值 ¥${money(peak)}</span><span>${series.at(-1)?.date || ""}</span></div>
  </div>`;
}
let statsStart = "", statsEnd = "";
async function statsPage(seq) {
  const params = new URLSearchParams();
  if (statsStart) params.set("start", statsStart);
  if (statsEnd) params.set("end", statsEnd);
  const report = await api("/admin/stats?" + params);
  if (seq !== state.routeSequence) return;
  statsStart = report.start;
  statsEnd = report.end;
  const metrics = [
    ["模拟销售额", "¥" + money(report.revenue_cents), "所选时间范围"],
    ["已付款订单", report.order_count + " 笔", "售出 " + report.units + " 件"],
    ["待发货", report.pending_shipment + " 笔", "全部待处理订单"],
    ["顾客总数", report.customers + " 位", "全部已注册顾客"],
  ];
  const content = `<div class="toolbar report-toolbar">
    <form class="date-form" data-form="stats">
      <label><span>从</span><input type="date" name="start" required value="${esc(report.start)}" aria-label="统计开始日期"></label>
      <label><span>至</span><input type="date" name="end" required value="${esc(report.end)}" aria-label="统计结束日期"></label>
      <button class="button small">查看报表</button>
    </form>
    <a class="button secondary small" href="/api/admin/stats.csv?start=${esc(report.start)}&amp;end=${esc(report.end)}" download>导出 CSV 报表${icon("download")}</a>
  </div>
  <div class="stat-grid">${metrics.map(([label, value, note]) =>
    `<div class="stat-card"><p>${label}</p><strong>${value}</strong><small>${note}</small></div>`).join("")}</div>
  <div class="stat-panels">
    <section class="panel"><h2>销售趋势</h2><p class="caption">每日模拟销售额 · 人民币</p>${chartHTML(report.series)}</section>
    <section class="panel"><h2>销售排行</h2><p class="caption">按模拟销售额排序</p>
      ${report.ranking.length ? `<ol class="rankings">${report.ranking.slice(0, 6).map((item, i) =>
        `<li class="ranking-row"><span class="rank">${i + 1}</span><div class="rank-info">${esc(item.name)}<small>已售 ${item.quantity} 件</small></div>
          <span>¥${money(item.revenue_cents)}</span></li>`).join("")}</ol>` :
        '<p class="ranking-empty">所选时间范围暂无已付款订单。</p>'}
    </section>
  </div>
  <p class="report-note">按北京时间的付款日期统计。金额与销量包含已模拟付款、已发货和已完成的订单。</p>`;
  $("#main").innerHTML = adminLayout("stats", "查看销售额、订单和发货情况。", content);
}
async function adminProducts(seq) {
  const result = await api("/admin/products");
  if (seq !== state.routeSequence) return;
  state.products = result.products;
  const content = `<div class="toolbar">
    <span class="caption">共 ${state.products.length} 件商品</span>
    <button class="button small" data-action="new-product">${icon("plus")}添加商品</button>
  </div>
  <div class="table-wrap" tabindex="0" role="region" aria-label="商品管理列表">
    <table>
      <thead><tr><th scope="col">商品</th><th scope="col">分类</th><th scope="col">售价</th><th scope="col">库存</th><th scope="col">状态</th><th scope="col">操作</th></tr></thead>
      <tbody>${state.products.map(p => `<tr>
        <th scope="row"><div class="table-product"><img src="${photo(p.image)}" alt="" width="56" height="56" loading="lazy">
          <div><strong>${esc(p.name)}</strong><small>${esc(p.subtitle)}</small></div></div></th>
        <td data-label="分类">${esc(p.category)}</td><td data-label="售价">¥${money(p.price_cents)}</td><td data-label="库存">${p.stock}</td>
        <td data-label="状态"><span class="status ${p.active ? "completed" : "cancelled"}">${p.active ? "上架中" : "已下架"}</span></td>
        <td><div class="actions">
          <button class="button secondary small" data-action="edit-product" data-id="${p.id}">编辑</button>
          ${p.active ? `<button class="button danger small" data-action="delete-product" data-id="${p.id}">下架</button>` : ""}
        </div></td>
      </tr>`).join("")}</tbody>
    </table>
  </div>`;
  $("#main").innerHTML = adminLayout("products", "维护商品信息、售价与可售库存。", content);
}
function editProduct(id) {
  const p = state.products.find(x => x.id === id) || {
    name: "", subtitle: "", description: "", category: state.categories[0],
    price_cents: 1000, stock: 10, tag: "", image: "/static/images/notebook.svg", active: true,
  };
  showModal(`
    ${modalHeading(id ? "编辑商品" : "添加商品")}
    <form data-form="product" data-id="${id || ""}">
      <label class="field">商品名称<input name="name" required minlength="2" maxlength="100" value="${esc(p.name)}"></label>
      <label class="field">一句话介绍<input name="subtitle" required minlength="2" maxlength="160" value="${esc(p.subtitle)}"></label>
      <div class="form-grid">
        <label class="field">分类<select name="category">${state.categories.map(c =>
          `<option ${c === p.category ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></label>
        <label class="field">售价（元）<input name="price" type="number" required min="0.01" max="99999.99" step="0.01" value="${money(p.price_cents)}"></label>
        <label class="field">可售库存<input name="stock" type="number" required min="0" max="100000" step="1" value="${p.stock}">
          <small>已预留订单库存不计入可售库存</small></label>
        <label class="field">角标<input name="tag" maxlength="20" value="${esc(p.tag)}" placeholder="例如：新品"></label>
      </div>
      <label class="field">商品图片<select name="image">${productPhotos.map(([name, label]) => {
        const value = `/static/images/${name}.svg`;
        return `<option value="${value}" ${p.image === value ? "selected" : ""}>${label}</option>`;
      }).join("")}</select></label>
      <label class="field">详细描述<textarea name="description" required minlength="5" maxlength="3000">${esc(p.description)}</textarea></label>
      <label class="check-label"><input name="active" type="checkbox" ${p.active ? "checked" : ""}>上架销售</label>
      <p class="form-error" role="alert"></p>
      <button class="button full-width">保存商品${icon("check")}</button>
    </form>`, "edit-dialog");
}
function payDialog(id) {
  const o = state.orders.find(order => order.id === id);
  if (!o) return;
  showModal(`${modalHeading("模拟付款")}
    <div class="payment-ticket"><p>订单 ${esc(o.number)}</p><div class="pay-amount">${price(o.total_cents)}</div></div>
    <div class="notice warning">此操作用于课程模拟，不产生真实扣款。</div>
    <form data-form="pay" data-id="${id}">
      <label class="check-label"><input name="confirm" type="checkbox" required>我已了解本次为模拟付款</label>
      <p class="form-error" role="alert"></p>
      <button class="button full-width">确认模拟付款${icon("check")}</button>
    </form>`);
}
function shipDialog(id) {
  const o = state.orders.find(order => order.id === id);
  if (!o) return;
  showModal(`${modalHeading("填写物流并发货")}
    <div class="ship-info"><span class="caption">订单 ${esc(o.number)}</span><strong>${esc(o.recipient)}</strong><span>${esc(o.address)}</span></div>
    <form data-form="ship" data-id="${id}">
      <label class="field">物流公司及单号<input name="tracking" required minlength="5" maxlength="100" placeholder="演示物流 PD202600001"></label>
      <div class="notice">提交后进入待收货状态，并生成发货通知。</div>
      <p class="form-error" role="alert"></p>
      <button class="button full-width">确认发货${icon("box")}</button>
    </form>`);
}
function confirmAction(heading, description, action, id) {
  showModal(`${modalHeading(heading)}<p class="confirmation-copy">${description}</p>
    <div class="actions dialog-actions">
      <button class="button secondary" data-action="close">返回</button>
      <button class="button" data-action="${action}" data-id="${id}">${heading.startsWith("确认") ? "" : "确认"}${heading}</button>
    </div>`);
}
async function render() {
  const seq = ++state.routeSequence,
    path = routePath();
  updateHeader();
  $("#main").setAttribute("aria-busy", "true");
  try {
    if (
      path.startsWith("/admin") &&
      (!state.user || state.user.role !== "admin")
    ) {
      $("#main").innerHTML =
        `<div class="container transaction-page">${title("商店管理")}
          ${empty("请使用管理员账户登录", "登录后可管理商品、处理发货和查看销售报表。", {
            symbol: "shield", action: "auth", button: "登录账户",
          })}</div>`;
      return;
    }
    if (path === "/" || path === "/shop") await shopPage(path === "/", seq);
    else if (path === "/cart") await cartPage(seq);
    else if (path === "/checkout") await checkoutPage(seq);
    else if (path === "/orders") await ordersPage(seq);
    else if (path === "/admin" || path === "/admin/stats") await statsPage(seq);
    else if (path === "/admin/products") await adminProducts(seq);
    else if (path === "/admin/orders") await ordersPage(seq, true);
    else
      $("#main").innerHTML =
        `<div class="container transaction-page">${empty("页面找不到了", "请从商城继续浏览。")}</div>`;
  } catch (error) {
    if (seq === state.routeSequence)
      $("#main").innerHTML =
        `<div class="container transaction-page">${empty("页面暂时无法加载", esc(error.message), {
          symbol: "clock", action: "refresh", button: "重新加载",
        })}</div>`;
  } finally {
    if (seq === state.routeSequence) $("#main").removeAttribute("aria-busy");
  }
}
document.addEventListener("click", async (event) => {
  if (event.target.closest("a.skip-link")) {
    event.preventDefault();
    $("#main").focus();
    return;
  }
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const action = button.dataset.action,
    id = Number(button.dataset.id);
  if (action === "browse-category") {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    state.q = "";
    state.sort = "featured";
    state.category = button.dataset.value;
    location.hash = "#/shop";
    return;
  }
  button.disabled = true;
  try {
    if (action === "auth") auth();
    else if (action === "close") closeModal();
    else if (action === "auth-tab") auth(button.dataset.mode);
    else if (action === "demo-login") {
      if (authMode !== "login") auth();
      const form = $('[data-form="auth"]');
      form.email.value =
        button.dataset.role === "admin"
          ? "admin@paper.test"
          : "demo@paper.test";
      form.password.value =
        button.dataset.role === "admin" ? "Admin123!" : "Demo123!";
    } else if (action === "logout") {
      await api("/auth/logout", "POST", {}).then((r) => (state.csrf = r.csrf));
      state.user = null;
      state.cart = [];
      checkoutKey = null;
      closeModal();
      toast("已退出账户");
      if (routePath() !== "/") location.hash = "#/";
      else await render();
    } else if (action === "product") await productDetail(id);
    else if (action === "add") await addCart(id);
    else if (action === "clear-filters") {
      state.q = "";
      state.category = "";
      state.sort = "featured";
      await render();
    } else if (action === "category") {
      state.category = button.dataset.value;
      await render();
    } else if (action === "quantity") {
      await api("/cart/" + id, "PUT", {
        quantity: Number(button.dataset.quantity),
      });
      await render();
    } else if (action === "order-filter" || action === "clear-order-filter") {
      state.orderFilter = button.dataset.value || "";
      await render();
    } else if (action === "pay") payDialog(id);
    else if (action === "cancel-order")
      confirmAction(
        "取消订单",
        "取消后会释放预留库存，已取消的订单无法再次付款。",
        "confirm-cancel",
        id,
      );
    else if (action === "confirm-cancel") {
      await api("/orders/" + id + "/cancel", "POST", {});
      closeModal();
      toast("订单已取消，库存已释放");
      await render();
    } else if (action === "complete-order")
      confirmAction(
        "确认收货",
        "确认你已收到本次订单中的全部好物。",
        "confirm-complete",
        id,
      );
    else if (action === "confirm-complete") {
      await api("/orders/" + id + "/complete", "POST", {});
      closeModal();
      toast("订单已完成，谢谢你的喜欢");
      await render();
    } else if (action === "new-product") editProduct();
    else if (action === "edit-product") editProduct(id);
    else if (action === "delete-product")
      confirmAction(
        "下架商品",
        "商品将不再展示在商城中，历史订单会继续保留。",
        "confirm-delete",
        id,
      );
    else if (action === "confirm-delete") {
      await api("/admin/products/" + id, "DELETE");
      closeModal();
      toast("商品已下架");
      await render();
    } else if (action === "ship") shipDialog(id);
    else if (action === "retry-mail") {
      await api("/admin/notifications/" + id + "/retry", "POST", {});
      toast("已执行邮件投递，请查看最新状态");
      await render();
    } else if (action === "refresh") await render();
    else if (action === "reload") location.reload();
  } catch (error) {
    const feedback = action === "add" && $(".product-dialog[open] .detail-feedback");
    if (feedback) {
      feedback.classList.add("form-error");
      feedback.textContent = error.message;
    } else toast(error.message, true);
  } finally {
    button.disabled = false;
  }
});
document.addEventListener("submit", async (event) => {
  const form = event.target.closest("[data-form]");
  if (!form) return;
  event.preventDefault();
  if (form.dataset.busy) return;
  const obj = Object.fromEntries(new FormData(form));
  const buttons = [
    ...form.querySelectorAll('button[type="submit"],button:not([type])'),
    ...document.querySelectorAll(`button[form="${form.id || "_none"}"]`),
  ];
  form.dataset.busy = "true";
  buttons.forEach((b) => (b.disabled = true));
  const errorEl = $(".form-error", form);
  if (errorEl) errorEl.textContent = "";
  try {
    const kind = form.dataset.form;
    if (kind === "auth") {
      const r = await api("/auth/" + authMode, "POST", obj);
      state.user = r.user;
      state.csrf = r.csrf;
      checkoutKey = null;
      await loadCart();
      closeModal();
      toast("欢迎你，" + state.user.name);
      await render();
    } else if (kind === "search") {
      state.q = obj.q.trim();
      await render();
    } else if (kind === "checkout") {
      const r = await api("/orders", "POST", {
        ...obj,
        request_key: checkoutKey,
      });
      checkoutKey = null;
      state.orders = [r.order];
      state.orderFilter = "";
      await loadCart();
      location.hash = "#/orders";
      await render();
      payDialog(r.order.id);
    } else if (kind === "pay") {
      await api("/orders/" + form.dataset.id + "/pay", "POST", {
        confirm_demo: true,
      });
      closeModal();
      toast("模拟付款成功，订单等待发货");
      await render();
    } else if (kind === "ship") {
      await api("/admin/orders/" + form.dataset.id + "/ship", "POST", {
        tracking: obj.tracking,
      });
      closeModal();
      toast("已发货，发货确认邮件已进入通知记录");
      await render();
    } else if (kind === "product") {
      await api(
        "/admin/products" + (form.dataset.id ? "/" + form.dataset.id : ""),
        form.dataset.id ? "PUT" : "POST",
        { ...obj, stock: Number(obj.stock), active: form.active.checked },
      );
      closeModal();
      toast("商品已保存");
      await render();
    } else if (kind === "stats") {
      if (obj.start > obj.end) throw new Error("开始日期不能晚于结束日期");
      statsStart = obj.start;
      statsEnd = obj.end;
      await render();
    }
  } catch (error) {
    if (errorEl) errorEl.textContent = error.message;
    else toast(error.message, true);
  } finally {
    delete form.dataset.busy;
    buttons.forEach((b) => (b.disabled = false));
  }
});
document.addEventListener("change", (event) => {
  if (event.target.id === "product-sort") {
    state.sort = event.target.value;
    render();
  }
});
$("#modal").addEventListener("click", (event) => {
  if (event.target === $("#modal")) {
    const r = event.target.getBoundingClientRect();
    if (
      event.clientX < r.left ||
      event.clientX > r.right ||
      event.clientY < r.top ||
      event.clientY > r.bottom
    )
      closeModal();
  }
});
window.addEventListener("hashchange", () => {
  window.scrollTo(0, 0);
  render();
});
async function boot() {
  try {
    Object.assign(state, await api("/session"));
    await loadCart();
    await render();
  } catch (error) {
    $("#main").innerHTML =
      `<div class="container transaction-page">${empty("暂时无法连接商店", esc(error.message), {
        symbol: "clock", action: "reload", button: "重试连接",
      })}</div>`;
  }
}
boot();
