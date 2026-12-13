<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'

type Operation = { id: string; type: string; parameters: Record<string, any>; inputs: string[] }
type Model = { schema_version: number; units: string; operations: Operation[]; outputs: string[]; name: string; metadata: Record<string, any> }
type BuildResult = { vertices: number[]; indices: number[]; vertex_count: number; triangle_count: number; bounds: {x:number;y:number;z:number}; volume:number; valid:boolean; model:Model; mode:string; trace?: any[]; assistant_message?:string }

const API = 'http://127.0.0.1:8000/api'
const canvas = ref<HTMLCanvasElement>()
const viewport = ref<HTMLDivElement>()
const result = ref<BuildResult | null>(null)
const model = ref<Model | null>(null)
const message = ref('')
const messages = ref([{ role: 'assistant', text: '欢迎使用 ChatCAD。请输入自然语言建模要求。' }])
const loading = ref(false)
const error = ref('')
const displayMode = ref<'solid' | 'wire'>('solid')
const projection = ref<'perspective' | 'orthographic'>('perspective')
const tolerance = ref(0.5)
const experimentRows = ref<any[]>([])
const replayTrace = ref<any[]>([])
const replayIndex = ref(-1)
const replayMode = ref(false)
const replayPlaying = ref(false)
const settingsOpen = ref(false)
const settingsConfigured = ref(false)
const settingsStatus = ref<'unconfigured' | 'checking' | 'connected' | 'failed' | 'storage-error'>('unconfigured')
const settingsMessage = ref('')
const settingsKey = ref('')
const showSettingsKey = ref(false)
const settingsBusy = ref(false)
const settingsInfo = ref({ provider: '火山方舟', model: 'Doubao-Seed-2.1-lite', base_url: 'https://ark.cn-beijing.volces.com/api/v3' })
let scene: THREE.Scene
let camera: THREE.PerspectiveCamera | THREE.OrthographicCamera
let renderer: THREE.WebGLRenderer
let controls: OrbitControls
let mesh: THREE.Mesh
let wire: THREE.LineSegments
let replayTimer: number | undefined

const operations = computed(() => model.value?.operations ?? [])
const tableMeta = computed(() => model.value?.metadata ?? {})
const sizeText = computed(() => result.value?.valid ? `${result.value.bounds.x.toFixed(1)} × ${result.value.bounds.y.toFixed(1)} × ${result.value.bounds.z.toFixed(1)} mm` : '—')
const modeLabel = computed(() => {
  if (!result.value) return '等待后端连接'
  if (result.value.mode === 'llm') return '真实 LLM 模式'
  if (result.value.mode === 'configuration-error') return 'LLM 配置错误'
  return '本地演示模式'
})
const settingsStatusLabel = computed(() => ({ unconfigured: '未配置', checking: '检测中', connected: '连接成功', failed: '连接失败', 'storage-error': '安全存储不可用' }[settingsStatus.value]))
const replayLabel = computed(() => replayMode.value ? `回放中 · Step ${replayIndex.value + 1}/${replayTrace.value.length}` : '')
const maxTriangles = computed(() => Math.max(1, ...experimentRows.value.map(row => row.triangle_count || 0)))
const maxMeshTime = computed(() => Math.max(1, ...experimentRows.value.map(row => row.mesh_time_ms || 0)))

