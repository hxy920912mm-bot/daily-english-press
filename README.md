# 每日外刊精读 · 云端全自动版

面向 **六级 / 考研** 学习者的自动化外刊精读流水线：每天定时从官方 RSS 直采英文文章（**机构稿 / 媒体稿自动交替**），调用通用 OpenAI 兼容大模型只产出结构化 JSON，再由固定 Python 模板引擎渲染成 **100% 离线可用、自带词汇四步法彩色词树、Web Speech 跟读与 PWA 离线缓存**的单文件精读页，并自动推送上线。

## 项目结构

```text
daily-english-press/
├── .github/workflows/daily-press.yml   # GitHub Actions 定时生成工作流（每天北京时间 06:30）
├── config/sources.json                 # 机构稿与媒体稿官方 RSS 池
├── data/
│   ├── ledger.json                     # 台账（期号、上一期稿源类型、近 8 期避重词）
│   └── sample_issue.json               # 完整演示样板（无需 API Key 可直接构建）
├── scripts/
│   ├── schema.py                       # 严格 JSON 结构校验器
│   ├── svg_art.py                      # 确定性低多边形岛屿内联 SVG 生成器
│   ├── build_pwa_icons.py              # 纯 Python 生成 PWA PNG/SVG 图标
│   ├── fetcher.py                      # RSS 采集、robots.txt 尊重与正文提取
│   ├── llm_generator.py                # OpenAI 兼容接口调用 + 自动修复重试
│   ├── build_issue.py                  # 单文件精读页渲染 + 主页更新 + PWA sw.js 刷新
│   ├── verify_issue.py                 # DOM 计数 / 离线纯净度 / 响应式 CSS / JS 语法自检
│   ├── import_legacy.py                # 历史 issues/*.html 一键导入合并工具
│   └── run_daily.py                    # 主入口脚本
└── site/                               # 静态部署根目录（Cloudflare Pages / GitHub Pages）
    ├── index.html                      # 每日外刊精读主页（含搜索/分类筛选与学习进度）
    ├── 每日外刊精读主页.html            # 兼容旧期返回链接的重定向页
    ├── manifest.webmanifest            # PWA 配置
    ├── sw.js                           # Service Worker（自动递增缓存版本）
    ├── icons/                          # PWA 图标
    └── issues/                         # 每日单文件精读页
```

## 快速开始（本地体验）

```bash
pip install -r requirements.txt

# 1. 不需要 API Key，直接用样板生成完整第 1 期 + 主页 + PWA
python scripts/run_daily.py --demo

# 2. 执行全站 DOM / 离线 / 响应式 / JS 语法自检
python scripts/verify_issue.py --site

# 3. 本地测试 RSS 抓取（可选）
python scripts/fetcher.py --test-rss --source-type institutional
```

用浏览器直接打开 `site/index.html` 即可预览完整效果（PWA 离线缓存需在 `https://` 或 `localhost` 下激活）。

## 5 分钟云端部署（推荐：GitHub + Cloudflare Pages）

### 第一步：推送到 GitHub
在 GitHub 新建一个仓库（公开或私有均可，建议私有或按需公开），在本地执行：

```bash
git add .
git commit -m "init: daily english press cloud pipeline"
git branch -M main
git remote add origin https://github.com/<你的用户名>/daily-english-press.git
git push -u origin main
```

### 第二步：配置大模型 Secrets（通用 OpenAI 兼容接口）
进入 GitHub 仓库 → **Settings → Secrets and variables → Actions → New repository secret**，添加以下 3 项：

| Secret 名称 | DeepSeek 示例 | 豆包 / 火山方舟示例 | 通义千问示例 |
| --- | --- | --- | --- |
| `OPENAI_BASE_URL` | `https://api.deepseek.com/v1` | `https://ark.cn-beijing.volces.com/api/v3` | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| `OPENAI_MODEL` | `deepseek-chat` | 你的推理接入点 ID | `qwen-plus` |
| `OPENAI_API_KEY` | 你的 API Key | 你的 Ark API Key | 你的 DashScope Key |

> 同时在 **Settings → Actions → General → Workflow permissions** 中选择 **Read and write permissions**，以便 Actions 自动把每日生成的页面提交回仓库。

### 第三步：连接托管平台（二选一）

- **方案 A：Cloudflare Pages（推荐，免费原生 HTTPS，全球 CDN）**
  1. 登录 Cloudflare Dashboard → **Workers & Pages → Create → Pages → Connect to Git**，选择本仓库。
  2. 构建配置：Build command 留空，**Build output directory 填 `site`**。
  3. 点击部署即可获得 `https://xxx.pages.dev`（推荐绑定自己的域名，国内访问更稳）。之后每次 Actions 自动 `git push`，Cloudflare 会在几十秒内自动更新上线。

- **方案 B：GitHub Pages（全在 GitHub 内完成）**
  1. 进入仓库 **Settings → Pages → Source**，选 **GitHub Actions**。
  2. 进入 **Settings → Secrets and variables → Actions → Variables**，新增变量 `ENABLE_GH_PAGES` 值为 `true`。

### 第四步：手动试跑验证
进入 GitHub 仓库 **Actions → Daily English Press → Run workflow**：
- 先勾选 `demo_mode = true` 验证整条提交与上线链路；
- 再取消勾选试跑一次真实抓取与大模型生成。

手机浏览器打开站点地址 → 「添加到主屏幕」，即可当作原生离线 App 随时精读跟读。

## 接续旧期号或导入历史精读页

### 方式 1：只从指定期号接着往后跑（例如从第 35 期开始）
```bash
python scripts/run_daily.py --init-ledger --next-issue 35 --last-source-type 机构稿
```
（把 `data/ledger.json` 推送到 GitHub 后，下次自动运行就会生成第 35 期且自动切换为「媒体稿」。）

### 方式 2：把以前生成的 `issues/*.html` 全部导入合并
```bash
python scripts/import_legacy.py "C:\path\to\old\daily-english-press\issues"
```
脚本会自动拷贝历史页面、解析期号/标题/分类/来源、去重合并到 `data/ledger.json`，并重建 `site/index.html` 与 PWA 缓存。

## 自动化自检标准

`scripts/verify_issue.py --site` 每次构建都会强校验：
- DOM 结构：`section.block = 8`、`.jump a = 8`（第 4 项为 `#fsw`）、`.fw = 5`、`.wt = 5`、`.wt-b = 15`、`.wt-card.hi = 5`、`.fw-step.fw-quiz = 1`
- 严格离线：无外链图片、无 `@import` / 外部字体 / `miaoda` / `feishu` 地址
- 响应式与交互：含 `@media (max-width: 760px)` 单列词树规则、全部交互事件与 `node --check` 语法校验通过
