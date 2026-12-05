"""JSON endpoints. Mutations use CSRF, authorization, validation and transactions."""
import csv
import io
import re
import secrets
import threading
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from functools import wraps
from flask import Blueprint, Response, current_app, g, jsonify, render_template, request, session
from sqlalchemy import delete, func, select, update
from werkzeug.security import check_password_hash, generate_password_hash
from .models import CartItem, Notification, Order, OrderItem, Product, User, now
from .seed import CATEGORIES
from .mail import deliver, enqueue

api = Blueprint('api', __name__)
attempts, attempt_lock = {}, threading.Lock()


class ApiError(Exception):
    def __init__(self, message, code=400):
        self.message, self.code = message, code


def require_login(admin=False):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not g.user:
                raise ApiError('请先登录后继续', 401)
            if admin and g.user.role != 'admin':
                raise ApiError('需要管理员权限', 403)
            return fn(*args, **kwargs)
        return wrapped
    return decorator


def data():
    obj = request.get_json(silent=True)
    if not isinstance(obj, dict):
        raise ApiError('请求内容必须是 JSON 对象')
    return obj


def text_value(obj, key, low=1, high=100):
    value = obj.get(key)
    if not isinstance(value, str) or not low <= len(value.strip()) <= high or any(ord(c) < 32 for c in value):
        raise ApiError(f'{key} 字段不符合要求（{low}—{high} 个字符）')
    return value.strip()


def int_value(obj, key, low=0, high=100000):
    value = obj.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ApiError(f'{key} 必须为 {low}—{high} 的整数')
    return value


def email_value(obj):
    value = text_value(obj, 'email', 5, 190).lower()
    if not re.fullmatch(r'[A-Za-z0-9.!#$%&\x27*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+', value):
        raise ApiError('请输入有效的电子邮箱地址')
    return value


def user_json(user):
    return dict(id=user.id, name=user.name, email=user.email, role=user.role) if user else None


def product_json(p):
    return {key: getattr(p, key) for key in ('id', 'name', 'subtitle', 'description', 'category', 'price_cents', 'stock', 'image', 'tag', 'active')}


def notice_json(n):
    return {key: getattr(n, key) for key in ('id', 'order_id', 'recipient', 'subject', 'body', 'status', 'error', 'created_at')}


def order_json(order):
    result = {key: getattr(order, key) for key in ('id', 'number', 'status', 'total_cents', 'recipient', 'phone', 'address', 'email', 'tracking', 'created_at', 'paid_at', 'shipped_at')}
    result['items'] = [{key: getattr(i, key) for key in ('product_id', 'name', 'price_cents', 'quantity', 'image')} for i in order.items]
    result['notifications'] = [notice_json(n) for n in g.db.scalars(select(Notification).where(Notification.order_id == order.id).order_by(Notification.id))]
    return result


def lock_user():
    g.db.scalar(select(User).where(User.id == g.user.id).with_for_update())


def owned_order(order_id, admin=False):
    order = g.db.get(Order, order_id)
    if not order or (not admin and order.user_id != g.user.id):
        raise ApiError('订单不存在', 404)
    return order


@api.get('/')
def home():
    return render_template('index.html')


@api.get('/api/health')
def health():
    g.db.execute(select(1))
    return jsonify(status='ok', database=current_app.extensions['db_engine'].dialect.name)


@api.get('/api/session')
def get_session():
    session.setdefault('csrf', secrets.token_urlsafe(32))
    return jsonify(user=user_json(g.user), csrf=session['csrf'], categories=CATEGORIES,
                   mail_mode=current_app.config['MAIL_MODE'], demo=current_app.config['SEED_DEMO'])


@api.post('/api/auth/register')
def register():
    obj = data()
    email, name = email_value(obj), text_value(obj, 'name', 2, 40)
    password = text_value(obj, 'password', 8, 128)
    if not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
        raise ApiError('密码至少 8 位，需包含字母和数字')
    if g.db.scalar(select(User).where(User.email == email)):
        raise ApiError('该邮箱已注册，请直接登录', 409)
    user = User(email=email, name=name, password_hash=generate_password_hash(password), role='customer')
    g.db.add(user)
    g.db.commit()
    session.clear()
    session.update(uid=user.id, csrf=secrets.token_urlsafe(32))
    session.permanent = True
    return jsonify(user=user_json(user), csrf=session['csrf']), 201


