# 本机 MySQL 配置与验收

配置日期：2026-10-28（北京时间）。

| 项目 | 当前值 |
| --- | --- |
| Windows 服务 | MySQL80 |
| MySQL 版本 | 8.0.46 |
| 服务器 | 127.0.0.1:3306 |
| 项目数据库 | paper_days |
| 字符集 / 排序规则 | utf8mb4 / utf8mb4_0900_ai_ci |
| 事务隔离 | READ COMMITTED |
| 配置文件 | 工程根目录 .env（不进入源码包） |
| 测试数据库 | paper_days_test_72315f6e |

本机已有 MySQL 8.4 服务启动失败，因此选用已安装且成功启动的 MySQL80。此次没有修改 8.4 服务配置或数据目录。

## 已完成的操作

1. 启动现有 MySQL80 服务。
2. 使用用户在本机窗口中输入的管理员凭据，新建 `paper_days` 和独立测试库。
3. 为正式库和测试库分别生成随机密码与专用账户，仅允许 `localhost` / `127.0.0.1` 登录；网站不使用 root 连接。
4. 正式账户仅获得项目数据库的 SELECT、INSERT、UPDATE、DELETE、CREATE、INDEX、REFERENCES 权限；测试账户另外允许在指定测试库中删除测试表。
5. 从 SQLite 一致性备份迁移所有现有记录，逐表按主键排序、逐行比较并计算哈希。
6. 写入本机 `.env`，把网站切换至 MySQL。
7. 在独立 MySQL 测试库中执行 20 项集成测试，全部通过；正式库记录哈希未变化。
8. 通过实际网站 `http://127.0.0.1:5188/api/health` 确认返回 `database:mysql`，商品接口返回 12 件上架商品。

## 保留的数据

| 表 | 迁移记录数 |
| --- | ---: |
| products | 13（含 1 件已下架验收样品） |
| users | 2 |
| cart_items | 0 |
| orders | 1 |
| order_items | 2 |
| notifications | 2 |

原始 `instance/shop.db` 保留；额外一致性备份为 `instance/shop-before-mysql-20261028-233410.db`。本地邮件文件和演示账户继续有效。切换之后新产生的数据写入 MySQL，不会自动同步回 SQLite。

## 以后怎样启动

继续双击 **启动纸间商店.cmd**。脚本读取 `.env` 中的 `MYSQL_SERVICE=MySQL80`：如果本机 MySQL 未监听，会请求 Windows 权限启动该服务；若已运行则直接启动网站。MySQL80 的系统开机启动设置未修改。

双击 **运行MySQL测试.cmd** 可重新执行 20 项测试。测试只重建 `instance/mysql-test.json` 指定且名称以 `paper_days_test_` 开头的本机测试库表，拒绝使用正式库。根目录 `MySQL验收结果.json` 是运行时结果文件，原始测试日志在 `_work/mysql-tests.txt`。

本机配置文件和凭据不进入源代码归档。另一台电脑解压源码后，可运行：

```powershell
.\.venv\Scripts\python.exe scripts\setup_mysql.py --service MySQL80 --port 3306
```

脚本先启动指定的现有服务，再在本机交互式读取管理员密码；只创建新库、新账户，不改动已有同名库或 root 密码。已有 `.env` 时会停止重复初始化。管理员密码仅用于当次内存连接；项目随机账户密码保存在被忽略的 `.env` 与 `instance/mysql-test.json` 中，不显示在日志、文档或源码压缩包中。

## 证据

- `MySQL配置结果.json`：版本、服务、端口、迁移行数和哈希。
- `MySQL验收结果.json`：20 项测试通过、隔离级别、正式库哈希保持一致、MySQL 健康状态。
- `_work/mysql-tests.txt`：逐项测试日志。

付款仍为课程实验模拟，邮件仍默认写入本地 `.eml`；本次数据库切换没有启用真实支付、真实邮箱发送或云部署。
