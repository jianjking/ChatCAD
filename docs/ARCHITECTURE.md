# ChatCAD 架构

前端通过 REST 接口发送参数化模型 JSON，后端使用 Pydantic 做白名单校验，再由 `GeometryEngine` 递归解析对象依赖并调用 CadQuery/OpenCascade 构造 B-Rep 实体。实体经过 tessellate 离散为顶点和三角索引，前端用 Three.js BufferGeometry 渲染。`ModelStateStore` 负责当前模型、历史快照和对话上下文。

核心接口包括 `/api/health`、`/api/model/current`、`/api/model/trace`、`/api/model/build`、`/api/chat`、`/api/model/undo`、`/api/model/redo`、`/api/model/export`、`/api/examples` 和 `/api/model/mesh-experiment`。

`LLMClient` 只接收 OpenAI-compatible Chat Completions 的 JSON 规划结果。它负责模式判断、超时、网络错误、鉴权错误、限流、JSON 解析和有限重试。`commands.py` 将结构化 action 转换为最小模型修改，几何引擎成功后才提交状态。

模型的单位固定为毫米。局部原点约定为几何中心，圆柱轴为 Z 轴，坐标使用右手系。平移在局部实体生成后执行，旋转使用 OpenCascade 的轴角接口。
