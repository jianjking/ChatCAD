# 测试报告

以下结果来自本地实际执行。后端单元测试 4 项通过，FastAPI TestClient 集成检查通过，前端生产构建通过。

| 用例 | 结果 | 说明 |
|---|---|---|
| 通孔体积、尺寸、有效性 | PASS | pytest 几何测试 |
| 圆桌直径修改 | PASS | 参数化重建后包围盒变化 |
| 非法对象引用 | PASS | 明确抛出 GeometryError |
| 前端生产构建 | PASS | `npm run build` |

实际命令：

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONPATH='backend'
backend\.venv\Scripts\python.exe -m pytest backend/tests -q
cd frontend
npm run build
```

FastAPI TestClient 另外验证了健康检查、通孔模型加载、四腿圆桌生成、直径 1200 mm 的多轮修改，以及 STEP/STL 导出文件读取。当前执行环境禁止进程监听本地 TCP 端口，因此未在本环境中通过浏览器访问运行中的 Vite/FastAPI 进程。
