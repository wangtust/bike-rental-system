# 正式实验使用说明

项目使用 OceanBase Database 社区版容器 `bike-oceanbase-course`，映射到本机2883端口。正式库为 `bike_rental_course`，恢复实验使用同租户的独立库，数据库数据卷持久化。

## 启动与复现

从项目根目录执行：

```bash
sudo docker compose --env-file .env.oceanbase -f compose.experiments.yml up -d
sudo docker logs --tail 30 bike-oceanbase-course
# 确认 boot success，并通过 scripts/course_setup.py 验证 test 租户连接
bash scripts/run_course.sh
```

脚本会验证实际版本包含 OceanBase，数据库名须以 `_course` 结尾。`course_common.py` 默认明确加载 `.env.oceanbase`，不会无意回落到 SQLite。配置文件被 Git 忽略，权限为600。

`course_load.py` 首次生成六表各10万条数据；已有完整数据时跳过，部分生成时拒绝继续，须检查部分导入而非重复叠加。`course_integrity.py` 适合造数前的小数据，重复运行整个流程前应注意：大数据会增加导出恢复的耗时，原始报告应归档，以免覆盖首次计时。

## 输出与范围

| 文件 | 内容 |
| --- | --- |
| `results/course/environment.json` | 实际版本、主机、表结构和索引 |
| `results/course/crud.log` | 六表插入、更新、删除 |
| `results/course/business.json` | 实际OceanBase业务集成测试及异常分支 |
| `results/course/load.json` | 批量造数耗时及六表行数 |
| `results/course/queries.json` | SQL、逐次耗时、结果摘要、完整执行计划 |
| `results/course/concurrency.json` | 1/10/100客户端、无锁/加锁、各3轮；每次请求延迟和错误分类 |
| `results/course/integrity.json` | 原生恢复、逐字段校验、结构变更验证 |
| `results/course/tests.log` | 原有算法及SQLite接口自动化测试 |
| `results/course/algorithms.json` | 三种算法的具体案例结果 |
| `report/figures/` | 浏览器截图、真实日志排版图、对比图及E-R图 |
| `report/COURSE_REPORT.md` | 完整可编辑报告 |
| `report/*.docx` | Word报告 |

无锁实验只操作独立RACE临时数据，通过屏障固定危险交错；它不是线上接口，也不是自然冲突概率测试。数据库异常与业务冲突分开计数。恢复实验为同一OceanBase实例不同数据库之间的逻辑恢复，不是多机物理容灾。

## 页面截图与报告生成

```bash
backend/.venv/bin/python -m pip install -r scripts/requirements-report.txt
backend/.venv/bin/python -m playwright install chromium
backend/.venv/bin/python scripts/course_capture.py
backend/.venv/bin/python scripts/course_report.py
```

可创建 `report/student.json`：

```json
{"name":"姓名","student_id":"学号","course_number":21}
```

再生成报告。未填写时保留占位符，不虚构个人信息。算法截图由真实Xterm终端执行示例与测试程序后捕获；CRUD及并发日志排版图另行标明来源。补拍算法截图需要X11桌面及xterm、ImageMagick，执行 `backend/.venv/bin/python scripts/course_terminal_capture.py`。

## 应用运行

`.env.oceanbase` 保存 OceanBase 配置，启动脚本同步到应用使用的 `.env`。启动应用：

```bash
bash scripts/start_course.sh
```

前端为 http://localhost:3001，后端文档 http://localhost:8000/docs。修改连接配置后重启后端。`start_ob_local.sh` 使用3001端口。

停止正式数据库而保留数据：

```bash
sudo docker compose --env-file .env.oceanbase -f compose.experiments.yml stop
```

请勿删除数据卷。不要提交 `.env*`、含密码哈希的逻辑备份或整个虚拟环境。

## LaTeX模板与最终PDF

根据用户提供的 `/home/wangs/Desktop/latex_book/XJTU-Database-LaTeX` 模板，在 `report/latex/` 建立副本，原模板未改动。沿用其封面、字体回退、页边距、页眉页码与目录，正文组织为六章。
封面姓名和学号沿用模板，选课序号21沿用项目原记录。最终提交前请核对学院、年级、专业、班级、教师等模板信息。

```bash
backend/.venv/bin/python scripts/course_report.py
backend/.venv/bin/python scripts/course_latex.py
cd report/latex
make
```

PDF输出为 `report/latex/build/main.pdf`，同时在 `report/` 保留按要求命名的PDF副本。目录通过latexmk自动更新。当前系统缺少模板首选的商业中文字体，按模板机制使用Noto/开源楷体回退，原始模板没有被修改。

## 本次并发修复

实际观察到未保护连接服务器端 `@@autocommit=1`，尽管驱动请求默认关闭自动提交。`backend/app/db.py` 新增连接池checkout保护，修复后为0；`course_transaction.py`验证真实回滚。初始100并发失败复现保存在 `concurrency_failure.json`；`concurrency.json`是修复后的18轮完整结果。