function setupScene() {
  if (!canvas.value || !viewport.value) return
  scene = new THREE.Scene()
  scene.background = new THREE.Color('#111821')
  camera = new THREE.PerspectiveCamera(38, viewport.value.clientWidth / viewport.value.clientHeight, 1, 100000)
  camera.position.set(900, 760, 980)
  renderer = new THREE.WebGLRenderer({ canvas: canvas.value, antialias: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.setSize(viewport.value.clientWidth, viewport.value.clientHeight)
  controls = new OrbitControls(camera, canvas.value)
  controls.enableDamping = true
  scene.add(new THREE.HemisphereLight('#ecf5ff', '#273647', 2.2))
  const light = new THREE.DirectionalLight('#ffffff', 2.4); light.position.set(600, 900, 500); scene.add(light)
  const grid = new THREE.GridHelper(2600, 26, '#33404f', '#1e2935'); scene.add(grid)
  const axes = new THREE.AxesHelper(240); scene.add(axes)
  window.addEventListener('resize', resize)
  animate()
}
function animate() { requestAnimationFrame(animate); controls?.update(); renderer?.render(scene, camera) }
function resize() { if (!viewport.value || !renderer) return; renderer.setSize(viewport.value.clientWidth, viewport.value.clientHeight); if ('aspect' in camera) { camera.aspect = viewport.value.clientWidth / viewport.value.clientHeight; camera.updateProjectionMatrix() } }
function setSceneMesh(data: any, shouldFit = true) {
  if (!scene) return
  if (mesh) { mesh.geometry.dispose(); (mesh.material as THREE.Material).dispose(); scene.remove(mesh) }
  if (wire) { wire.geometry.dispose(); (wire.material as THREE.Material).dispose(); scene.remove(wire) }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(data.vertices, 3))
  geometry.setIndex(data.indices); geometry.computeVertexNormals(); geometry.computeBoundingSphere()
  mesh = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ color: '#33c3a6', metalness: 0.28, roughness: 0.32, side: THREE.DoubleSide }))
  wire = new THREE.LineSegments(new THREE.WireframeGeometry(geometry), new THREE.LineBasicMaterial({ color: '#b5fff1', transparent: true, opacity: 0.28 }))
  scene.add(mesh); scene.add(wire); wire.visible = displayMode.value === 'wire'; mesh.visible = displayMode.value === 'solid'
  if (shouldFit && data.vertex_count > 0) fitCamera(data)
}
function updateMesh(data: BuildResult) {
  clearReplayTimer(); replayMode.value = false; replayIndex.value = -1
  result.value = data; model.value = data.model
  setSceneMesh(data, true)
}
function fitCamera(data: BuildResult) { const max = Math.max(data.bounds.x, data.bounds.y, data.bounds.z); camera.position.set(max * 1.35, max * 1.15, max * 1.55); controls.target.set(0, 0, 0); controls.update() }
function setProjection(value: 'perspective' | 'orthographic') {
  if (!viewport.value || value === projection.value) return
  const target = controls.target.clone()
  const position = camera.position.clone()
  controls.dispose()
  if (value === 'orthographic') {
    const aspect = viewport.value.clientWidth / viewport.value.clientHeight
    const size = 1400
    camera = new THREE.OrthographicCamera(-size * aspect, size * aspect, size, -size, -100000, 100000)
  } else {
    camera = new THREE.PerspectiveCamera(38, viewport.value.clientWidth / viewport.value.clientHeight, 1, 100000)
  }
  camera.position.copy(position)
  camera.lookAt(target)
  controls = new OrbitControls(camera, canvas.value!)
  controls.enableDamping = true
  controls.target.copy(target)
  projection.value = value
  resize()
}
async function request(path: string, options: RequestInit = {}) { const response = await fetch(`${API}${path}`, { headers: { 'Content-Type': 'application/json' }, ...options }); if (!response.ok) { const body = await response.json().catch(() => ({})); throw new Error(body.detail || `HTTP ${response.status}`) } return response }
async function loadSettings() { try { const data = await (await request('/settings/status')).json(); settingsConfigured.value = Boolean(data.configured); settingsStatus.value = data.status === 'storage-error' ? 'storage-error' : data.configured ? 'connected' : 'unconfigured'; settingsInfo.value = { provider: data.provider, model: data.model, base_url: data.base_url }; if (!data.configured) settingsOpen.value = true } catch (e:any) { settingsStatus.value = 'failed'; settingsMessage.value = e.message; settingsOpen.value = true } }
async function testSettings() { settingsBusy.value = true; settingsStatus.value = 'checking'; settingsMessage.value = ''; try { const data = await (await request('/settings/test', { method: 'POST', body: JSON.stringify({ api_key: settingsKey.value || undefined }) })).json(); settingsStatus.value = data.success ? 'connected' : 'failed'; settingsMessage.value = data.message } catch (e:any) { settingsStatus.value = 'failed'; settingsMessage.value = e.message } finally { settingsBusy.value = false } }
async function saveSettings() { if (!settingsKey.value.trim()) { settingsStatus.value = 'failed'; settingsMessage.value = '请先输入 API Key'; return } settingsBusy.value = true; settingsMessage.value = ''; try { const data = await (await request('/settings/save', { method: 'POST', body: JSON.stringify({ api_key: settingsKey.value }) })).json(); settingsConfigured.value = Boolean(data.configured); settingsStatus.value = 'connected'; settingsMessage.value = data.message || 'API Key 已保存并启用'; settingsKey.value = ''; showSettingsKey.value = false; await loadCurrent() } catch (e:any) { settingsStatus.value = 'failed'; settingsMessage.value = e.message } finally { settingsBusy.value = false } }
async function deleteSettings() { settingsBusy.value = true; try { const data = await (await request('/settings/key', { method: 'DELETE' })).json(); settingsConfigured.value = false; settingsStatus.value = 'unconfigured'; settingsMessage.value = data.message || 'API Key 已删除'; settingsKey.value = ''; settingsOpen.value = true; await loadCurrent() } catch (e:any) { settingsStatus.value = 'failed'; settingsMessage.value = e.message } finally { settingsBusy.value = false } }
async function loadCurrent() { try { const response = await request('/model/current'); updateMesh(await response.json()) } catch (e:any) { error.value = e.message } }
async function sendMessage() { if (!message.value.trim() || loading.value) return; const text = message.value.trim(); messages.value.push({ role: 'user', text }); message.value = ''; loading.value = true; error.value = ''; try { const response = await request('/chat', { method: 'POST', body: JSON.stringify({ message: text, model: model.value, tolerance: tolerance.value }) }); const data = await response.json(); updateMesh(data); messages.value.push({ role: 'assistant', text: data.assistant_message }) } catch (e:any) { error.value = e.message; messages.value.push({ role: 'assistant', text: '建模失败，请检查参数或对象引用。' }) } finally { loading.value = false } }
async function historyAction(kind: 'undo'|'redo') { try { updateMesh(await (await request(`/model/${kind}`, { method: 'POST' })).json()) } catch (e:any) { error.value = e.message } }
async function saveProject() { if (!model.value) return; const blob = new Blob([JSON.stringify(model.value, null, 2)], { type: 'application/json' }); const link = document.createElement('a'); link.href = URL.createObjectURL(blob); link.download = 'chatcad-project.json'; link.click(); URL.revokeObjectURL(link.href) }
async function exportModel(format: 'step'|'stl'|'json') { if (!model.value) return; try { const response = await request('/model/export', { method: 'POST', body: JSON.stringify({ model: model.value, format, tolerance: tolerance.value }) }); const blob = await response.blob(); const link = document.createElement('a'); link.href = URL.createObjectURL(blob); link.download = `chatcad-model.${format}`; link.click(); URL.revokeObjectURL(link.href) } catch (e:any) { error.value = e.message } }
async function runExperiment() { if (!model.value) return; try { const response = await request('/model/mesh-experiment', { method: 'POST', body: JSON.stringify({ model: model.value, tolerances: [0.1, 0.25, 0.5, 1, 2], angular_tolerance: 0.5 }) }); experimentRows.value = (await response.json()).rows } catch (e:any) { error.value = e.message } }
async function loadReplay() { clearReplayTimer(); if (!model.value) return; try { const response = await request('/model/trace?include_mesh=true'); replayTrace.value = (await response.json()).trace.filter((step: any) => step.status === 'success' && step.mesh); if (replayTrace.value.length) selectReplayStep(0) } catch (e:any) { error.value = e.message } }
function selectReplayStep(index: number) { if (!replayTrace.value[index]) return; replayMode.value = true; replayIndex.value = index; setSceneMesh(replayTrace.value[index].mesh, true) }
function replayPrevious() { selectReplayStep(Math.max(0, replayIndex.value - 1)) }
function replayNext() { selectReplayStep(Math.min(replayTrace.value.length - 1, replayIndex.value + 1)) }
function clearReplayTimer() { if (replayTimer !== undefined) { window.clearInterval(replayTimer); replayTimer = undefined } replayPlaying.value = false }
function toggleReplay() { if (replayPlaying.value) { clearReplayTimer(); return } if (!replayTrace.value.length) return; replayPlaying.value = true; replayTimer = window.setInterval(() => { if (replayIndex.value >= replayTrace.value.length - 1) { clearReplayTimer(); return } replayNext() }, 900) }
function returnFinalModel() { clearReplayTimer(); replayMode.value = false; replayIndex.value = -1; if (result.value) setSceneMesh(result.value, true) }
async function editSketchPoint(operation: Operation, index: number, axis: number, value: string) { const numeric = Number(value); if (!Number.isFinite(numeric)) return; const copy = model.value ? JSON.parse(JSON.stringify(model.value)) : null; if (!copy) return; const target = copy.operations.find(item => item.id === operation.id); const points = target?.parameters.points; if (!target || !Array.isArray(points) || !Array.isArray(points[index])) return; points[index][axis] = numeric; try { const response = await request('/model/build', { method: 'POST', body: JSON.stringify({ model: copy, tolerance: tolerance.value }) }); updateMesh(await response.json()) } catch (e:any) { error.value = e.message } }
 async function editParameter(operation: Operation, key: string, value: string) { const numeric = Number(value); if (!Number.isFinite(numeric) || numeric <= 0) return; const copy = model.value ? JSON.parse(JSON.stringify(model.value)) : null; if (!copy) return; const target = copy.operations.find(item => item.id === operation.id); if (!target) return; target.parameters[key] = numeric; try { const response = await request('/model/build', { method: 'POST', body: JSON.stringify({ model: copy, tolerance: tolerance.value }) }); updateMesh(await response.json()) } catch (e:any) { error.value = e.message } }
