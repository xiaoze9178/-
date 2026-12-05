# 纸间 PAPER & DAYS — 在线购物网站

《网络应用架构设计与开发》课程实验源码。以文具生活商店为主题，实现顾客购物、订单流转、销售管理和统计。原始任务说明保留在 `ex.html`。已完成源码、本地 MySQL 验收和正式云端部署；源码仓库上传及实验报告仍待处理。

| 项目 | 信息 |
| --- | --- |
| 学号 | 202430451954 |
| 姓名 | 曾秋泽 |
| 源码仓库地址 | https://github.com/xiaoze9178/paper-days |
| 在线部署地址 | https://paper.xiaozecarlog.cn |

本机工作目录现已配置 **MySQL 8.0.46，127.0.0.1:3306/paper_days**，已有 SQLite 商品和订单已迁移并保留原文件。连接凭据仅位于本机被忽略的 `.env`，详情见 [docs/MySQL配置说明.md](docs/MySQL配置说明.md)。

## Windows 桌面端

现已提供 **纸间商店 1.0.3** Windows x64 客户端，安装程序及免安装 ZIP 位于根目录 `桌面端发布/`。桌面“纸间商店”快捷方式可打开已安装的客户端。客户端连接正式站点，与网页版共用账户、商品、购物车和订单。使用客户端需要联网。支付采用模拟方式，邮件可以在订单内预览。

桌面源码、开发和重建步骤见 [desktop/README.md](desktop/README.md)。源码压缩包已包含桌面源码及锁定依赖清单，排除运行时、安装包、本机登录资料和服务端凭据。桌面壳没有自动升级功能，网站内容随云端更新，桌面运行时升级需发布新安装包。

## 一、快速运行（Windows）

1. 已在当前工程准备好 `.venv`。双击根目录的 **启动纸间商店.cmd**。
2. 保持命令行窗口打开，在浏览器访问 **http://127.0.0.1:5188/**。
3. 按 `Ctrl+C` 停止本地服务。

首次在另一台电脑运行需安装 **Python 3.11+（带 pip）** 并加入 PATH，启动脚本会创建项目内虚拟环境并安装锁定依赖。第一次安装需要联网。页面使用原生 HTML/CSS/JavaScript。商品示意照片和封面使用本地 WebP，图标和原商品插图保存在项目内。

手动准备与启动（在工程目录 PowerShell 中）：

```powershell
python -m venv --without-pip .venv
python -m pip --python .venv\Scripts\python.exe install -r requirements.lock.txt
.\.venv\Scripts\python.exe run.py
```

若 5188 被占用，可以在 `.env` 中设置 `PORT=5189`，按实际端口访问。启动脚本上的提示为默认地址，`run.py` 会输出实际监听地址。不要用 `file://` 直接打开模板；前端需要后端 API。

## 二、本地演示账户

| 角色 | 邮箱 | 密码 |
| --- | --- | --- |
| 顾客 | `demo@paper.test` | `Demo123!` |
| 管理员 | `admin@paper.test` | `Admin123!` |

这些是公开的课程演示账户，不是个人账户或真实密钥。登录弹窗提供填入按钮；普通注册始终创建顾客，不能自行指定管理员权限。可自行注册新的测试邮箱。

本地默认首次启动自动创建 12 件商品与上述两个账户，不会每次重置订单和库存。浏览器验收留下的一笔 90 元模拟订单位于本机 `instance/` 中；源码压缩包不含运行数据库。**正式云端关闭了这两个默认账户及演示快捷登录，管理员使用本机 `instance/production-access.json` 中的独立随机密码。**

## 三、已实现功能

