# 纸间商店 Windows 桌面端

版本 1.0.3，Windows 10 / 11 x64。使用 Electron 45.1.0 与 Electron Forge 8.0.1，连接固定正式地址 <https://paper.xiaozecarlog.cn/>。启动和断网界面与商城采用同一版式和配色。

## 使用

- 推荐运行根目录 `桌面端发布/纸间商店_1.0.3_安装程序.exe`。安装后可从桌面及开始菜单的“纸间商店”打开。
- 免安装版需要完整解压 `桌面端发布/纸间商店_1.0.3_免安装版.zip`，然后运行其中的 `纸间商店/PaperDays.exe`。
- 用现有正式网站账户登录。浏览器与桌面端的登录会话分别保存，登录任意一端后不需要迁移购物车或订单。
- F5 / Ctrl+R 刷新或重新连接；Ctrl+W 关闭窗口。窗口位置和最大化状态会保存。
- 管理员统计页“导出 CSV 报表”会弹出原生保存对话框，可自行选择位置。
- 断网或服务器暂不可用时显示内置重连页；恢复网络后点击“重新连接”。证书验证失败时保持阻止连接。

程序需要联网使用。付款和邮件模式与正式网站一致：模拟付款、文件预览邮件。安装包不包含管理员凭据、服务端 `.env` 或数据库账号。本机原始管理员登录信息在项目 `instance/production-access.json` 中，不能放进安装包或公开仓库。

## 本机管理员自动登录

电脑所有者可为当前 Windows 用户启用自动登录。启动或断网重连时先检查现有会话，过期后通过 HTTPS 登录接口和 CSRF 校验恢复管理员登录。凭据使用 Electron `safeStorage` 的 Windows 加密保存在本机。网络故障、密码更改或解密失败时保留正常登录入口。

关闭纸间后，以当前 Windows 用户运行项目 `scripts/enable_paper_admin_login.ps1`，从本机私有 `instance/production-access.json` 读取现有账号，写入 `%APPDATA%\纸间商店\admin-login.enc` 并限制文件 ACL。需要指定配置目录时使用 `-ProfileDirectory`；Codex MSIX 虚拟目录安装应指定实际 profile 路径。关闭自动登录使用同一命令加 `-Disable`，加密文件会改名保留。脚本不会打印密码。

开启后，在当前窗口点击“退出”可退出本次会话，下次重新打开仍会按本机设置恢复管理员。`admin-login-status.json` 只保存结果状态和时间，不记录密码、Cookie 或 CSRF。

## Windows 集成

应用名为“纸间商店”，安装器内部标识 `PaperDays`，AppUserModelID 为 `com.squirrel.PaperDays.PaperDays`，独立于 CarLog。图标采用蓝色底（`#2563EB`）和居中的白色楷体“纸”字。`assets/paper.svg` 保存由本机楷体字形转换的矢量轮廓，构建和运行时都不依赖字体；再渲染为 16、24、32、48、64、128、256 像素 ICO，覆盖安装器、程序、启动器及窗口。

安装后的稳定入口是 `%LOCALAPPDATA%\PaperDays\PaperDays.exe`，版本目录为 `app-1.0.3`。启动时同步安装根目录 `app.ico`。安装记录包含安装器、程序、启动器图标及桌面和开始菜单快捷方式的验证结果。

普通账户安装无需配置数据库。登录 Cookie 与窗口记录保存在 Electron 的独立用户目录（通常 `%APPDATA%\纸间商店`）。退出登录会撤销当前桌面会话；不要将该目录打包给其他人。

若升级后桌面仍显示旧图标，现有快捷方式可能仍在使用固定 EXE 路径对应的图标缓存。项目提供 `../scripts/repair_paper_shortcut_icon.ps1 -InstallRoot 安装根目录`：先备份纸间的桌面和开始菜单快捷方式，再将图标设为按内容摘要命名的独立 ICO，保留启动目标、参数和 AppUserModelID，并只刷新对应条目。本机已完成此项修复，且通过资源管理器可见图标和实际快捷方式启动检查。

## 本地重建

需要 Node.js 24.22.1 或兼容的受支持版本，以及 pnpm 11.25.0。所有命令在 `desktop` 中运行：

```powershell
$env:ELECTRON_CACHE=Join-Path (Get-Location) '.cache\electron'
pnpm install --frozen-lockfile
# Electron 45 将运行时下载作为独立步骤
node node_modules/electron/install.js
pnpm run icons
pnpm run test
node scripts/test-runtime.mjs
node scripts/test-admin-runtime.mjs
pnpm run start
# 生成 Windows x64 程序和 Squirrel 安装包
pnpm run make
node scripts/verify-package.mjs
```

输出程序：`out/纸间商店-win32-x64/PaperDays.exe`。安装包：`out/make/squirrel.windows/x64/PaperDaysSetup.exe`。`scripts/verify-package.mjs 安装根目录` 可进一步校验安装后的图标资源。`pnpm-lock.yaml` 锁定全部依赖；运行包只包含 3 个所需的 Squirrel 运行依赖，不带构建工具。

## 验收与限制

已通过 8 项策略测试、7 项自动登录测试，以及真实 Electron 中的权限隔离、CSV 下载、断网重连和 Cookie 持久化验证。1.0.3 已在 Windows 实机启动，显示新版正式商城及管理员入口。安装器和免安装归档均有 SHA256 记录，免安装归档通过 CRC 和逐文件摘要校验。证据见 `../桌面端发布/验收记录.json`、`../docs/desktop/` 和 `../docs/ui-20261117/`。

安全配置遵循 [Electron 官方建议](https://www.electronjs.org/docs/latest/tutorial/security)：远程网页关闭 Node，启用上下文隔离和沙箱，拒绝硬件权限、非本站导航和任意新窗口；ICP 链接仅允许在默认浏览器打开工信部站点；本地重试 IPC 验证窗口、主框架与精确页面地址。包内关闭 RunAsNode、NODE_OPTIONS 与 Node 调试入口，启用 Cookie 加密和 ASAR 完整性保护。

安装包当前没有商业代码签名证书，签名状态为 `NotSigned`。此版本不自动下载桌面程序更新；云端页面更新会直接生效，Electron 与壳代码更新需要重新发布安装包。没有声称已通过第二台电脑或所有 Windows 版本兼容测试。
