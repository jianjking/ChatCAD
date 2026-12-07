# 测试报告

以下结果来自本地实际执行。后端单元测试 13 项通过，FastAPI TestClient 集成检查通过，前端生产构建通过。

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

实际命令：

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONPATH='backend'
backend\.venv\Scripts\python.exe -m pytest backend/tests -q
cd frontend
npm run build
```

FastAPI TestClient 另外验证了健康检查、通孔模型加载、四腿圆桌生成、直径 1200 mm 的多轮修改，以及 STEP/STL 导出文件读取。当前执行环境禁止进程监听本地 TCP 端口，因此未在本环境中通过浏览器访问运行中的 Vite/FastAPI 进程。

网格实验实际结果示例来自同一个 60×40×10 mm 通孔模型，五组线性/角度参数为 0.1/0.1、0.25/0.25、0.5/0.5、1/1、2/2。三角面数实际为 520、220、120、68、44，结果由 `/api/model/mesh-experiment` 生成并保存。
