# Ubuntu：IP + 端口部署

## 局域网服务器快速更新

本项目的局域网实例使用 `user@your-server-ip`，页面端口为 `8088`。在 Windows 项目根目录用 PowerShell 发布：

```powershell
.\deploy\publish.ps1 -Target all
.\deploy\publish.ps1 -Target frontend
.\deploy\publish.ps1 -Target backend
```

根据变更范围选择其中一条。修改接口、Compose 配置或跨前后端时用 `all`。源码从 `prototype`、`backend/app` 和 `deploy` 自动打包，新增模块放在相应源码目录即可纳入后续发布。服务器依赖仍需声明在前端锁文件或 `backend/requirements-lock.txt` 中。

脚本通过 SCP 上传，校验 SHA-256 后解压到 `~/elderly-care-agent/releases/<版本>`，复用 Docker 构建缓存。Compose 通过健康检查后更新 `~/elderly-care-agent/current`。服务的启动配置、模型环境变量和站点密码位于 `shared`，SQLite 保存在固定名称的 Compose 数据卷。发布包不包含这些文件。

```bash
cd ~/elderly-care-agent/current
sudo docker compose ps
sudo docker compose logs --tail=80 backend frontend
```

局域网页面的用户名为 `demo`。站点密码可由服务器账号从 `~/elderly-care-agent/shared/web-password` 读取。HTTP 页面可用于日常演示。需要在页面录入模型密钥时，在 Windows 打开 SSH 隧道并保持终端运行，然后访问 `http://127.0.0.1:18088/` 的「模型配置」。

```powershell
ssh -N -L 127.0.0.1:18088:your-server-ip:8088 user@your-server-ip
```

以下为传统的源码解压部署流程，供新服务器或手动维护使用。

默认访问 `http://服务器公网IP:8088`。本项目独立运行，不连接或修改现有Kafka、ES、Redis、MySQL、MinIO。

## 服务器判断

以下资源估算针对旧服务器。容器运行内存上限为后端 384 MiB、前端 96 MiB。镜像构建独立计量，前端默认 Node 堆上限为 1024 MiB，可用 `NODE_HEAP_MB` 调整。内存较紧的服务器可在另一台 Linux Docker 环境构建镜像后传入。

## 1. 上传并解压

将 `elderly-care-deploy.zip` 用SFTP等工具上传到服务器用户主目录。服务器执行：

```bash
mkdir -p ~/elderly-care-agent
python3 -m zipfile -e ~/elderly-care-deploy.zip ~/elderly-care-agent
cd ~/elderly-care-agent
```

压缩包是源代码部署包，不是已构建镜像。包内没有真实密钥、数据库、node_modules或Windows虚拟环境。

## 2. 首次创建服务器配置

以下复制步骤只在首次部署时执行，后续保留已有配置。

```bash
cp deploy/compose.env.example .env
cp backend/.env.example backend/.env
chmod 600 backend/.env
nano backend/.env
```

在服务器本地填写实际的 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`。使用之前已验证的模型配置即可。不要把密钥发到终端截图中。

根目录 `.env` 配置端口，默认8088。先检查占用：

```bash
sudo ss -ltnp 'sport = :8088'
```

若已有监听，修改根目录 `.env` 的 `APP_PORT` 为其他未占用端口。截图未列出所有主机监听，不能据截图断言8088空闲。

## 3. 创建访问密码

```bash
mkdir -p deploy/auth
sudo docker run --rm -it \
  -v "$PWD/deploy/auth:/auth" \
  httpd:2.4-alpine htpasswd -cB /auth/htpasswd demo
sudo chmod 644 deploy/auth/htpasswd
```

按提示输入两次专用演示密码，不会回显。网页登录用户名为 `demo`。此临时容器仅生成密码哈希，执行完就退出，不作为第三个服务运行。`-c` 会重建密码文件，所以不要对已有多用户文件重复使用。

当前使用HTTP：访问密码可阻止匿名调用，但不能加密网络传输。先在云安全组只允许你/老师的公网来源IP访问TCP 8088，避免向整个互联网开放这个可消耗模型额度的演示入口；长期使用应加HTTPS。若来源IP改变，需要更新允许范围。不要另行开放8000。

## 4. 启动

```bash
sudo sh deploy/update.sh all
```

首次需要下载基础镜像、npm包和Python包，耗时取决于服务器网络。脚本先构建两个镜像，再启动并等待健康检查。不会执行全局清理，也不会停止其他项目容器。

```bash
sudo docker compose ps
curl -u demo http://127.0.0.1:8088/api/v1/health
```

curl会提示输入访问密码。应得到 `status: ok`，配置正确时 `llm_configured: true`；它只确认已配置，不等同于真实模型接口验证。再从浏览器访问 `http://公网IP:8088`，运行一次规则场景，再运行LLM场景。若改了端口，命令也使用新端口。

