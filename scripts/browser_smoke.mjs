import { chromium } from 'playwright'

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
