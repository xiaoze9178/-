"""Transactional outbox: persist intent with the order, deliver after commit."""
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path
from sqlalchemy import update
from .models import Notification


def enqueue(db, order, kind):
    shipped = kind == 'shipped'
    subject = f'纸间｜订单 {order.number} ' + ('已发货' if shipped else '模拟付款成功')
    body = f'{order.recipient}，你好！\n\n订单编号：{order.number}\n金额：¥{order.total_cents / 100:.2f}\n'
    body += f'物流单号：{order.tracking}\n你的订单已经发货。' if shipped else '本次为课程实验模拟付款，没有产生真实扣款。我们会尽快安排发货。'
    body += '\n\n商品：\n' + '\n'.join(f'{i.name} × {i.quantity}' for i in order.items)
    body += '\n\n谢谢你，让好物陪伴日常。\n纸间 PAPER & DAYS'
    db.add(Notification(order_id=order.id, user_id=order.user_id, kind=kind,
                        recipient=order.email, subject=subject, body=body))


def deliver(app, notification_id):
    factory = app.extensions['db_factory']
    with factory() as db:
        # Claim once so simultaneous retry clicks cannot send the same mail twice.
        claimed = db.execute(update(Notification).where(Notification.id == notification_id,
                             Notification.status.in_(['pending', 'failed'])).values(status='sending'))
        db.commit()
        if not claimed.rowcount:
            return
        notice = db.get(Notification, notification_id)
        try:
            msg = EmailMessage(policy=SMTP)
            msg['From'] = app.config['MAIL_FROM']
            msg['To'] = notice.recipient
            msg['Subject'] = notice.subject
            msg['Message-ID'] = f'<paper-days-{notice.id}@paper.test>'
            msg.set_content(notice.body)
            if app.config['MAIL_MODE'] == 'file':
                target = Path(app.instance_path) / 'outbox'
                target.mkdir(parents=True, exist_ok=True)
                temp = target / f'{notice.id}.tmp'
                temp.write_bytes(msg.as_bytes())
                temp.replace(target / f'{notice.id}.eml')
                notice.status = 'file'
            else:
                host = os.environ.get('SMTP_HOST', '')
                if not host:
                    raise ValueError('SMTP_HOST is required')
                security = os.environ.get('SMTP_SECURITY', 'starttls')
                if security not in ('starttls', 'ssl'):
                    raise ValueError('SMTP_SECURITY must be starttls or ssl')
                port = int(os.environ.get('SMTP_PORT', '465' if security == 'ssl' else '587'))
                client = smtplib.SMTP_SSL(host, port, timeout=10, context=ssl.create_default_context()) if security == 'ssl' else smtplib.SMTP(host, port, timeout=10)
                with client:
                    if security == 'starttls':
                        client.starttls(context=ssl.create_default_context())
                    if os.environ.get('SMTP_USER'):
                        client.login(os.environ['SMTP_USER'], os.environ.get('SMTP_PASSWORD', ''))
                    client.send_message(msg)
                notice.status = 'sent'
            notice.error = ''
        except Exception:
            # Keep SMTP details/credentials out of customer-facing errors.
            app.logger.warning('Mail delivery failed for notification %s', notice.id)
            notice.status, notice.error = 'failed', '邮件投递失败，请检查 SMTP 配置后重试'
        db.commit()


def deliver_pending(app):
    from sqlalchemy import select
    with app.extensions['db_factory']() as db:
        ids = list(db.scalars(select(Notification.id).where(Notification.status == 'pending')))
    for notice_id in ids:
        deliver(app, notice_id)
