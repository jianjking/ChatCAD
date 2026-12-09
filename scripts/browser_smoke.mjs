import { createRequire } from 'node:module'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const frontendPlaywright = resolve(dirname(fileURLToPath(import.meta.url)), '../frontend/node_modules/playwright')
let chromium
try {
  ({ chromium } = require(frontendPlaywright))
} catch (error) {
  throw new Error(`找不到 Playwright。请先在 frontend 目录执行 npm install -D playwright。原始错误：${error.message}`)
}

const browser = await chromium.launch({ headless: true })
const page = await browser.newPage()
const errors = []
page.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
await page.goto(process.env.CHATCAD_URL || 'http://localhost:5173', { waitUntil: 'networkidle' })
await page.getByText('ChatCAD').waitFor()
await page.getByText('线框').click()
await page.getByText('正交').click()
await page.getByText('透视').click()
await page.getByPlaceholder('描述你想要创建或修改的模型...').fill('将桌面直径修改为1200毫米')
await page.getByRole('button', { name: '↑' }).click()
await page.getByText('VALID').waitFor()
if (errors.length) throw new Error(`浏览器控制台错误: ${errors.join('; ')}`)
console.log('browser smoke passed')
await browser.close()
