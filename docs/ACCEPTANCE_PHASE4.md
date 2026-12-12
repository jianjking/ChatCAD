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

## 尚需用户密钥的验收

当前工作区没有用户的真实 API Key，因此没有在测试环境发起付费的火山方舟请求，也没有把密钥写入聊天、文件或日志。`test_connection` 的 Mock 测试验证了真实 URL、模型、鉴权请求头和错误映射。用户可以直接在弹窗中粘贴自己的密钥完成连接测试，随后用“生成一个 1000 毫米四腿圆桌”验证真实自然语言建模。

## 浏览器截图

- 未配置弹窗：[phase4-unconfigured.png](../output/playwright/phase4-unconfigured.png)
- 配置成功状态：[phase4-configured.png](../output/playwright/phase4-configured.png)
- 连接失败状态：[phase4-connection-failed.png](../output/playwright/phase4-connection-failed.png)

截图只包含界面状态，不包含 API Key 原文。
