# 图形学原理记录

ChatCAD 将 B-Rep 精确实体与 CSG 操作分开保存。基础体由参数直接定义，布尔操作通过依赖 ID 组合。OpenCascade 负责曲面、拓扑和布尔求交，项目自行实现 DSL 解析、依赖拓扑检查、参数约束、状态历史与网格统计。

曲面预览使用三角网格。CadQuery 的 tessellate 按线性容差生成顶点和三角索引，Three.js 通过顶点法向计算进行光照。相机使用透视投影，轨道控制器提供旋转、缩放和平移。包围盒尺寸来自精确实体的 BoundingBox，体积来自 OpenCascade 的 Volume。
