# ChatCAD 架构

前端通过 REST 接口发送参数化模型 JSON，后端使用 Pydantic 做白名单校验，再由 `GeometryEngine` 递归解析对象依赖并调用 CadQuery/OpenCascade 构造 B-Rep 实体。实体经过 tessellate 离散为顶点和三角索引，前端用 Three.js BufferGeometry 渲染。

核心接口包括 `/api/health`、`/api/model/current`、`/api/model/build`、`/api/chat`、`/api/model/undo`、`/api/model/redo` 和 `/api/model/export`。

模型的单位固定为毫米。局部原点约定为几何中心，圆柱轴为 Z 轴，坐标使用右手系。平移在局部实体生成后执行，旋转使用 OpenCascade 的轴角接口。
