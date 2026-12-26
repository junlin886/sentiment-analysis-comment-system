# 智能文本情感分析评论系统

基于 **Python 3.8 + Flask + SQLite** 的 B/S 架构评论情感分析系统。输入评论文本 → 三分类情感判定（正面 / 中性 / 负面）→ 关键词提取 → 可视化看板 → 导出分析报告。所有依赖与静态资源均本地化，**断网可完整演示**。

## 核心亮点

- **双通道融合情感引擎**：SnowNLP 0.12.3 + 自定义情感词典按 `0.55 / 0.45` 加权融合，引入否定词、程度副词规则与词典原子化二次拆分；修复 jieba 复合词漏匹配与 SnowNLP 客观陈述误判，词典未命中时采用中性先验，依赖缺失时自动降级。
- **端到端 Web 功能**：8 个页面（登录注册、工作台、单条分析、批量导入、可视化看板、历史导出、后台管理），支持 CSV / TXT / Excel 批量事务写入。
- **关键词与可视化**：jieba TF-IDF Top-10 关键词；ECharts 占比饼图、置信度分布、日期趋势、词云 4 类图表。
- **多格式报告导出**：CSV 明细、`python-docx` Word 报告、离线 HTML 图表报告；SQLite 6 张表持久化，后台可维护情感词典。
- **质量验证**：算法单元测试 **11/11** 通过，真实服务接口端到端自检 **46/46** 通过，前端 JS 语法 **0 错误**。

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | Python 3.8.20、Flask 3.0.0、Jinja2 |
| 智能分析 | SnowNLP 0.12.3 + 自定义情感词典、jieba 0.42.1 (TF-IDF) |
| 数据库 | SQLite 3（6 张表：`users` / `comments` / `results` / `keywords` / `reports` / `sentiment_lexicon`） |
| 前端 | 原生 HTML/CSS/JS + Bootstrap 5.3.3 + ECharts 5.5.1（全部在 `static/vendor/` 本地） |
| 导出与数据处理 | python-docx 1.1.2、openpyxl 3.1.5、pandas 2.0.3、numpy 1.23.5 |

## 快速启动

需要 **Python 3.8**（依赖版本已锁定，请勿执行 `pip install -U`）：

```bash
pip install -r requirements.txt
python init_db.py          # 建表并灌入 35 条演示评论
python app.py              # 访问 http://127.0.0.1:5000
```

Windows 下也可直接双击 `安装依赖.bat` → `初始化数据.bat` → `启动.bat`。
演示账号：`admin` / `123456`（仅用于本地课程演示，勿用于生产环境），也可在登录页自行注册。

## 自检测试

```bash
python tests/test_analyzer.py    # 算法单元测试 11 项
python tests/e2e_check.py        # 启动真实服务跑 46 项接口自检
```

或双击 `一键自检.bat`（选 `1` 只测算法、选 `2` 完整自检）。注意 `e2e_check.py` 会重置演示数据并要求 5000 端口空闲。详细验收清单见 `验收清单.md`。

## 目录结构

```
├── app.py / config.py / database.py / schema.sql   Flask 主程序与数据层
├── analyzer.py                情感分析引擎（双通道融合 + 关键词）
├── exporter.py                CSV / Word / HTML 报告导出
├── init_db.py                 初始化与 35 条演示数据
├── requirements.txt           Python 3.8 锁版本依赖
├── data/sample_comments.csv   示例评论
├── static/ / templates/       前端页面与本地化静态资源
├── tests/                     单元测试与端到端自检
├── instance/sentiment.db      演示数据库
├── exports/                   已生成的示例导出报告
└── docs/                      课程原版 README
```
