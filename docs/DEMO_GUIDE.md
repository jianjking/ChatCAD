# ChatCAD 演示步骤

## 启动

在两个 PowerShell 窗口执行：

```powershell
cd C:\Users\xiaob\Documents\Codex\2026-12-06\files-pasted-by-the-user-chatcad
.\scripts\start_backend.ps1
```

```powershell
cd C:\Users\xiaob\Documents\Codex\2026-12-06\files-pasted-by-the-user-chatcad
.\scripts\start_frontend.ps1
```

打开 http://127.0.0.1:5173。

## 推荐演示

1. 输入“生成一个直径1000毫米、高750毫米、桌面厚度30毫米的四腿圆桌”。
2. 输入“将桌面直径修改为1200毫米”，观察实体尺寸和右侧参数变化。
3. 输入“将桌子整体高度修改为800毫米”。
4. 输入“把四条桌腿改成一根中央支撑柱”。
5. 输入“在桌面中心添加一个直径50毫米的通孔”。
6. 点击撤销和恢复，确认真实模型尺寸和结构回退。
7. 点击“回放”，按上一步、播放、暂停和最终模型查看真实中间网格。
8. 点击“网格实验”，查看五组三角面数、网格耗时和 STL 大小。
9. 切换实体、线框、透视和正交视图。
10. 从导出菜单下载 STEP、STL 和 JSON。

## LLM 演示

1. 首次打开页面会自动出现“AI 模型设置”弹窗。
2. 确认服务商为“火山方舟”、模型为“Doubao-Seed-2.1-lite”。
3. 在 API Key 密码框粘贴密钥，点击“测试连接”，然后点击“保存并启用”。测试连接会消耗少量 Token。
4. 关闭弹窗后输入自然语言建模要求。顶部状态会显示“真实 LLM 模式”。
5. 右上角“模型设置”入口可以重新打开弹窗，执行更换或删除密钥。

密钥只经过浏览器提交给本机后端，并保存到当前 Windows 用户的 Credential Manager。不要把密钥写入项目文件、浏览器 localStorage 或聊天消息。未配置时仍可使用本地演示模式。

## 自动化验收

```powershell
cd frontend
npm install -D playwright
npx playwright install chromium
npx --yes --package @playwright/cli playwright-cli open http://127.0.0.1:5173
node ..\scripts\browser_smoke.mjs
```

截图位置为 `output/playwright/phase3-final.png`、`output/playwright/phase3-replay.png` 和第四阶段设置界面截图。