@api.post('/api/auth/login')
def login():
    obj = data()
    email, password = email_value(obj), text_value(obj, 'password', 1, 128)
    key = request.remote_addr or 'local'
    with attempt_lock:
        current = time.monotonic()
        for old_key in list(attempts):
            attempts[old_key] = [t for t in attempts[old_key] if current - t < 60]
            if not attempts[old_key]:
                del attempts[old_key]
        bucket = attempts.setdefault(key, [])
        if len(bucket) >= 15:
            raise ApiError('尝试过于频繁，请一分钟后再试', 429)
        bucket.append(current)
    user = g.db.scalar(select(User).where(User.email == email))
    if not user or not check_password_hash(user.password_hash, password):
        raise ApiError('邮箱或密码不正确', 401)
    session.clear()
    session.update(uid=user.id, csrf=secrets.token_urlsafe(32))
    session.permanent = True
    return jsonify(user=user_json(user), csrf=session['csrf'])


@api.post('/api/auth/logout')
def logout():
    session.clear()
    session['csrf'] = secrets.token_urlsafe(32)
    return jsonify(ok=True, csrf=session['csrf'])


@api.get('/api/products')
def products():
    query = select(Product).where(Product.active.is_(True))
    q = request.args.get('q', '').strip()[:100]
    if q:
        query = query.where(Product.name.contains(q, autoescape=True) | Product.description.contains(q, autoescape=True))
    category = request.args.get('category', '')
    if category:
        query = query.where(Product.category == category)
    sort = request.args.get('sort', 'featured')
    query = query.order_by({'price_asc': Product.price_cents.asc(), 'price_desc': Product.price_cents.desc(), 'newest': Product.id.desc()}.get(sort, Product.id.asc()), Product.id.asc())
    return jsonify(products=[product_json(p) for p in g.db.scalars(query)])


@api.get('/api/products/<int:pid>')
def product(pid):
    p = g.db.get(Product, pid)
    if not p or not p.active:
        raise ApiError('商品已下架或不存在', 404)
    return jsonify(product=product_json(p))


@api.get('/api/cart')
@require_login()
def cart():
    rows = g.db.scalars(select(CartItem).where(CartItem.user_id == g.user.id).order_by(CartItem.id))
    items = [dict(product=product_json(i.product), quantity=i.quantity) for i in rows]
    return jsonify(items=items, total_cents=sum(i['product']['price_cents'] * i['quantity'] for i in items))


@api.put('/api/cart/<int:pid>')
@require_login()
def set_cart(pid):
    quantity = int_value(data(), 'quantity', 0, 99)
    lock_user()
    row = g.db.scalar(select(CartItem).where(CartItem.user_id == g.user.id, CartItem.product_id == pid))
    if quantity:
        p = g.db.get(Product, pid)
        if not p or not p.active:
            raise ApiError('该商品已下架或不存在', 404)
        if p.stock < quantity:
            raise ApiError(f'库存不足，当前剩余 {p.stock} 件', 409)
        if row:
            row.quantity = quantity
        else:
            g.db.add(CartItem(user_id=g.user.id, product_id=pid, quantity=quantity))
    elif row:
        g.db.delete(row)
    g.db.commit()
    return jsonify(ok=True)


@api.post('/api/orders')
@require_login()
def checkout():
    obj = data()
    request_key = text_value(obj, 'request_key', 16, 80)
    lock_user()
    existing = g.db.scalar(select(Order).where(Order.user_id == g.user.id, Order.request_key == request_key))
    if existing:
        return jsonify(order=order_json(existing))
    recipient = text_value(obj, 'recipient', 2, 40)
    phone = text_value(obj, 'phone', 6, 24)
    if not re.fullmatch(r'[+\d ()-]{6,24}', phone):
        raise ApiError('联系电话格式不正确')
    address, email = text_value(obj, 'address', 5, 300), email_value(obj)
    rows = list(g.db.scalars(select(CartItem).where(CartItem.user_id == g.user.id).order_by(CartItem.product_id)))
    if not rows:
        raise ApiError('购物车为空，请先挑选商品')
    total, items = 0, []
    for row in rows:
        p = g.db.scalar(select(Product).where(Product.id == row.product_id).with_for_update())
        changed = g.db.execute(update(Product).where(Product.id == p.id, Product.active.is_(True), Product.stock >= row.quantity).values(stock=Product.stock - row.quantity))
        if not changed.rowcount:
            g.db.rollback()
            raise ApiError(f'「{p.name}」库存不足或已下架，请更新购物车', 409)
        total += p.price_cents * row.quantity
        items.append(OrderItem(product_id=p.id, name=p.name, price_cents=p.price_cents, quantity=row.quantity, image=p.image))
    order = Order(number='PD' + datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S') + secrets.token_hex(3).upper(),
                  user_id=g.user.id, request_key=request_key, total_cents=total, recipient=recipient,
                  phone=phone, address=address, email=email, items=items)
    g.db.add(order)
    g.db.execute(delete(CartItem).where(CartItem.user_id == g.user.id))
    g.db.commit()
    return jsonify(order=order_json(order)), 201