## 5. 日常迭代

上传新代码覆盖对应文件，保留根目录 `.env`、`backend/.env`、`deploy/auth`。

```bash
# 只更新前端（包括Nginx配置）
sudo sh deploy/update.sh frontend

# 只更新后端
sudo sh deploy/update.sh backend

# 同时更新
sudo sh deploy/update.sh all
```

单服务更新命令适合已完成首次部署的环境。后端更新会短暂中断，恢复后原有演示保持暂停，点击继续或开始新一轮。不是零停机发布。

仅修改模型环境变量后，重新创建后端才能生效：

```bash
sudo docker compose up -d --no-deps --force-recreate backend
```

## 6. 记录和维护

- 数据保存在Compose命名卷 `care-data` 中，重建镜像或普通更新不会清空。
- 首次服务器部署使用空数据库，不自动迁移电脑上的历史演示。
- 后端固定单实例、单worker，不能直接扩副本。
- 页面和API均经Nginx密码验证；`/healthz`只返回静态健康标记。
- 代码和基础镜像当前是简单重建策略，尚未配置版本镜像回滚或自动CI/CD。
- 不执行 `docker compose down -v`，它会删除本项目数据卷；也不要为本项目执行全局Docker清理。

查看诊断信息：

```bash
sudo docker compose logs --tail=80 backend frontend
sudo docker stats --no-stream
sudo docker system df
```

端口不通时先确认服务器本地curl能否访问，再查云安全组。不要为排错停止其他项目服务或更改Docker套接字权限；当前用户使用sudo即可。

## 7. 备份SQLite（在线一致性备份）

```bash
mkdir -p deploy/backups
stamp=$(date +%Y%m%d-%H%M%S)
sudo docker compose exec -T backend python -c "import sqlite3; s=sqlite3.connect('/data/care.sqlite3'); d=sqlite3.connect('/tmp/care-backup.sqlite3'); s.backup(d); d.close(); s.close()"
sudo docker compose cp backend:/tmp/care-backup.sqlite3 "deploy/backups/care-$stamp.sqlite3"
```

使用SQLite备份接口，而不是直接复制正在使用的数据库文件。重大升级前保留备份；模型密钥配置和访问密码哈希另行保管。

## 8. Python依赖下载超时

如果构建出现 `files.pythonhosted.org` 的 `ReadTimeoutError`，表示构建时下载Python依赖超时，尚未进入后端启动阶段。

后端Dockerfile默认使用清华TUNA的HTTPS PyPI镜像，并设置120秒网络超时和5次连接重试。保留依赖锁定版本，不关闭TLS校验。重试参数不能保证所有中途下载失败都会自动恢复；失败后可重新构建。

更新 `deploy/backend.Dockerfile` 后，在服务器项目目录执行：

```bash
sudo sh deploy/update.sh all
```

如需切回官方源，可单独构建后启动（前端镜像须已构建）：

```bash
sudo docker compose build --build-arg PIP_INDEX_URL=https://pypi.org/simple backend
sudo docker compose up -d --wait --wait-timeout 120
```

这里使用Docker构建参数；只修改 `backend/.env` 不会改变镜像构建时的下载源。不要使用 `--no-cache` 强制重建已成功的步骤。镜像源说明：[TUNA PyPI使用帮助](https://mirrors.tuna.tsinghua.edu.cn/help/pypi/)。

## 验证边界

请在目标服务器检查构建、健康状态和应用闭环。局域网实例的更新方式见本页开头。

参考：[Compose服务配置](https://docs.docker.com/reference/compose-file/services/)、[Nginx代理配置](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)。
