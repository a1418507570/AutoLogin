# AC Portal AutoLogin

校园网/企业网 AC Portal 自动登录工具，支持多用户管理。

## 功能

- 现代化深色主题界面
- 多用户账号保存与切换
- RC4 加密认证
- 登录后自动验证网络连通性
- Windows 可执行程序（无需 Python 环境）

## 下载

前往 [Releases](../../releases) 下载最新版本的 `ACPortalLogin.exe`。

## 配置

首次运行前，编辑 `config.json` 文件：

```json
{
  "login_url": "http://YOUR_PORTAL_IP/ac_portal/login.php",
  "referer_url": "http://YOUR_PORTAL_IP/ac_portal/default/pc.html",
  "test_url": "https://www.baidu.com"
}
```

将 `YOUR_PORTAL_IP` 替换为你的认证服务器 IP 地址。

## 本地开发

```bash
# 安装依赖
pip install -r requirements.txt

# 运行
python main.py

# 打包
pyinstaller --onefile --windowed --name "ACPortalLogin" main.py
```

## 构建

项目使用 GitHub Actions 自动构建 Windows 可执行文件：

1. 创建 tag: `git tag v1.0.0 && git push origin v1.0.0`
2. Actions 自动构建并发布到 Releases

## License

MIT