@api.get('/api/orders')
@require_login()
def orders():
    rows = g.db.scalars(select(Order).where(Order.user_id == g.user.id).order_by(Order.id.desc()))
    return jsonify(orders=[order_json(o) for o in rows])


@api.get('/api/orders/<int:oid>')
@require_login()
def order_detail(oid):
    return jsonify(order=order_json(owned_order(oid)))


def transition(oid, source, target, values=None, admin=False):
    order = owned_order(oid, admin)
    if order.status == target:
        return order, False
    changed = g.db.execute(update(Order).where(Order.id == oid, Order.status == source).values(status=target, **(values or {})))
    if not changed.rowcount:
        raise ApiError('订单状态已变化，不能执行此操作', 409)
    g.db.refresh(order)
    return order, True


def finish_notice(order):
    g.db.commit()
    pending = list(g.db.scalars(select(Notification.id).where(Notification.order_id == order.id, Notification.status == 'pending')))
    g.db.commit()  # Release locks before filesystem / SMTP I/O.
    for nid in pending:
        deliver(current_app, nid)
    g.db.expire_all()
    return jsonify(order=order_json(g.db.get(Order, order.id)))


@api.post('/api/orders/<int:oid>/pay')
@require_login()
def pay(oid):
    if data().get('confirm_demo') is not True:
        raise ApiError('请确认本次为模拟支付')
    order, changed = transition(oid, 'pending', 'paid', {'paid_at': now()})
    if changed:
        enqueue(g.db, order, 'paid')
    return finish_notice(order)


@api.post('/api/orders/<int:oid>/cancel')
@require_login()
def cancel(oid):
    order, changed = transition(oid, 'pending', 'cancelled')
    if changed:
        for item in order.items:
            g.db.execute(update(Product).where(Product.id == item.product_id).values(stock=Product.stock + item.quantity))
    g.db.commit()
    return jsonify(order=order_json(order))


@api.post('/api/orders/<int:oid>/complete')
@require_login()
def complete(oid):
    order, _ = transition(oid, 'shipped', 'completed')
    g.db.commit()
    return jsonify(order=order_json(order))


@api.get('/api/admin/products')
@require_login(admin=True)
def admin_products():
    return jsonify(products=[product_json(p) for p in g.db.scalars(select(Product).order_by(Product.id.desc()))])


def edit_product(p, obj):
    p.name = text_value(obj, 'name', 2, 100)
    p.subtitle = text_value(obj, 'subtitle', 2, 160)
    p.description = text_value(obj, 'description', 5, 3000)
    p.category = text_value(obj, 'category', 2, 30)
    if p.category not in CATEGORIES:
        raise ApiError('请选择有效分类')
    try:
        price = Decimal(str(obj.get('price', '')))
        if not price.is_finite() or not Decimal('0.01') <= price <= Decimal('99999.99') or price.as_tuple().exponent < -2:
            raise InvalidOperation
        p.price_cents = int(price * 100)
    except (InvalidOperation, ValueError):
        raise ApiError('价格应为 0.01—99999.99，最多两位小数')
    p.stock = int_value(obj, 'stock', 0, 100000)
    p.image = text_value(obj, 'image', 1, 120)
    if p.image not in {f'/static/images/{x}.svg' for x in ('notebook', 'pen', 'mug', 'notes', 'tray', 'bag', 'bookmark', 'calendar', 'markers', 'pouch', 'planner', 'tape')}:
        raise ApiError('请选择内置商品插图')
    p.tag = text_value(obj, 'tag', 0, 20)
    if not isinstance(obj.get('active'), bool):
        raise ApiError('商品上架状态无效')
    p.active = obj['active']


@api.post('/api/admin/products')
@require_login(admin=True)
def create_product():
    p = Product()
    edit_product(p, data())
    g.db.add(p)
    g.db.commit()
    return jsonify(product=product_json(p)), 201


