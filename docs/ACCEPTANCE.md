# ChatCAD 第三阶段独立验收

验收日期为 2026-12-08。所有 PASS 项都有对应的实际测试、接口返回、浏览器操作或导出文件证据。

| 项目 | 状态 | 证据 |
|---|---|---|
| 真实 LLM 自然语言生成模型 | PARTIAL | OpenAI-compatible 客户端、Mock 调用链和状态保护通过，当前没有用户 API 配置 |
| 真实 LLM 多轮修改 | PARTIAL | 结构化 action 和 Mock 多轮路径通过，真实服务未调用 |
| 参数化几何引擎 | PASS | 14 项 pytest，CadQuery/OpenCascade 实体构建 |
| 几何正确性 | PASS | 尺寸、体积、包围盒、有效性和失败边界断言 |
| 状态一致性 | PASS | 锁、事务式提交、失败保护、撤销恢复和重新加载测试 |
| 基础几何体 | PASS | box、cylinder、sphere、cone |
| 布尔运算 | PASS | union、subtract、intersect 及空交集失败路径 |
| 草图拉伸 | PASS | 闭合多边形、退化点、自相交检查和 Z 轴拉伸 |
| 倒角与圆角 | PASS | all、vertical、top、bottom 语义边选择 |
| 通孔与盲孔 | PASS | 深度、XY 包围盒完整性和体积变化 |
| 前端三维渲染 | PASS | 浏览器 WebGL 上下文、真实网格 API 响应和实景截图 |
| 参数编辑 | PASS | 浏览器修改半径后包围盒从 1000 mm 变为 1200 mm |
| 撤销恢复 | PASS | 浏览器和后端分别验证几何尺寸回退与恢复 |
| 建模步骤回放 | PASS | `/api/model/trace?include_mesh=true` 和前端回放控制 |
| 网格离散化实验 | PASS | 五组真实数据、CSV/JSON 和前端对比表 |
| STEP 导出 | PASS | 导出后 OpenCascade 重新读取 |
| STL 导出 | PASS | 浏览器下载和后端文件大小验证 |
| JSON 保存及加载 | PASS | 状态文件持久化与重新加载断言 |
| 错误处理 | PASS | 非法参数、依赖、循环、自相交和越界孔 |
| 浏览器端到端运行 | PASS | FastAPI、Vite、Playwright 实际运行 |
| 项目启动说明 | PASS | README、启动脚本和浏览器脚本 |

真实 LLM 和正式课程网络环境下的 API 费用调用仍需要用户显式提供配置和授权。

真实浏览器截图

- [最终模型与通孔底板](../output/playwright/phase3-final.png)
- [步骤回放界面](../output/playwright/phase3-replay.png)
