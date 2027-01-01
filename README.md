# 每日外刊精读 v2 · 可核对云端全自动版

面向 **六级 / 考研** 学习者的自动化外刊精读库：采用 **「取证三件套 + 100% 逐字引文校验 + 45% 引用比例硬上限 + 全量 PWA 预缓存」** 四道硬闸门，彻底杜绝 Demo 假来源、改写例句和归档断档。

## 当前收录状态
- 已收录真实历史外刊：**32 期（第 12–46 期，当前缺 1–11、16、17、20 期，补齐后自动纳入）**
- 最新一期：**第 46 期《你一坚持，AI 就改口》（2026-12-31，媒体稿 · TechCrunch）**
- 下一期自动生成：**第 47 期（机构稿）**
- 在线阅读 / PWA 地址：https://hxy920912mm-bot.github.io/daily-english-press/

## 目录结构

```text
daily-english-press/
├── issues/                             # 权威期数源文件（32 期真实精读 HTML）
├── data/
│   ├── ledger.csv                      # 权威期号与稿源交替台账（唯一真源）
│   ├── YYYY-MM-DD.json                 # 每日取证记录（URL/HTTP 200/字节数/词数/占比）
│   └── YYYY-MM-DD-words.json           # 每日词表逐字例句备份
├── tools/
│   ├── build_site.py                   # 静态站组装器（首页/归档/hash sw.js/图标/site.json）
│   ├── verify_site.py                  # 发布前校验器（死链/预缓存/Demo 禁用/台账一致性）
│   └── check_index.py                  # 390 / 1280 双视口实测脚本
├── scripts/
│   ├── ledger.py                       # ledger.csv 读写助手
│   ├── fetcher.py                      # 第一关：RSS 直采 + HTTP 200 + 正文 ≥600 词取证
│   ├── schema.py                       # 第二/三关：逐字子串校验 + 引用占比 ≤45% 断言
│   ├── llm_generator.py                # 提示词 v2：强制绑定真实段落 + 最多 3 次自动修复
│   ├── build_issue.py                  # 精读页渲染器（对齐第 46 期结构与交互）
│   ├── verify_issue.py                 # 第四关：逐字命中打分卡 + DOM/离线/JS 语法校验
│   ├── import_legacy.py                # 本机历史第 1–14 期一键导入合并脚本
│   └── run_daily.py                    # 每日自动流水线主入口
└── site/                               # 静态部署输出目录（不手改，全由 build_site.py 生成）
```

## 本机常用命令

```bash
# 1. 重建静态站并校验全部期数与 PWA 预缓存
python tools/build_site.py --root . --out site
python tools/verify_site.py --site site --ledger data/ledger.csv

# 2. 补齐本机旧期（第 1–11、16、17、20 期）后一键并入
python scripts/import_legacy.py "C:\path\to\old\issues"

# 3. 本地测试 RSS 取证（看哪些站点返回 HTTP 200 且正文 ≥600 词）
python scripts/fetcher.py --test-rss --source-type institutional

# 4. 演练完整生成与校验（不修改 issues/、data/ 和 site/）
python scripts/run_daily.py --dry-run
```

## 硬门槛纪律
1. **抓不到绝不编造**：若当期源池没有 HTTP 200 且正文 ≥ 600 词的文章页，只生成 `issues/YYYY-MM-DD-今日未出稿说明.html` 并在首页显示「今日暂无」，不消耗期号。
2. **禁止域名首页与 Demo 假来源**：校验器拦截 `Demo Sample`、`示例文章` 和非文章页 URL。
3. **100% 逐字命中**：词表 16 条例句、每段 3 条语块、4 条长难句原句必须逐字出现在选中段落内；命中率不到 100% 或引用占比 > 45% 直接拒绝发布。
4. **全量 PWA 预缓存**：`sw.js` 的缓存名带 MD5 hash，条目数覆盖首页、清单、图标和全部期数。