- 顾客注册、登录、注销；密码使用 Werkzeug scrypt 哈希，Cookie 会话支持过期。
- 商品分类、关键词查询、价格/上架时间排序、详情弹窗、库存展示。
- 服务器持久化购物车，增减数量、移除商品，重新登录仍然保留。
- 填写测试收货资料、提交订单、服务器计算金额、预留库存、购物车清空。
- **模拟支付**：用户明确确认后变为待发货；不连接真实支付网关，不收集银行卡信息，不产生真实扣款。
- 顾客查看状态、历史、物流、邮件内容；待付款可取消并回补库存；已发货可确认收货。
- 管理员添加、编辑、下架、重新上架商品；逻辑删除保留历史订单快照。
- 管理员查看所有订单、填写物流、发货；不允许给未付款订单发货。
- 付款、发货生成邮件通知；默认生成本地 `.eml` 文件，并在订单内提供内容预览。可配置 SMTP；失败记录保留，管理员可重试。
- 按日期统计模拟已付款销售额、订单数、售出件数、趋势和商品排行；展示全部待发货订单和顾客数；导出带 UTF-8 BOM 的 CSV。
- 移动端响应式页面、语义化表单、键盘焦点、空状态、错误提示与重复提交保护。

订单流程：

```text
待付款 ──模拟付款──> 待发货 ──管理员发货──> 待收货 ──确认收货──> 已完成
  └────取消────> 已取消（释放预留库存）
```

库存会在提交订单时预留。未付款订单当前需手动取消，不含自动超时取消或退款流程；原任务未要求这些扩展功能。后端状态变更使用条件更新，重复付款、发货、取消不会重复扣库存或重复创建通知。下单请求使用唯一请求键，服务器不采信浏览器金额。

## 四、数据库与配置

复制 `.env.example` 为 `.env` 后修改需要的项。实际配置与 `instance/` 已加入 `.gitignore`，不要上传到代码仓库。

此工作目录通过 `.env` 使用 **MySQL + PyMySQL**。未带本机配置的源码包解压后，默认 **SQLite** 存储于 `instance/shop.db`，可直接运行。MySQL 连接格式为：

```ini
DATABASE_URL=mysql+pymysql://用户名:经过URL编码的密码@127.0.0.1:3306/paper_days?charset=utf8mb4
```

先自行创建 `utf8mb4` 字符集数据库及专用账户，再配置并启动。程序自动建表；也提供从模型生成的 `docs/mysql-schema.sql` 供检查。切换连接地址不会自动迁移 SQLite 中的数据。**现已在本机 MySQL 8.0.46 完成迁移及 20 项集成测试，原商品、账户、订单、明细和通知逐行校验一致。** 正式库与测试库、账户分离，日常网站连接不使用 root。

新空库如不想生成演示账户/商品，可设置 `SEED_DEMO=0`，然后运行：

```powershell
.\.venv\Scripts\python.exe scripts\create_admin.py
```

按交互提示创建管理员。该脚本只创建新账户，不修改已有账户。关闭自动种子不会删除已有演示数据。

数据库关系与接口见 [docs/设计与接口.md](docs/设计与接口.md)。

## 五、邮件通知

默认：

```ini
MAIL_MODE=file
MAIL_FROM=shop@example.test
```

邮件写入 `instance/outbox/数字.eml`，可使用邮件软件打开；「我的订单 → 邮件通知」可直接预览。页面明确显示“本地邮件已生成”，不把本地文件伪装成已投递邮件。

要启用真实 SMTP，在 `.env` 中设置 `MAIL_MODE=smtp`、`MAIL_FROM`、`SMTP_HOST`、`SMTP_PORT`、`SMTP_SECURITY=starttls` 或 `ssl`、`SMTP_USER` 和 `SMTP_PASSWORD`。凭据只从环境读取。付款/发货事务先保存通知，再尝试投递；失败不会丢失订单，也不会阻塞库存状态。启动时恢复尚未开始的待投递通知；失败通知可在管理端重试。

本项目采用单个 Waitress 服务进程；多进程邮件队列、投递去重回执和崩溃中途恢复属于后续增强。SMTP 已实现并做模拟传输测试，**尚未用真实邮箱端到端投递**。

## 六、测试与打包

