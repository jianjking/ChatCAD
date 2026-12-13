# ChatCAD

基于大语言模型的交互式参数化三维建模系统。当前版本包含真实 CadQuery/OpenCascade 几何、OpenAI-compatible 结构化 LLM 链路、FastAPI 接口与 Three.js 工作台。

![ChatCAD 实际工作台](delivery/screenshots/01-workbench.png)

**课程交付**　[材料索引](delivery/项目基本信息.md) · [使用说明](delivery/项目使用说明.md) · [技术说明](delivery/技术原理与实现说明.md) · [真实截图](delivery/screenshots/README.md) · [实验记录](delivery/测试与实验数据/说明.md)

## 已实现

- JSON 参数化 DSL，支持长方体、圆柱、球体、圆锥、平移、旋转、并集、差集、交集与拉伸
- CadQuery/OpenCascade 实体构建、有效性检查、包围盒、体积和三角网格离散化
- 60×40×10 mm 长方体中心直径 20 mm 通孔样例
- 四腿圆桌、多轮修改直径、腿数和中央支撑柱
- 通孔、盲孔、倒角、圆角、二维草图拉伸
- 九个内置案例，含六孔法兰盘、带孔 L 形支架、轴承座、阶梯轴、四腿圆桌、螺旋楼梯、布尔交集、四孔底板、圆角外壳
- FastAPI 建模、对话、撤销、恢复、STEP/STL/JSON 导出接口
- 真实建模操作追踪、网格离散化五组精度实验与 CSV/JSON 结果
- Vue 3 + Three.js 深色 CAD 工作台，实体/线框、网格精度、参数编辑和相机操作

## Windows 启动

首次使用准备 64 位 Python 3.11 和 Node.js 24。在项目根目录打开 PowerShell。

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Set-Location frontend
npm.cmd ci
Set-Location ..
```

以后双击根目录 **启动ChatCAD.bat**。入口检测并复用本机 8000 和 5173 服务，启动成功自动打开 [工作台](http://127.0.0.1:5173/)。首次未配置可关闭弹窗直接选内置案例。服务在后台运行，调试和停止方法见使用说明。

## LLM 配置

打开 http://localhost:5173 后，首次访问会自动显示“AI 模型设置”弹窗。粘贴火山方舟 API Key，点击“测试连接”确认网络和鉴权，再点击“保存并启用”。模型和接口地址已经内置为火山方舟 `Doubao-Seed-2.1-lite`、`doubao-seed-2-1-lite-260915` 和 `https://ark.cn-beijing.volces.com/api/v3`，普通用户无需填写。

保存操作通过本机 FastAPI 完成，API Key 保存在当前 Windows 用户的 Windows Credential Manager 中。前端设置查询只返回“已配置”和连接状态，不返回密钥原文。模型设置入口会一直显示在页面右上角，支持测试连接、更换和删除密钥。

项目仍兼容已有环境变量配置。只有在没有 Credential Manager 密钥时，才使用完整的 `LLM_BASE_URL`、`LLM_API_KEY` 和 `LLM_MODEL` 环境变量。默认 `LLM_MODE=auto`，图形界面保存的火山方舟密钥会自动启用真实 LLM，无需再设置 `LLM_MODE`。

## 网格实验

前端右侧的“网格实验”按钮会针对同一个精确 CAD 模型执行 0.1、0.25、0.5、1、2 五组线性与角度参数的离散化，并保存到 `backend/data/mesh_experiment_latest.json` 和 `.csv`。

## 浏览器验收

启动项目后可选装 Playwright 进行只读浏览器冒烟测试。该检查不会发送聊天消息。

```powershell
cd frontend
npm.cmd install --no-save --package-lock=false playwright
npx.cmd playwright install chromium
node ..\scripts\browser_smoke.mjs
```

## 测试

从仓库根目录运行。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONPATH='backend'
backend\.venv\Scripts\python.exe -m pytest backend/tests -q
cd frontend
npm.cmd run build
```

## 文档

- [架构说明](docs/ARCHITECTURE.md)
- [图形学原理](docs/GRAPHICS.md)
- [开发进度](docs/PROGRESS.md)
- [测试报告](docs/TEST_REPORT.md)
- [第三阶段验收表](docs/ACCEPTANCE.md)
- [已知限制](docs/KNOWN_LIMITATIONS.md)
- [演示指南](docs/DEMO_GUIDE.md)
