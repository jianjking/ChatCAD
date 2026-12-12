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

当前没有用户真实 API Key，真实豆包连接和自然语言生成 CAD 的网络验收保留给用户从图形弹窗完成。项目未在日志、截图、测试报告或仓库中保存任何真实密钥。