watch(displayMode, (value) => { if (mesh && wire) { mesh.visible = value === 'solid'; wire.visible = value === 'wire' } })
watch(tolerance, () => { if (model.value) { request('/model/build', { method: 'POST', body: JSON.stringify({ model: model.value, tolerance: tolerance.value }) }).then(r => r.json()).then(updateMesh).catch(() => {}) } })
onMounted(() => { setupScene(); loadCurrent(); loadSettings() })
onBeforeUnmount(() => { clearReplayTimer(); window.removeEventListener('resize', resize); renderer?.dispose(); controls?.dispose() })
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="brand"><span class="brand-mark">✦</span><div><strong>ChatCAD</strong><small>PARAMETRIC WORKBENCH</small></div></div>
      <div class="top-actions"><span class="status"><i></i> {{ modeLabel }}</span><button class="settings-entry" @click="settingsOpen=true">模型设置 <b>{{ settingsConfigured ? '已配置' : '未配置' }}</b></button><button @click="loadCurrent">新建项目</button><button @click="saveProject">保存项目</button><button class="icon-btn" @click="historyAction('undo')">↶</button><button class="icon-btn" @click="historyAction('redo')">↷</button><div class="export-menu"><button class="primary">导出模型 ▾</button><div class="export-options"><button @click="exportModel('step')">STEP 精确几何</button><button @click="exportModel('stl')">STL 三角网格</button><button @click="exportModel('json')">JSON 参数描述</button></div></div></div>
    </header>
    <main class="workspace">
      <aside class="left-panel panel">
        <div class="panel-heading"><span>AI 建模助手</span><em>{{ result?.mode === 'llm' ? 'LLM' : result?.mode === 'local-demo' ? 'LOCAL' : '—' }}</em></div>
        <div class="chat-list"><div v-for="(item, index) in messages" :key="index" :class="['chat-bubble', item.role]"><span class="avatar">{{ item.role === 'assistant' ? '✦' : 'U' }}</span><p>{{ item.text }}</p></div></div>
        <div class="quick-prompts"><span>快捷指令</span><button @click="message='生成一个四腿圆桌，直径1000毫米，高750毫米，桌面厚度30毫米'">四腿圆桌</button><button @click="message='将桌面直径修改为1200毫米'">修改直径</button><button @click="message='把四条桌腿改成一根中央支撑柱'">中央支撑柱</button></div>
        <div class="composer"><textarea v-model="message" placeholder="描述你想要创建或修改的模型..." @keydown.enter.exact.prevent="sendMessage"></textarea><button class="send-btn" :disabled="loading" @click="sendMessage">{{ loading ? '…' : '↑' }}</button></div>
        <div class="notice"><span>⌁</span><div><strong>参数化建模</strong><small>每次修改都会重建真实 CAD 几何，保持可编辑。</small></div></div>
      </aside>
      <section class="viewport-panel panel"><div class="viewport-toolbar"><span class="crumb">项目 / <b>{{ model?.name || '未命名模型' }}</b></span><div class="view-actions"><button :class="{active: displayMode==='solid'}" @click="displayMode='solid'">实体</button><button :class="{active: displayMode==='wire'}" @click="displayMode='wire'">线框</button><button :class="{active: projection==='perspective'}" @click="setProjection('perspective')">透视</button><button :class="{active: projection==='orthographic'}" @click="setProjection('orthographic')">正交</button><button @click="loadCurrent">适配</button></div></div><div ref="viewport" class="viewport"><canvas ref="canvas"></canvas><div class="axis-labels"><span class="x">X</span><span class="y">Y</span><span class="z">Z</span></div><div class="view-hint">拖动旋转 · 滚轮缩放 · 右键平移</div></div><div class="viewport-footer"><span><i class="dot green"></i> {{ result?.valid ? '实体有效' : '暂无实体' }}</span><span>单位：mm</span><span>容差：{{ tolerance.toFixed(2) }} mm</span><label>网格精度 <input v-model.number="tolerance" type="range" min="0.1" max="2" step="0.1"></label></div></section>
      <aside class="right-panel panel"><div class="panel-heading"><span>模型检查器</span><span class="valid-badge">● {{ result?.valid ? 'VALID' : '—' }}</span></div><div class="inspector-section"><div class="section-title">模型结构 <small>{{ operations.length }} 个操作</small></div><div class="tree"><div v-for="operation in operations" :key="operation.id" class="tree-item"><span class="tree-icon">{{ ['box','cylinder','sphere','cone','sketch'].includes(operation.type) ? '◇' : '⌘' }}</span><span>{{ operation.id }}</span><code>{{ operation.type }}</code></div></div></div><div class="inspector-section"><div class="section-title">参数编辑 <small>mm</small></div><div v-for="operation in operations.filter(item => ['box','cylinder','sphere','cone','sketch'].includes(item.type))" :key="operation.id" class="operation-card"><div class="operation-title"><span>{{ operation.id }}</span><code>{{ operation.type }}</code></div><template v-if="operation.type === 'sketch' && Array.isArray(operation.parameters.points)"><label v-for="(point, index) in operation.parameters.points" :key="index"><span>点 {{ Number(index) + 1 }} X</span><input :value="point[0]" type="number" step="1" @change="editSketchPoint(operation, Number(index), 0, ($event.target as HTMLInputElement).value)"><span>Y</span><input :value="point[1]" type="number" step="1" @change="editSketchPoint(operation, Number(index), 1, ($event.target as HTMLInputElement).value)"></label></template><template v-else><label v-for="(value, key) in operation.parameters" :key="key"><span>{{ key }}</span><input v-if="typeof value === 'number'" :value="value" type="number" min="0.01" step="1" @change="editParameter(operation, String(key), ($event.target as HTMLInputElement).value)"></label></template></div></div><div class="inspector-section stats"><div class="section-title">几何统计 <button class="mini-button" @click="runExperiment">网格实验</button></div><div class="stat-grid"><div><small>包围盒尺寸</small><strong>{{ sizeText }}</strong></div><div><small>体积</small><strong>{{ result?.volume.toFixed(1) || '—' }} mm³</strong></div><div><small>顶点</small><strong>{{ result?.vertex_count || '—' }}</strong></div><div><small>三角面</small><strong>{{ result?.triangle_count || '—' }}</strong></div></div><div v-if="experimentRows.length" class="experiment-table"><div class="experiment-head"><span>线性/角度</span><span>三角面</span><span>STL</span></div><div v-for="row in experimentRows" :key="row.linear_tolerance"><span>{{ row.linear_tolerance }} / {{ row.angular_tolerance }}°</span><span>{{ row.triangle_count }}</span><span>{{ row.stl_bytes }} B</span><div class="metric-bars"><i :style="{width: `${row.triangle_count / maxTriangles * 100}%`}"></i><b :style="{width: `${row.mesh_time_ms / maxMeshTime * 100}%`}"></b></div></div></div></div><div class="inspector-section trace-section"><div class="section-title">真实建模记录 <small>{{ result?.trace?.length || 0 }} 步</small></div><div class="replay-banner" v-if="replayMode">{{ replayLabel }}</div><div class="replay-controls"><button class="mini-button" @click="loadReplay">回放</button><button class="mini-button" :disabled="!replayMode" @click="replayPrevious">上一步</button><button class="mini-button" :disabled="!replayMode" @click="toggleReplay">{{ replayPlaying ? '暂停' : '播放' }}</button><button class="mini-button" :disabled="!replayMode" @click="replayNext">下一步</button><button class="mini-button" :disabled="!replayMode" @click="returnFinalModel">最终模型</button></div><button v-for="(step, index) in result?.trace || []" :key="step.id" class="trace-item trace-button" :disabled="!replayTrace[index]" @click="selectReplayStep(index)"><span class="trace-dot" :class="step.status"></span><span>{{ index + 1 }} · {{ step.id }} · {{ step.type }}</span><small>{{ step.duration_ms }} ms</small></button></div><div v-if="error" class="error-box">{{ error }}</div></aside>
    </main>
    <div v-if="settingsOpen" class="settings-overlay" role="dialog" aria-modal="true" aria-labelledby="settings-title">
      <section class="settings-dialog">
        <div class="settings-header"><div><span class="settings-kicker">AI MODEL CONFIGURATION</span><h2 id="settings-title">AI 模型设置</h2></div><button v-if="settingsConfigured" class="settings-close" aria-label="关闭模型设置" @click="settingsOpen=false">×</button></div>
        <div class="settings-provider"><div><span>服务商</span><strong>{{ settingsInfo.provider }}</strong></div><div><span>模型</span><strong>{{ settingsInfo.model }}</strong></div></div>
        <div class="settings-status" :class="settingsStatus"><span class="settings-status-dot"></span><span>{{ settingsStatusLabel }}</span><small v-if="settingsConfigured">已配置</small></div>
        <label class="settings-label" for="api-key">API Key</label>
        <div class="key-input-row"><input id="api-key" v-model="settingsKey" :type="showSettingsKey ? 'text' : 'password'" autocomplete="new-password" placeholder="粘贴火山方舟 API Key" :disabled="settingsBusy"><button type="button" @click="showSettingsKey=!showSettingsKey">{{ showSettingsKey ? '隐藏' : '显示' }}</button></div>
        <p class="settings-help">密钥只提交给本机后端，并保存到当前 Windows 用户的 Credential Manager。测试连接会产生少量 Token 消耗。</p>
        <p v-if="settingsMessage" class="settings-message" :class="settingsStatus">{{ settingsMessage }}</p>
        <div class="settings-actions"><button class="settings-secondary" :disabled="settingsBusy" @click="testSettings">{{ settingsBusy && settingsStatus === 'checking' ? '检测中…' : '测试连接' }}</button><button class="settings-primary" :disabled="settingsBusy" @click="saveSettings">保存并启用</button></div>
        <div v-if="settingsConfigured" class="settings-management"><button class="settings-link" :disabled="settingsBusy" @click="settingsKey=''; settingsStatus='unconfigured'; settingsMessage='请输入新的 API Key 后保存'; showSettingsKey=false">更换密钥</button><button class="settings-danger" :disabled="settingsBusy" @click="deleteSettings">删除密钥</button></div>
      </section>
    </div>
  </div>
</template>
