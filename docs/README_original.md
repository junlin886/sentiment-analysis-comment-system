# 智能文本情感分析评论系统

《智能软件综合项目实践》课程项目 · Web 端（B/S）· 全程本地离线运行

输入评论文本 → 情感判定（正面 / 中性 / 负面）→ 关键词提取 → 可视化图表 → 导出分析报告。

---

## 一、快速启动（Windows）

项目自带独立的 **Python 3.8.20** 环境，位于上级目录 `D:\智能软件项目综合实践\py38env`，
不污染系统里其他 Python。按顺序双击即可：

| 顺序 | 文件 | 作用 |
|---|---|---|
| 1 | `安装依赖.bat` | 按 `requirements.txt` 安装锁定版本（已装好，可跳过） |
| 2 | `初始化数据.bat` | 建表 + 灌入 35 条示例评论（分布在过去 7 天，趋势图有数据） |
| 3 | `启动.bat` | 启动服务，浏览器访问 **http://127.0.0.1:5000** |

默认账号：`admin` / `123456`（管理员，可用后台管理）；也可在登录页自行注册。
演示完按 `Ctrl+C` 或直接关窗口停止服务。

命令行等价操作（在 `项目源码` 目录下）：

```bat
..\py38env\python.exe init_db.py
..\py38env\python.exe app.py
```

> 若把 `py38env` 移走或删除，两个 .bat 会自动回退到系统 PATH 里的 `python`，
> 但请确认它是 3.8，否则新版依赖可能装不上。

## 二、技术栈（与报告第四章一致）

| 层 | 选型 |
|---|---|
| 形态 | Web（B/S），本机起服务、浏览器访问，不做移动端 |
| 后端 | Python 3.8.20 + Flask 3.0.0 + Jinja2 |
| 智能功能 | SnowNLP 0.12.3 + 自定义情感词典双通道融合（否定词 / 程度副词规则） |
| 关键词 | jieba 0.42.1 TF-IDF，Top-10 |
| 数据库 | SQLite 3（Python 内置 `sqlite3`） |
| 前端 | 原生 HTML/CSS/JS + Bootstrap 5.3.3 + ECharts 5.5.1，**全部在 `static/vendor/` 本地，不挂 CDN** |
| 导出 | CSV 明细、python-docx 1.1.2 Word 报告、离线 HTML 图表报告 |
| 数据处理 | pandas 2.0.3 / numpy 1.23.5 / openpyxl 3.1.5（Excel 导入） |
| 开发工具 | PyCharm / VS Code，启动 `python app.py` |

静态资源全部本地化，答辩现场**断网也能正常出图**。

## 三、界面与功能清单（对照指导书）

| # | 页面 | 路径 | 对应要求 |
|---|---|---|---|
| 1 | 登录 / 注册 | `/login` `/register` | 基础模块：登录注册 |
| 2 | 首页工作台 | `/` | 结果展示、系统状态 |
| 3 | 单条评论分析 | `/analyze` | 输入评论文本、情感判定、置信度、关键词 |
| 4 | 批量导入分析 | `/batch` | CSV/TXT/Excel 批量分析、进度、批次汇总 |
| 5 | 可视化看板 | `/dashboard` | 占比饼图、置信度分布、时间趋势、词云 |
| 6 | 历史记录与导出 | `/history` | 查询筛选、CSV / Word / HTML 报告导出 |
| 7 | 后台管理 | `/admin` | 简单后台管理：用户、词典、数据维护 |

共 **8 个页面 / 7 类功能模块**（≥4 个界面硬性要求）；智能功能为情感判定；持久化落到 6 张表。

## 四、目录结构

```
项目源码/
├── app.py                 Flask 主程序：全部路由与 API
├── config.py              路径与阈值配置
├── database.py            SQLite 访问层、密码哈希
├── schema.sql             6 张表 DDL + 索引
├── analyzer.py            情感分析引擎（双通道融合 + 关键词）
├── exporter.py            CSV / Word / HTML 导出
├── init_db.py             初始化与演示数据灌入
├── requirements.txt       Python 3.8 锁版本依赖
├── 启动.bat / 安装依赖.bat / 初始化数据.bat
├── data/sample_comments.csv   35 条示例评论
├── static/
│   ├── css/style.css     全局样式
│   ├── js/main.js        请求与提示工具
│   ├── js/charts.js      ECharts + 无依赖兜底图表
│   └── vendor/           Bootstrap / ECharts（本地）
├── templates/            8 个 Jinja2 页面
├── tests/                单元测试 + 端到端自检
├── instance/sentiment.db 运行时数据库（自动生成）
└── exports/              导出的报告文件
```

