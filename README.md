# AI错题训练 · ExamTutor（家庭数学错题集）

> **致谢**：本项目基于 [Winner-Nick/exam-tutor](https://github.com/Winner-Nick/exam-tutor)（原名「错题小方」，作者 pengshen）改造而来。感谢原作者搭建了完整的 FastAPI + React 架构、AI 识别/讲解管线、角色权限与部署方案。本仓库在其基础上重新聚焦为家庭场景的数学错题训练工具，并重写了核心业务链路。原仓库未声明开源许可证，使用或再分发前请先确认原作者的授权要求。

## 一、项目面向对象

- **家庭内部使用**：为单个孩子维护一份长期错题集，家长与孩子共用同一套服务。
- **中小学数学**：聚焦数学学科，按数学思想/模型归纳知识点（例如所有排队间隔、位置、两人之间人数问题统一归为「排队问题」）。
- **AI 错题集与训练**：以错题为主线，AI 负责归纳知识点、生成讲解与「举一反三」、按知识点编排每日强化和考前综合突击。
- **多端可用**：响应式网页 + PWA + Android APK（Capacitor 套壳），可部署在家庭电脑或云服务器上，通过 HTTPS 随时随地访问。
- **数据自持**：所有账号、错题、讲解、训练记录均保存在本地 SQLite 中；只有调用 AI 时才把题目/照片发送给 DeepSeek。

## 二、主要功能

- 📌 **错题录入**：支持拍照识别（照片识别后不保存）和手动录入；可填写题干、题型、选项、孩子作答、正确答案、题目配图描述，并预览 AI 生成的 SVG 配图。
- 🧠 **知识点词典**：AI 根据题干与答案自动归纳标准知识点，优先复用已有词典，确属新模型才新增；所有排队问题等按本质归为同一类。管理员可维护、合并、删除知识点。
- 📝 **错题复习**：搜索、按「全部/待复习」筛选，查看 AI 讲解、答案解析、易错点、记忆技巧，可「换一批」重新生成举一反三、针对错题提问，并查看复习记录；管理员修改错题知识点后 AI 会自动按新知识点重新生成讲解，管理员/家长也可点击「重新生成讲解」手动触发；支持在图形空格中直接填写并自动检查。
- 🎯 **今日错题强化**：每天自动选最多 5 个待复习知识点生成 10 道题，固定配比为 **5 道选择题 + 3 道填空题 + 2 道可交互图形填空题**。知识点按 `待复习错题数 ×（到期 ? 2 : 1）` 加权，到期优先。提交后判卷并更新知识点到期间隔（1 / 3 / 7 / 16 / 30 天）；做错的题自动进入错题库（同知识点标准化题干相同会合并计数）。每天一套，可中途离开、一次提交、不可重做；管理员可隐藏入口重新生成。
- 🏁 **综合错题突击**：考前模拟，覆盖全部待复习知识点，每个知识点 1 道选择题。只判卷展示结果，不写入错题库、不更新到期、不保留历史；同一时间仅一套，支持草稿续做，需提交后才能开启下一套，不允许放弃重开。
- ✏️ **填空题**：题干中用 `___` 标出空格，学生在横线处直接填写；提交后逐空判分并显示正确答案，做错自动进入错题本。
- 🖊 **可交互图形填空**：适合在图形中填数/填空的题型。AI 生成带空位的 SVG，错题复习、今日强化和综合突击中都可以直接在图形空格里填写；错题复习点「检查答案」立即判分，训练题提交后逐空判分并显示正确答案，做错自动进入错题本。
- 🧩 **应用题素材库**：管理员或家长在「账号设置 → 应用题素材库」粘贴同一背景的例题文本（一次提交对应一个背景，可带答案），AI 提取「题材 → 品类 → 人物/地点/活动/道具 + 原始例题」背景卡，核对修改后入库；今日强化和错题讲解「举一反三」会按权重随机抽取背景。素材越新权重越高，旧素材随时间衰减；纯算术和图形题保持素题面，没有素材或背景不适合时生成普通应用题。
- 🖼 **按需配图**：带图题目记录配图描述，需要时由 AI 生成 SVG，展示在错题、讲解和训练题中。
- 🧑‍🎓 **孩子档案**：单孩子档案；家长可开通学生登录账号，管理员可重置密码。
- 🧭 **完整教程**：首次登录向导、页面导览、按角色区分的教程中心、FAQ。
- 💾 **运维友好**：SQLite WAL 数据库，支持热备份；提供 systemd 服务样例与 GitHub Actions 安卓 APK 构建校验（APK 私有分发）。

## 三、与原项目的比较

| 维度 | 原项目（错题小方） | 本项目（家庭错题训练改造版） |
|---|---|---|
| 定位 | 老师/家长视角的多学生试卷批改与错题管理 | 单孩子家庭数学 AI 错题集与强化训练 |
| 核心入口 | 上传整卷 → 识别题目 → 拍照批改 → 错题本 | 直接添加错题 → AI 归纳知识点 → 每日强化 / 综合突击 |
| 试卷与作答批改 | 支持 PDF/照片整卷上传、多学生共用试卷、自动判分 | **已移除**（无试卷库、无整卷批改、无历史试卷记录） |
| 知识点管理 | 题目自带知识点字段，可编辑 | AI 统一知识词典，按数学思想自动归纳；管理员可增删改合并 |
| 到期机制 | 以单道错题为单位，1/3/7/16/30 天复习 | 以**知识点**为单位，由今日强化结果驱动；手动复习不再影响到期 |
| AI 训练 | 错题讲解、举一反三、整卷答疑 | 讲解、举一反三、错题答疑；新增**每日 10 题强化**、**全知识点综合突击**与**可交互图形填空** |
| 素材库 | 无 | 管理员/家长粘贴同一背景例题 → AI 提取背景卡并核对入库；今日强化与举一反三按权重随机抽取，避免重复 |
| 配图 | 无 | 按需生成 SVG 配图 |
| 学习统计 | 独立统计页面 | 移除统计前端页面，仅保留首页简单计数供选题/展示使用 |
| 多学生 | 支持 | 只保留一个孩子档案，支持家长/学生账号 |
| 权限 | 老师/学生/管理员 | 管理员 / 家长（`user`）/ 学生，学生不可编辑删除，非管理员不可操作已掌握题，家长可维护素材库 |
| 数据迁移 | 原试卷/批改表 | 数据库迁移 v17 会保留并迁移已有单题错题、讲解、复习记录与聊天记录，删除旧试卷相关表 |

## 四、技术架构

```
React SPA (Vite + TS + Tailwind, PWA, Capacitor Android)
   │ cookie 会话(JWT) · 轮询生成状态
   ▼
FastAPI ── SQLite (WAL, 迁移版本 v17)
   │
   ├─ 错题 / 知识点词典 / 训练会话
   ├─ 讲解 worker：答案解析 + 举一反三 + SVG 配图
   └─ 训练生成器：并发调用 DeepSeek 生成选择题与 SVG
```

- 后端：`backend/app/`，核心模块 `store/knowledge.py`、`store/mistakes.py`、`store/training.py`、`training.py`、`knowledge.py`、`workers.py`、`figures.py`。
- 前端：`frontend/src/`，页面包括首页（今日强化 + 添加错题）、今日强化、错题复习、综合突击、孩子档案、使用教程、账号设置。
- 数据库迁移入口：`backend/app/db.py`（`PRAGMA user_version = 17`）。
- AI 模型：`deepseek-flash`（在 `backend/app/config.py` 固定，通过 OpenAI 兼容协议调用）。

## 五、使用方法（加入个人配置）

本仓库**不包含任何个人配置**（没有密钥、域名、服务器 IP、备案号、个人数据、APK 和安卓壳），克隆后按下面步骤注入你自己的配置即可使用。

### 1. 克隆与安装依赖

```bash
git clone https://github.com/Amazingmagic/exam-tutor.git
cd exam-tutor

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

cd frontend && npm install && cd ..
```

### 2. 配置后端 `.env`

```bash
cp .env.example .env
```

编辑 `.env`，至少填写：

| 变量 | 说明 |
|---|---|
| `DEEPSEEK_API_KEY` | 你的 DeepSeek（或 OpenAI 兼容中转）密钥 |
| `DEEPSEEK_BASE_URL` | 接口地址，官方为 `https://api.deepseek.com`，中转服务按其文档填写 |
| `JWT_SECRET` | 会话签名密钥，必填；生成：`python3 -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `COOKIE_SECURE` | 通过 HTTPS 访问时设为 `1`；本机 HTTP 调试设为 `0` |
| `ALLOW_OPEN_REGISTER` | 默认 `0`（邀请码注册）；个人测试可设 `1` |
| `EXAMTUTOR_HOST` / `EXAMTUTOR_PORT` | 默认 `0.0.0.0:8080` |
| `EXAMTUTOR_DATA_DIR` | 可选，数据目录，默认项目根 `data/` |
| `MATERIAL_*` | 可选，素材库抽取权重衰减参数，默认值见 `.env.example` |

模型固定为 `deepseek-flash`，如需更换需修改 `backend/app/config.py` 中的 `DEEPSEEK_MODEL` 并自行回归测试提示词与缓存逻辑。

### 3. 前端可选配置（备案号）

若部署在中国大陆服务器并完成 ICP 备案，可在 `frontend/.env` 中填写（或构建时通过环境变量传入）：

```bash
# frontend/.env
VITE_ICP_NUMBER=京ICP备xxxxxxxx号
```

留空则页面底部不显示备案号。修改后需重新构建前端。

### 4. 构建与启动

```bash
cd frontend && npm run build && cd ..
./run.sh
```

浏览器访问 `http://localhost:8080`。**第一个注册的账号自动成为管理员**；随后在「账号设置」中生成邀请码，供家长/学生注册。管理员忘记密码可在服务器运行：

```bash
.venv/bin/python -m backend.scripts.reset_password 用户名 新密码
```

### 5. 图形填空使用说明

图形填空题适合「在图中空格里填数/填空」的题型，数字端会生成可直接点击填写的 SVG 图形：

1. 在「添加错题 / 编辑错题」的「可交互图形填空」区域，先用「题目配图描述」说明图形结构、已知数和空位位置。
2. 在「各空答案」中按从左到右、从上到下的顺序每行填写一个答案，空的数量按图形实际需要填写；点「生成可交互图形」。
3. 生成后可在预览中直接试填；如果描述或答案有修改，需要重新生成后再保存。
4. 保存后进入错题本：复习时直接在图中填写，点「检查答案」自动判分并记录复习结果；「显示答案」可查看每个空的正确答案。
5. 今日强化固定生成 5 道选择题、3 道填空题、2 道图形填空题；综合突击会按知识点生成选择题、填空题或图形填空题。两类填空题提交后都逐空判分，做错自动进入错题本，图形填空题会保留可交互图形。

> 图形填空使用 AI 生成 SVG 和空格坐标，生成后请预览确认图形、空位位置和答案是否准确；图形描述和答案越具体，生成越贴合题意。画布默认 480×320，空位较多或图形横向较长时会自动加宽或缩小空格，窄屏支持横向滚动；题目普通配图会复用同一张可交互 SVG，避免布局不一致。

### 6. 应用题素材库使用说明（管理员/家长）

素材库不是必填项，但配置后今日强化和「举一反三」会在适合的题目中使用孩子熟悉的背景来包装应用题。

1. 以管理员或家长账号登录，进入「账号设置 → 应用题素材库」。
2. 一次粘贴围绕同一背景（同一部动画、游戏、运动或生活场景）的若干道例题，可以带答案；一次提交只对应一张背景卡。
3. 点击「AI 提取背景卡」，AI 会归纳题材、品类、人物、地点、活动/事件和可用道具元素；如果提示疑似混有多个背景，建议拆开分别入库。
4. 核对并修改提取出的词条和原始例题，点击「确认入库」。入库后可在列表中编辑或删除，删除素材不会影响已经生成的讲解。
5. 生效规则：
   - 今日强化出题和错题讲解的「举一反三」按现有权重随机抽取背景卡；素材越新权重越高，旧素材随时间衰减但保留基础权重（可用 `.env` 中 `MATERIAL_*` 参数调整）。
   - 同一套今日强化会尽量不重复使用同一张背景卡；举一反三每次生成或换一批时重新抽取。
   - 今日强化中纯算术题和图形题保持素题面；没有素材或背景不适合该知识点时，会退回普通题面。
   - 管理员和家长可以新增、编辑、删除素材；知识点词典仍仅管理员维护，学生只能使用生成结果。
   - 每个背景准备 3～5 道同题材例题即可，人物、地点、活动和道具写得越具体，生成的应用题越贴合孩子的兴趣。

### 7. 安卓 APK（可选，私有分发）

仓库的 GitHub Actions 工作流 `Android APK` 会在构建时动态生成 Capacitor 配置，**不把服务器地址写进仓库**。在你的 GitHub 仓库 `Settings → Secrets and variables → Actions → Variables` 添加：

| 变量/密钥 | 说明 |
|---|---|
| `APP_SERVER_URL` | 你的 HTTPS 服务地址，如 `https://your.domain` |
| `VITE_ICP_NUMBER` | 可选，备案号 |
| `ANDROID_DEBUG_KEYSTORE_BASE64`（Secret） | 固定安卓签名密钥（调试 keystore 的 Base64，别名 `androiddebugkey`、密码 `android`）。不配置时每次构建都会使用临时签名，后续版本可能无法覆盖安装 |
| `DEPLOY_SSH_HOST`（Secret） | 你的服务器地址，例如 `203.0.113.10` |
| `DEPLOY_SSH_USER`（Secret） | 服务器 SSH 用户，例如 `root` |
| `DEPLOY_SSH_KEY`（Secret） | 用于上传 APK 的 SSH 私钥内容 |
| `DEPLOY_SSH_KNOWN_HOSTS`（Secret） | 服务器 `known_hosts` 内容，用于严格校验服务器主机指纹 |

工作流在 `main` 推送或手动触发时构建并校验 APK；**推送匹配版本号的 `v*` 标签时**，除构建校验外还会通过 SSH 私密上传到服务器：

1. 修改 `frontend/package.json`（以及 `frontend/package-lock.json`）版本号，提交后创建同名带注释标签并推送，例如 `git tag -a v1.3.6 -m "更新说明" && git push origin v1.3.6`。
2. 工作流构建并校验 APK 的版本号与签名后，把 APK 上传到服务器 `data/releases/<tag>.apk`，并自动更新 `data/releases/releases.json` 清单。
3. 公开仓库不上传 Actions Artifacts，也不发布 GitHub Release，APK 不会出现在 GitHub 上。
4. 后端 `/api/releases` 读取服务器本地清单，**必须登录后才能访问**；返回的下载链接带有 6 小时有效的签名 token，供 App 内更新跳转系统浏览器下载。
5. 站内 `/download` 页面同样需要登录后才能打开。

如需手动发布，也可以把 APK 放到服务器 `data/releases/<tag>.apk` 并更新 `data/releases/releases.json`：

```json
[
  {
    "tag": "v1.3.6",
    "name": "AI错题训练 v1.3.6",
    "body": "更新说明",
    "published_at": "2026-12-31T05:55:34Z",
    "prerelease": false
  }
]
```

APP 内「下载更新」在原生端会交给系统浏览器下载，安装前请确认 APK 版本号确实高于当前版本；若旧包使用了不同的签名，首次需要先卸载旧版再安装新版，之后更新即可直接覆盖安装。

### 8. 服务器部署示例（systemd + HTTPS）

1. 将项目放到 `/opt/exam-tutor`，创建运行用户（如 `examtutor`），安装依赖并构建前端、配置 `.env`。
2. 复制服务文件并启用：

```bash
sudo cp deploy/exam-tutor.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now exam-tutor
```

> 请按实际路径、运行用户调整 `deploy/exam-tutor.service` 中的 `User`、`WorkingDirectory`、`ExecStart` 与 `ReadWritePaths`。

3. HTTPS 反向代理推荐 Caddy：

```caddy
your.domain {
    encode zstd gzip
    reverse_proxy 127.0.0.1:8080
}
```

对应 `.env` 中设置 `COOKIE_SECURE=1`。

4. 自动备份示例：每天凌晨 3:30 使用 SQLite 在线备份到 `/var/backups/exam-tutor/`，保留 14 天。可创建 `/usr/local/bin/examtutor-backup.sh`：

```sh
#!/bin/sh
set -e
mkdir -p /var/backups/exam-tutor
python3 - <<'PY'
import sqlite3, time
path = "/var/backups/exam-tutor/app-" + time.strftime("%Y%m%d-%H%M%S") + ".db"
src = sqlite3.connect("/opt/exam-tutor/data/app.db")
dst = sqlite3.connect(path)
src.backup(dst)
dst.close()
src.close()
PY
find /var/backups/exam-tutor -name "app-*.db" -mtime +14 -delete
```

并配合 systemd timer 定时执行（按需调整路径与保留天数）。

## 六、权限模型

| 操作 | 管理员 | 家长（`role='user'`） | 学生（`role='student'`） |
|---|---|---|---|
| 新增错题、参加训练/复习、问这道题 | ✅ | ✅ | ✅ |
| 编辑已有错题 | ✅ | ✅ | ❌ |
| 删除错题、标记/恢复已掌握 | ✅ | ❌ | ❌ |
| 维护知识点词典 | ✅ | ❌ | ❌ |
| 新增、编辑、删除应用题素材库 | ✅ | ✅ | ❌ |
| 隐藏入口「重新生成今日强化」 | ✅ | ❌ | ❌ |

非管理员不能对已掌握错题重新作答（前后端同时限制）。

## 七、测试

```bash
cd backend && ../.venv/bin/pytest -q tests && cd ..
cd frontend && npx vitest run && cd ..
```

> 前端 `RouteErrorBoundary.test.tsx` 在 Node 24 + jsdom 环境下有已知的 `AbortSignal` 兼容问题，与业务代码无关。

## 八、目录结构

```
backend/
  app/
    db.py              # SQLite 迁移 v17
    config.py          # 环境配置（不含个人密钥）
    knowledge.py       # AI 知识点归纳
    training.py        # 今日强化 / 综合突击生成与判卷
    workers.py         # 讲解与配图后台任务
    figures.py         # SVG 配图生成
    store/             # knowledge / mistakes / training / students / materials 等数据访问
    routers/           # auth / mistakes / knowledge / materials / training / students / chat 等
  tests/               # 后端测试
frontend/
  src/                 # React 页面、组件与 API 客户端（含 InteractiveDiagram 图形填空组件）
  .env.example         # 前端可选的备案号配置示例
deploy/
  exam-tutor.service   # systemd 服务样例
.github/workflows/     # CI 与 Android APK 构建
```

## 九、再次致谢

感谢 [Winner-Nick/exam-tutor](https://github.com/Winner-Nick/exam-tutor) 原作者 pengshen 的开源工作，本项目的 UI 风格、账户体系与工程脚手架均受益于原项目。若你在使用中发现问题，欢迎在本仓库提交 Issue。
