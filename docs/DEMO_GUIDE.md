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

只有在用户明确提供真实服务配置后，才设置 `LLM_MODE=llm`。未配置时界面会显示本地演示模式，不会把本地解析结果标记成真实 LLM 输出。

## 自动化验收

```powershell
cd frontend
npm install -D playwright
npx playwright install chromium
npx --yes --package @playwright/cli playwright-cli open http://127.0.0.1:5173
node ..\scripts\browser_smoke.mjs
```

截图位置为 `output/playwright/phase3-final.png` 和 `output/playwright/phase3-replay.png`。
