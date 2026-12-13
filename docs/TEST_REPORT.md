# 测试报告

以下结果来自本地实际执行。后端单元测试 14 项通过，FastAPI TestClient 集成检查通过，前端生产构建通过，浏览器端到端验收已在本地 TCP 服务上完成。

| 用例 | 结果 | 说明 |
|---|---|---|
| 通孔体积、尺寸、有效性 | PASS | pytest 几何测试 |
| 圆桌直径修改 | PASS | 参数化重建后包围盒变化 |
| 非法对象引用 | PASS | 明确抛出 GeometryError |
| 前端生产构建 | PASS | `npm run build` |
| 真实 LLM Mock、重试和网络异常 | PASS | `test_phase2.py` |
| 多轮圆桌六步状态序列 | PASS | 几何尺寸、ID、依赖和有效性断言 |
| 倒角、圆角、草图拉伸、盲孔 | PASS | `test_phase2.py` |
| 网格五组实验 | PASS | 真实 STL 大小和三角面数据 |
| 本地浏览器端到端 | PASS | Playwright 实际操作、网络和控制台检查 |

实际命令：

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONPATH='backend'
backend\.venv\Scripts\python.exe -m pytest backend/tests -q
cd frontend
npm run build
```

FastAPI TestClient 另外验证了健康检查、通孔模型加载、四腿圆桌生成、直径 1200 mm 的多轮修改，以及 STEP/STL 导出文件读取。随后使用本地 TCP 服务完成了 Vite、FastAPI 和 Playwright 浏览器验收。

网格实验实际结果示例来自同一个 60×40×10 mm 通孔模型，五组线性/角度参数为 0.1/0.1、0.25/0.25、0.5/0.5、1/1、2/2。三角面数实际为 520、220、120、68、44，结果由 `/api/model/mesh-experiment` 生成并保存。

浏览器验收实际启动命令如下：

```powershell
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
cd frontend
npm run dev -- --host 127.0.0.1
npx --yes --package @playwright/cli playwright-cli open http://127.0.0.1:5173
```

实际检查了页面加载、WebGL 上下文、API 请求、实体/线框、正交/透视、参数修改、撤销恢复、自然语言通孔模型、步骤回放、网格实验、STL 下载和浏览器控制台。截图保存在 `output/playwright/phase3-final.png` 和 `output/playwright/phase3-replay.png`。

依赖检查结果：`npm audit --omit=dev` 为 0 vulnerabilities。完整开发依赖审计仍报告 Vitest 5 之前的开发工具链漏洞，修复建议会跨越当前 Vitest 主版本，因此没有执行 `npm audit fix --force`，运行时依赖已经清洁。

## 第四阶段配置与安全测试

| 用例 | 结果 | 说明 |
|---|---|---|
| 未配置状态自动弹窗 | PASS | Playwright 真实浏览器加载后出现配置弹窗 |
| 设置查询不泄露密钥 | PASS | `test_settings.py` 断言响应不含密钥字段和原文 |
| 外部 Origin 被拒绝 | PASS | 配置接口对 `https://evil.example` 返回 403 |
| 测试连接调用火山方舟地址 | PASS | Mock 只替代网络响应，断言 URL、模型和 Bearer 请求头 |
| 错误 API Key 提示 | PASS | 401 映射为“鉴权失败，请检查 API Key 是否有效” |
| 保存、删除状态 | PASS | TestClient 验证保存后已配置、删除后未配置 |
| Windows Credential Manager | PASS | 当前 Windows 环境检测到 `WinVaultKeyring`，未配置时不创建明文文件 |
| 前端生产构建 | PASS | `npm run build` |
| 后端回归 | PASS | 18 项 pytest 全部通过 |

以上 18 项为第四阶段初次交付时的测试结果。实际使用后的修复与在线复验见下文。

## 第四阶段连续建模修复复验（2026-12-13）

旧提交 `562532d` 发给方舟的 Schema 在顶层只要求 `action`，同时允许 `operation` 与 `operations`，且未声明 `outputs`。旧客户端只检查 action 是否在白名单内，任何缺少 `operation` 的 `add_operation` 都能进入命令层并报错。原故障响应没有保留，因此无法确定当时豆包是否返回了 `operations` 数组。使用旧客户端对保存的 `cyl1` 实际重放，方舟返回的开孔指令带有 `operation.inputs=["cyl1"]`，但缺少 `outputs`。命令应用后，输出仍为 `cyl1`，因此即使接受了指令也不会显示孔。

旧提示词已发送包含 ID、类型、参数、依赖和输出的当前模型。旧 Schema 的 `updates.items` 列出了必填字段，却没有定义这些字段的 `properties` 和类型。使用旧客户端实际重放改高指令，方舟响应的更新项缺少有效的 `operation_id`，命令层复现空 ID 拒绝。旧代码还先把本轮用户消息写入历史，再构造提示词，使本轮文本重复，且失败的编辑意图留在后续上下文。

修复后的服务从同一套 Pydantic 指令模型生成方舟 JSON Schema，并在本地验证每种 action 的必填字段。按当前快照校验真实 ID、依赖和输出。缺字段、格式异常及引用无效会在预算内重新请求模型，失败时保留已提交模型和历史。启动欢迎语改为通用建模提示，本地解析的回复由本地模式发出。

| 检查 | 实际结果 |
|---|---|
| 后端全部 pytest | 26 项通过，含原有 18 项 |
| 协议 Mock 回归 | 验证非 JSON、缺少 `operation`、`updates` 字段不全、错误 ID、白名单、重试上限、Schema 拒绝后的 JSON 模式、多轮上下文和非法几何不提交 |
| 前端构建 | `npm run build` 成功，有 Vite 的包体积提示 |
| 前端 Vitest | 已运行 `npm test`，仓库没有 Vitest 测试文件 |
| 真实豆包与 Playwright | 从空白项目完成 A/B/C，并通过拓扑、精确体积、撤销、恢复、回放、STL 下载和重启后重开项目验证 |

三个实际方舟请求 ID、几何结果和截图链接见[第四阶段验收](ACCEPTANCE_PHASE4.md)。方舟支持的 Schema 关键字与输出格式见[结构化输出官方文档](https://docs.volcengine.com/docs/ark/structured-output-beta?lang=zh)。