@api.put('/api/admin/products/<int:pid>')
@require_login(admin=True)
def update_product(pid):
    p = g.db.scalar(select(Product).where(Product.id == pid).with_for_update())
    if not p:
        raise ApiError('商品不存在', 404)
    edit_product(p, data())
    g.db.commit()
    return jsonify(product=product_json(p))


@api.delete('/api/admin/products/<int:pid>')
@require_login(admin=True)
def delete_product(pid):
    p = g.db.get(Product, pid)
    if not p:
        raise ApiError('商品不存在', 404)
    p.active = False  # Logical deletion preserves historical orders.
    g.db.commit()
    return jsonify(ok=True)


@api.get('/api/admin/orders')
@require_login(admin=True)
def admin_orders():
    return jsonify(orders=[order_json(o) for o in g.db.scalars(select(Order).order_by(Order.id.desc()))])


@api.post('/api/admin/orders/<int:oid>/ship')
@require_login(admin=True)
def ship(oid):
    tracking = text_value(data(), 'tracking', 5, 100)
    order, changed = transition(oid, 'paid', 'shipped', {'tracking': tracking, 'shipped_at': now()}, admin=True)
    if changed:
        enqueue(g.db, order, 'shipped')
    return finish_notice(order)


@api.post('/api/admin/notifications/<int:nid>/retry')
@require_login(admin=True)
def retry_mail(nid):
    notice = g.db.get(Notification, nid)
    if not notice:
        raise ApiError('通知不存在', 404)
    g.db.commit()
    deliver(current_app, nid)
    return jsonify(ok=True)


def statistics():
    try:
        today_cn = datetime.now(timezone(timedelta(hours=8))).date()
        end = date.fromisoformat(request.args.get('end', today_cn.isoformat()))
        start = date.fromisoformat(request.args.get('start', (end - timedelta(days=29)).isoformat()))
    except ValueError:
        raise ApiError('日期格式应为 YYYY-MM-DD')
    if start > end or (end - start).days > 366:
        raise ApiError('开始日期不能晚于结束日期，范围不能超过 367 天')
    # Sales recognized by actual payment time, displayed in Asia/Shanghai (+08:00).
    tz = timezone(timedelta(hours=8))
    start_utc = datetime.combine(start, datetime.min.time(), tz).astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    end_utc = datetime.combine(end + timedelta(days=1), datetime.min.time(), tz).astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    rows = list(g.db.scalars(select(Order).where(Order.paid_at >= start_utc, Order.paid_at < end_utc, Order.status.in_(['paid', 'shipped', 'completed']))))
    days, ranking = {}, {}
    for o in rows:
        day = datetime.strptime(o.paid_at, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).astimezone(tz).date().isoformat()
        days[day] = days.get(day, 0) + o.total_cents
        for item in o.items:
            r = ranking.setdefault(item.product_id, dict(name=item.name, quantity=0, revenue_cents=0))
            r['quantity'] += item.quantity
            r['revenue_cents'] += item.quantity * item.price_cents
    series = []
    for offset in range((end - start).days + 1):
        day = (start + timedelta(days=offset)).isoformat()
        series.append(dict(date=day, revenue_cents=days.get(day, 0)))
    return dict(start=start.isoformat(), end=end.isoformat(), revenue_cents=sum(o.total_cents for o in rows),
                order_count=len(rows), units=sum(r['quantity'] for r in ranking.values()),
                pending_shipment=g.db.scalar(select(func.count()).select_from(Order).where(Order.status == 'paid')),
                customers=g.db.scalar(select(func.count()).select_from(User).where(User.role == 'customer')),
                series=series, ranking=sorted(ranking.values(), key=lambda r: r['revenue_cents'], reverse=True))


@api.get('/api/admin/stats')
@require_login(admin=True)
def stats():
    return jsonify(statistics())


@api.get('/api/admin/stats.csv')
@require_login(admin=True)
def stats_csv():
    report = statistics()
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(['日期（北京时间）', '模拟已付款销售额（元）'])
    for item in report['series']:
        writer.writerow([item['date'], f"{item['revenue_cents'] / 100:.2f}"])
    writer.writerow([])
    writer.writerow(['商品', '售出件数', '模拟销售额（元）'])
    for item in report['ranking']:
        name = item['name']
        writer.writerow(["'" + name if name[:1] in '=+-@\t\r' else name, item['quantity'], f"{item['revenue_cents'] / 100:.2f}"])
    return Response('\ufeff' + stream.getvalue(), mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=sales.csv'})