## 五、数据库表

| 表 | 内容 |
|---|---|
| `users` | 账号、密码哈希、角色、状态 |
| `comments` | 原始评论、来源、批次、时间 |
| `results` | 三分类、正向分、置信度、三分类概率、模型版本 |
| `keywords` | 每条结果的 Top-10 关键词及 TF-IDF 权重 |
| `reports` | 批次汇总（正/中/负计数、平均置信度、导出路径） |
| `sentiment_lexicon` | 后台可维护的自定义情感词（扩展表） |

## 六、主要接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/analyze` | 单条分析并落库 |
| POST | `/api/batch` | 批量分析（文件上传或 JSON 文本列表） |
| GET | `/api/stats` | 看板统计 JSON |
| GET | `/api/comments` | 历史明细（支持倾向/关键词筛选） |
| DELETE | `/api/comment/<id>` | 删除评论（管理员） |
| GET | `/api/export/csv` | 导出 CSV 明细 |
| GET | `/api/export/report?format=docx\|html` | 导出分析报告 |
| GET/POST | `/api/admin/users`、`/api/admin/lexicon` | 后台管理 |
| POST | `/api/admin/clear-data` | 清空分析数据 |
| GET | `/api/health` | 健康检查（自检用） |

## 七、Python 3.8 注意事项

3.8 已停止官方维护，新版库会拒绝安装，**不要执行 `pip install -U`**。
`requirements.txt` 已锁定上限版本：Flask 3.1+ / pandas 2.1+ / numpy 1.25+ /
python-docx 1.2.0 均要求 Python ≥3.9，装不上。
代码中避免使用 `match` 语句、`list[str]` 注解、`dict | dict`、`removeprefix()`。

第三方库全部做了**降级处理**：即使 jieba / SnowNLP / python-docx 缺失，
系统仍能用内置词典、词频统计和 HTML 报告正常运行。

## 八、自检与效果验收

**最省事**：双击 `一键自检.bat`，选 `1` 快速自检（只测算法，不动数据）或 `2` 完整自检（46 项接口）。也可命令行直接传参：`一键自检.bat 1`。

命令行等价操作：

```bat
..\py38env\python.exe tests\test_analyzer.py     :: 算法单元测试（11 项）
..\py38env\python.exe tests\e2e_check.py         :: 启动真实服务，逐接口验证（46 项）
```

`e2e_check.py` 会自动拉起 `app.py`、登录、跑完单条分析 / 批量导入 / 看板 /
导出 / 后台管理，并逐项打印 PASS / FAIL，结束后自动关闭服务。
⚠️ 它会**重置演示数据**（清空自行新增的评论），且要求 5000 端口空闲，跑前先关掉 `启动.bat` 窗口。

**手动验收**见 `验收清单.md`：浏览器逐页打勾清单、算法测试用例、断网 / 冷启动 / 换机演练、故障排查表，可直接作为报告第五章测试章节素材。

> 所有 `.bat` 均以 **GBK 编码 + CRLF 换行**保存（Windows 批处理要求），双击即可运行；如用编辑器修改，请保持这两个格式。

## 九、报告撰写对应位置

- 第三章 需求分析 → 界面清单、6 条功能对照
- 第四章 开发环境及部署 → 第二节技术栈表、启动命令
- 第五章 设计与实现 → `schema.sql`（表结构 / E-R）、`analyzer.py`（核心算法代码）、
  `app.py`（路由与模块划分）、各页面截图、`tests/` 测试用例
- 第六章 成果总结 → 看板截图与导出的分析报告

格式要求：正文不少于 15 页，宋体小四、固定行距 20 磅、段前段后 0、首行缩进 2 字符。
课程模板里混有车牌检测、垃圾分类小程序、单词词库的示例文字，写报告时须整段替换。