双击 **运行测试.cmd**，或执行：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --check static\app.js  # 可选，语法检查时才需要 Node
.\.venv\Scripts\python.exe scripts\export_schema.py
.\.venv\Scripts\python.exe scripts\package_source.py
```

默认集成测试在 `_work/test-随机ID/` 使用独立 SQLite 数据库，不会修改正在运行的商店。测试结束清理对应临时测试库。

双击 **运行MySQL测试.cmd**，或执行 `.\.venv\Scripts\python.exe scripts\verify_mysql.py`，可在已配置的独立 MySQL 测试库中运行同一套测试；不会清空正式库。

`纸间商城_源码.zip` 包含代码、静态素材、任务原件、文档和测试；排除 `.venv`、`.env`、数据库、邮件、会话密钥与临时输出。打包脚本会逐文件校验哈希并检查 ZIP CRC，输出 `源码包校验.json`。归档内包含 `source-manifest.json`。

本地验证结果及截图索引见 [docs/本地验收记录.md](docs/本地验收记录.md)。

## 七、主要源代码说明

| 文件/目录 | 作用 |
| --- | --- |
| `run.py` | 加载 `.env`、启动 Waitress 本地服务 |
| `shop/__init__.py` | 应用工厂、数据库连接、会话、CSRF 和错误处理 |
| `shop/models.py` | 用户、商品、购物车、订单、明细、通知模型 |
| `shop/api.py` | 顾客、管理员 API 与业务事务 |
| `shop/mail.py` | 事务通知记录、本地邮件和 SMTP 投递 |
| `shop/seed.py` | 首次运行的演示账户与商品 |
| `templates/index.html` | 网站 HTML 入口 |
| `static/app.js` | 前端路由、页面渲染、表单和 API 调用 |
| `static/style.css` | 桌面与移动端样式 |
| `static/images/` | 原创本地 SVG 商品插图、首页插图、标志 |
| `scripts/generate_art.py` | 复现 SVG 素材 |
| `scripts/setup_mysql.py` | 本机交互式建库、专用账户及 SQLite 迁移 |
| `scripts/ensure_mysql_service.py` | 启动时检查并启动配置的本机 MySQL 服务 |
| `scripts/verify_mysql.py` | 独立 MySQL 测试库验收与正式数据完整性复核 |
| `tests/test_shop.py` | 独立数据库集成测试 |

## 八、课程要求与后续事项

原任务中的购买、管理、统计主干和云端部署已落实。以下需要后续处理：确认教师是否接受模拟支付；真实 SMTP 账户配置与发送验证；上传可访问的 GitHub/Gitee 仓库；三个月持续运行与校园网实测；按课程模板完成报告、填写学号姓名及单独的教师测试账户。这些未完成事项没有计作已经完成。


## 云端临时演示（2026-10-29）

正式部署之前完成过隔离试跑：购买、模拟付款、发货、收货与统计正常，最多 2 个并发的 22 次有界请求全部成功，纸间进程观测峰值约 138MiB。当时 CarLog 的 15 张表逐表哈希保持一致。该次临时进程与测试数据库已撤下；这是历史演示记录，当前正式站点状态见下节。[云端演示记录](云端演示记录.md)。

可通过 .env 的 WAITRESS_THREADS、DB_POOL_SIZE、DB_MAX_OVERFLOW 设置工作线程和 MySQL 连接池；本地默认仍为 6、5、10，本次小内存演示使用 2、2、1。

## 正式部署（2026-10-29）

在线地址：**https://paper.xiaozecarlog.cn**。应用、MySQL 数据库与账户使用独立配置，HTTPS 接入现有 Caddy；运行任务与每日备份任务使用 Windows LOCAL SERVICE 账户，已验证手动重启及备份恢复。正式环境保留 12 件商品，关闭默认演示账户；公网端到端验收后已移除本轮生成的测试账户和订单，并返还相应库存。原有 CarLog 在部署前后 20 张表逐表哈希一致，健康检查正常。

管理员凭据仅保存在本机 `instance/production-access.json` 和服务器受限目录，未写进源码或此文档。付款仍为课程模拟，邮件仍为文件预览。部署配置、验收证据及维护命令见 [正式部署说明](docs/正式部署说明.md)。
