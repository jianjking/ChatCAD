import { createRequire } from 'node:module'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const frontendPlaywright = resolve(dirname(fileURLToPath(import.meta.url)), '../frontend/node_modules/playwright')
let chromium
try {
  ({ chromium } = require(frontendPlaywright))
} catch (error) {
  throw new Error(`找不到 Playwright。请先在 frontend 目录执行 npm install --no-save --package-lock=false playwright。原始错误：${error.message}`)
}

const browser = await chromium.launch({ headless: true })
const page = await browser.newPage()
const errors = []
page.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
await page.goto(process.env.CHATCAD_URL || 'http://localhost:5173', { waitUntil: 'networkidle' })
await page.locator('.brand strong').waitFor()
await page.locator('.busy').waitFor({ state: 'hidden' })
if (await page.getByRole('dialog').isVisible()) await page.getByLabel('关闭模型设置').click()
await page.getByText('线框').click()
await page.getByText('正交').click()
await page.getByText('透视').click()
// Never submit a paid chat or replace the user's current project in a smoke test.
await page.getByText('VALID', { exact: false }).waitFor()
await page.getByRole('button', { name: '实体', exact: true }).click()
await page.getByRole('button', { name: '适配' }).click()
await page.getByRole('button', { name: '坐标轴' }).click()
if (errors.length) throw new Error(`浏览器控制台错误: ${errors.join('; ')}`)
console.log('browser smoke passed')
await browser.close()
