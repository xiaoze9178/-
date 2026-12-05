"""Explicit demo fixtures; no personal identity is assumed."""
from sqlalchemy import select
from werkzeug.security import generate_password_hash
from .models import Product, User

CATEGORIES = ['纸本手账', '书写工具', '桌面好物', '生活小物']
PRODUCTS = [
    ('山间来信 · 布面手账', '把灵感装进一本好本子', '纸本手账', 3900, 48, 'notebook', '人气好物', 'A5 布面精装，160 页米白书写纸。平摊装订让记录更从容，适合课堂笔记、旅行与日常规划。'),
    ('雾绿 · 按动中性笔', '细腻笔触，流畅落笔', '书写工具', 1200, 86, 'pen', '编辑精选', '0.5mm 黑色笔芯，轻盈磨砂笔杆。舒适握持，陪你写完每一次突然闪现的想法。'),
    ('留白 · 陶瓷马克杯', '给忙碌留一杯温柔', '生活小物', 5800, 32, 'mug', '', '350mL 陶瓷杯，温润哑光釉面。适合咖啡、热茶与工作间隙的小小停顿。'),
    ('格子日常 · 便签组合', '小事，也值得被记住', '纸本手账', 1800, 64, 'notes', '新品', '三色便签组合，每本 80 张。轻粘可移，方便标记阅读、列清单和留下暖心留言。'),
    ('原木 · 桌面收纳盘', '让每一件小物各就其位', '桌面好物', 4500, 26, 'tray', '', '榉木质感收纳盘，圆角打磨。用于收纳笔、回形针、钥匙等常用小物，保持桌面清爽。'),
    ('慢慢生活 · 帆布袋', '带着喜欢，轻装出门', '生活小物', 3500, 45, 'bag', '轻松出行', '自然色棉帆布，简约绿植印花。可容纳 A4 书本与日常用品，适合图书馆和周末散步。'),
    ('拾叶 · 金属书签', '为故事留下一个坐标', '纸本手账', 1600, 58, 'bookmark', '', '叶片造型金属书签，轻薄圆润。搭配流苏，轻轻标记每一段还没读完的故事。'),
    ('清晨 · 桌面小台历', '和每个新的一天见面', '桌面好物', 2800, 37, 'calendar', '新品', '可手写的万年历设计，支持自主填写月份。稳固支架和留白格线，方便安排每一天。'),
    ('彩色心情 · 荧光笔组', '给重点一点柔和的颜色', '书写工具', 2400, 52, 'markers', '', '四支低饱和配色荧光笔，双向笔头。适合笔记标注、手账装饰与阅读批注。'),
    ('云朵 · 拉链笔袋', '柔软收纳，随时随行', '桌面好物', 3200, 29, 'pouch', '', '柔软织物笔袋，宽口拉链设计。可收纳常用书写工具，轻便随身。'),
    ('一周一页 · 计划本', '把目标，拆成小小的一步', '纸本手账', 2200, 61, 'planner', '编辑精选', '无日期周计划本，共 52 周。任务、习惯与一周回顾分区，自由开始，不浪费空白页。'),
    ('松林 · 和纸胶带', '为日常拼贴一点自然', '生活小物', 1500, 73, 'tape', '', '两卷装和纸胶带，松林绿与暖杏色。可重复粘贴，适合手账装饰和礼物包装。'),
]


def seed(db, demo, seed_products=None):
    if demo:
        for email, name, role, password in [
            ('admin@paper.test', '商店管理员', 'admin', 'Admin123!'),
            ('demo@paper.test', '体验顾客', 'customer', 'Demo123!'),
        ]:
            if not db.scalar(select(User).where(User.email == email)):
                db.add(User(email=email, name=name, role=role, password_hash=generate_password_hash(password)))
    if (demo if seed_products is None else seed_products) and not db.scalar(select(Product.id).limit(1)):
        for name, subtitle, category, price, stock, image, tag, description in PRODUCTS:
            db.add(Product(name=name, subtitle=subtitle, category=category, price_cents=price,
                           stock=stock, image=f'/static/images/{image}.svg', tag=tag, description=description))
    db.commit()
