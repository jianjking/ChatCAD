# ChatCAD 第四阶段验收

验收范围是豆包 LLM 的可视化配置、安全持久化和真实调用链。官方接口核查日期为 2026-12-12。火山方舟 OpenAI 兼容文档确认使用 `https://ark.cn-beijing.volces.com/api/v3`，Chat Completions 路径为 `/chat/completions`，模型 ID 为 `doubao-seed-2-1-lite-260915`。

## 交付检查

| 验收项 | 状态 | 证据 |
|---|---|---|
| 浏览器可见的 AI 模型设置弹窗 | PASS | `frontend/src/App.vue`，首次未配置状态自动打开 |
| 右上角永久模型设置入口 | PASS | 顶部“模型设置”按钮 |
| 火山方舟、模型和 API Key 输入 | PASS | 弹窗只显示内置服务商和模型，密钥输入框默认密码模式 |
| 显示/隐藏、测试连接、保存并启用 | PASS | 前端按钮与 `/api/settings/test`、`/api/settings/save` |
| 更换密钥、删除密钥 | PASS | 前端操作与 `/api/settings/key` |
| 中文状态和错误信息 | PASS | 未配置、检测中、连接成功、连接失败、安全存储不可用 |
| Windows Credential Manager 持久化 | PASS | `keyring.backends.Windows.WinVaultKeyring`，禁止非 Windows 后端和明文降级 |
| 设置查询不返回密钥原文 | PASS | `backend/tests/test_settings.py` |
| 本地来源限制 | PASS | 外部 Origin 返回 403，合法 localhost/127.0.0.1 页面允许访问 |
| 重启后读取设置 | PASS | 后端每次解析运行设置时从 Credential Manager 读取 |
| 环境变量兼容和优先级 | PASS | Credential Manager 优先，完整旧环境变量作为兼容回退 |
| 真实 Chat Completions 请求 | PASS | LLM 客户端固定豆包地址和模型，结构化操作仍经白名单命令层 |
| 错误密钥提示 | PASS | 401/403 映射为中文鉴权失败提示 |
| 原有几何、事务、撤销和导出回归 | PASS | 现有测试全部通过 |

## 真实豆包连续建模复验

2026-12-13 使用已配置的火山方舟 `doubao-seed-2-1-lite-260915`。Playwright 在实际 FastAPI 与 Vite 上打开隔离的空白项目，依次从聊天框提交三个请求。每轮方舟均在第一次严格 Schema 请求返回 HTTP 200，后端日志与浏览器收到的 `llm_request.upstream_request_id` 一致。

| 步骤 | 真实返回与参数化模型 | 有效实体体积（mm³） | 方舟请求 ID |
|---|---|---:|---|
| A 「生成一个直径80毫米、高30毫米的圆柱体。」 | `replace_model` 创建 `cyl_1`，半径 40 mm，高度 30 mm | 150796.4474 | `02179716499558252938827275c7cd7c15e05fc8aec051fa8658b` |
| B 「在刚才的圆柱体中心开一个直径20毫米的贯穿孔。」 | `add_operation` 创建 `hole_1`，引用 `cyl_1`，通过布尔切除形成直径 20 mm 的贯穿孔 | 141371.6694 | `021797164999074ded15b18ef00df4e0e77cba3fd8c07b2ee70a2` |
| C 「将这个圆柱体的高度改为50毫米。」 | `update_parameters` 修改 `cyl_1.height`，输出仍为 `hole_1`，孔径和依赖保持原值 | 235619.4490 | `021797165002506b3a68ef439929160763250dd9c6a94f4a98608` |

从 B、C 各自下载的项目 JSON 用 OpenCascade 重建。两者均只有一个有效实体，上下端面各有两条边界环，存在内外两个圆柱面。在靠近上下端面和中截面的三个采样高度，轴心属于空腔，距轴 20 mm 的点位于材料内。数值体积符合 π × (40² − 10²) × 高度。

浏览器撤销回 B 的 30 mm 和 141371.6694 mm³，恢复到 C 的 50 mm 和 235619.4490 mm³。步骤回放显示圆柱和开孔两步的真实网格，STL 下载文件有 208 个三角面、10,484 字节。关闭浏览器并重启 FastAPI 后重新打开项目，仍为 C 的两个操作、50 mm 高度及相同体积。聊天欢迎语与顶部真实 LLM 模式一致。

运行中的请求日志记录服务商、模型、配置来源、尝试次数、HTTP 状态、方舟请求 ID 和通过校验的 action。日志和验收截图均无鉴权头及密钥。Mock 仅用于自动化模拟失败和重试。

## 浏览器截图

- 未配置弹窗：[phase4-unconfigured.png](../output/playwright/phase4-unconfigured.png)
- 配置成功状态：[phase4-configured.png](../output/playwright/phase4-configured.png)
- 连接失败状态：[phase4-connection-failed.png](../output/playwright/phase4-connection-failed.png)
- 真实豆包 A，30 mm 实心圆柱：[phase4-real-llm-a.png](../output/playwright/phase4-real-llm-a.png)
- 真实豆包 B，30 mm 贯穿孔圆柱：[phase4-real-llm-b.png](../output/playwright/phase4-real-llm-b.png)
- 真实豆包 C，50 mm 贯穿孔圆柱：[phase4-real-llm-cylinder-hole.png](../output/playwright/phase4-real-llm-cylinder-hole.png)

截图只包含界面状态，不包含 API Key 原文。
