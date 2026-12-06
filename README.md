# ChatCAD

基于大语言模型的交互式参数化三维建模系统。当前版本优先完成真实 CadQuery/OpenCascade 几何、FastAPI 接口与 Three.js 工作台，默认使用明确标识的本地演示解析器。

## 已实现

- JSON 参数化 DSL，支持长方体、圆柱、球体、圆锥、平移、旋转、并集、差集、交集与拉伸
- CadQuery/OpenCascade 实体构建、有效性检查、包围盒、体积和三角网格离散化
- 60×40×10 mm 长方体中心直径 20 mm 通孔样例
- 四腿圆桌、多轮修改直径、腿数和中央支撑柱
- FastAPI 建模、对话、撤销、恢复、STEP/STL/JSON 导出接口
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

## 测试

```powershell
$env:OPENBLAS_NUM_THREADS='1'
python -m pytest backend/tests -q
cd frontend
npm run build
```

## 文档

- [架构说明](docs/ARCHITECTURE.md)
- [图形学原理](docs/GRAPHICS.md)
- [开发进度](docs/PROGRESS.md)
- [测试报告](docs/TEST_REPORT.md)
