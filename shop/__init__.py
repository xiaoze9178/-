"""Application factory and request-scoped database lifecycle."""
import os
import secrets
from datetime import timedelta
from pathlib import Path
from flask import Flask, g, jsonify, request, session
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from .models import Base, User
from .seed import seed


def create_app(test_config=None):
    root = Path(__file__).resolve().parent.parent
    instance = (test_config or {}).get('INSTANCE_PATH', str(root / 'instance'))
    app = Flask(__name__, static_folder=str(root / 'static'), template_folder=str(root / 'templates'), instance_path=instance)
    Path(instance).mkdir(parents=True, exist_ok=True)
    secret_file = Path(instance) / '.secret'
    if not secret_file.exists():
        try:
            with secret_file.open('x', encoding='ascii') as stream:
                stream.write(secrets.token_hex(32))
        except FileExistsError:
            pass
    app.config.update(
        SECRET_KEY=os.environ.get('SECRET_KEY') or secret_file.read_text(encoding='ascii').strip(),
        DATABASE_URL=os.environ.get('DATABASE_URL') or 'sqlite:///' + (Path(instance) / 'shop.db').as_posix(),
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE', '0') == '1',
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12), MAX_CONTENT_LENGTH=64 * 1024,
        MAIL_MODE=os.environ.get('MAIL_MODE', 'file'), MAIL_FROM=os.environ.get('MAIL_FROM', 'shop@example.test'),
        SEED_DEMO=os.environ.get('SEED_DEMO', '1') == '1', TESTING=False,
        DB_POOL_SIZE=int(os.environ.get('DB_POOL_SIZE', '5')),
        DB_MAX_OVERFLOW=int(os.environ.get('DB_MAX_OVERFLOW', '10')),
        SEED_PRODUCTS=None if 'SEED_PRODUCTS' not in os.environ else os.environ['SEED_PRODUCTS']=='1',
        SESSION_COOKIE_NAME=os.environ.get('COOKIE_NAME','session'),
        TRUST_PROXY=os.environ.get('TRUST_PROXY','0')=='1',
        TRUSTED_HOSTS=os.environ.get('TRUSTED_HOSTS','').split(',') if os.environ.get('TRUSTED_HOSTS') else None,
        ICP_NUMBER=os.environ.get('ICP_NUMBER',''),
    )
    if test_config:
        app.config.update(test_config)
    if app.config['TRUST_PROXY']:
        proxy=ProxyFix(app.wsgi_app,x_for=1,x_proto=1,x_host=0,x_port=0,x_prefix=0)
        original=app.wsgi_app
        def loopback_proxy(environ,start_response):
            handler=proxy if environ.get('REMOTE_ADDR') in ('127.0.0.1','::1') else original
            return handler(environ,start_response)
        app.wsgi_app=loopback_proxy
    if app.config['MAIL_MODE'] not in ('file', 'smtp'):
        raise ValueError('MAIL_MODE must be file or smtp')
    engine_options = dict(pool_pre_ping=True, hide_parameters=True)
    if make_url(app.config['DATABASE_URL']).get_backend_name() == 'mysql':
        # User row locks serialize a customer's mutations; READ COMMITTED makes
        # the following idempotency/cart reads observe the previous commit.
        engine_options['isolation_level'] = 'READ COMMITTED'
        engine_options.update(pool_size=app.config['DB_POOL_SIZE'],
                              max_overflow=app.config['DB_MAX_OVERFLOW'], pool_timeout=15)
    engine = create_engine(app.config['DATABASE_URL'], **engine_options)
    if engine.dialect.name == 'sqlite':
        @event.listens_for(engine, 'connect')
        def sqlite_connect(conn, _):
            conn.isolation_level = None
            conn.execute('PRAGMA foreign_keys=ON')
            conn.execute('PRAGMA busy_timeout=15000')
            conn.execute('PRAGMA journal_mode=WAL')

        @event.listens_for(engine, 'begin')
        def sqlite_begin(conn):
            # Serialize writers in local SQLite mode, including checkout/cancellation.
            conn.exec_driver_sql('BEGIN IMMEDIATE')
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    app.extensions.update(db_factory=factory, db_engine=engine)
    with factory() as db:
        seed(db, app.config['SEED_DEMO'], app.config['SEED_PRODUCTS'])
    from .api import api, ApiError
    app.register_blueprint(api)

    @app.before_request
    def before():
        if not request.path.startswith('/api/'):
            return
        g.db = factory()
        g.user = g.db.get(User, session['uid']) if session.get('uid') else None
        if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            token = request.headers.get('X-CSRF-Token', '')
            if not token or not secrets.compare_digest(token, session.get('csrf', '')):
                raise ApiError('页面会话已更新，请刷新后重试', 403)
            if request.method != 'DELETE' and not request.is_json:
                raise ApiError('请求必须使用 JSON', 415)

    @app.teardown_request
    def teardown(error):
        if hasattr(g, 'db'):
            g.db.close()

    @app.after_request
    def after(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Content-Security-Policy'] = "default-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        if request.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.errorhandler(ApiError)
    def api_error(error):
        return jsonify(error=error.message), error.code

    @app.errorhandler(IntegrityError)
    def integrity_error(error):
        g.db.rollback()
        return jsonify(error='记录已存在或发生并发修改，请刷新后重试'), 409

    @app.errorhandler(SQLAlchemyError)
    def db_error(error):
        if hasattr(g, 'db'):
            g.db.rollback()
        app.logger.exception('Database operation failed')
        return jsonify(error='数据库暂时不可用，请稍后重试'), 503

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error='请求无效或资源不存在'), error.code

    return app
