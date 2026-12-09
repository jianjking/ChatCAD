# ChatCAD

基于大语言模型的交互式参数化三维建模系统。当前版本包含真实 CadQuery/OpenCascade 几何、OpenAI-compatible 结构化 LLM 链路、FastAPI 接口与 Three.js 工作台。

## 已实现

- JSON 参数化 DSL，支持长方体、圆柱、球体、圆锥、平移、旋转、并集、差集、交集与拉伸
- CadQuery/OpenCascade 实体构建、有效性检查、包围盒、体积和三角网格离散化
- 60×40×10 mm 长方体中心直径 20 mm 通孔样例
- 四腿圆桌、多轮修改直径、腿数和中央支撑柱
- 通孔、盲孔、倒角、圆角、二维草图拉伸
- 四孔机械底板、圆角机械外壳、五孔法兰盘、L 形支架案例
- FastAPI 建模、对话、撤销、恢复、STEP/STL/JSON 导出接口
- 真实建模操作追踪、网格离散化五组精度实验与 CSV/JSON 结果
- Vue 3 + Three.js 深色 CAD 工作台，实体/线框、网格精度、参数编辑和相机操作

## 启动

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000

cd ..\frontend
npm install
npm run dev
```

浏览器访问 http://localhost:5173 。前端默认请求 http://127.0.0.1:8000。

## LLM 配置

默认 `LLM_MODE=auto`。没有完整配置时显示明确的本地演示模式。配置了任意一个真实 LLM 环境变量后，必须同时配置全部三项，否则接口返回配置错误，不会静默回退。

```powershell
$env:LLM_MODE='llm'
$env:LLM_BASE_URL='https://your-openai-compatible-host/v1'
$env:LLM_API_KEY='your-key'
$env:LLM_MODEL='your-model'
```

也可以复制 `backend/.env.example` 到本地环境管理工具中。真实 LLM 调用不会在没有用户提供配置时自动发生。

## 网格实验

前端右侧的“网格实验”按钮会针对同一个精确 CAD 模型执行 0.1、0.25、0.5、1、2 mm 五组离散化，并保存到 `backend/data/mesh_experiment_latest.json` 和 `.csv`。

## 浏览器验收

正常 Windows 环境中启动两个脚本后，可安装 Playwright 并运行：

```powershell
cd frontend
npm install -D playwright
npx playwright install chromium
node ..\scripts\browser_smoke.mjs
```

## 测试

```powershell
$env:OPENBLAS_NUM_THREADS='1'
cd ..
$env:PYTHONPATH='backend'
backend\.venv\Scripts\python.exe -m pytest backend/tests -q
cd frontend
npm run build
```

## 文档

- [架构说明](docs/ARCHITECTURE.md)
- [图形学原理](docs/GRAPHICS.md)
- [开发进度](docs/PROGRESS.md)
- [测试报告](docs/TEST_REPORT.md)
- [第三阶段验收表](docs/ACCEPTANCE.md)
- [已知限制](docs/KNOWN_LIMITATIONS.md)
- [演示指南](docs/DEMO_GUIDE.md)
