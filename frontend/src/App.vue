<script setup lang="ts">
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js"
import { nextTick, computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'

type Operation = { id: string; type: string; parameters: Record<string, any>; inputs: string[] }
type Model = { schema_version: number; units: string; operations: Operation[]; outputs: string[]; name: string; metadata: Record<string, any> }
type BuildResult = { linear_tolerance?:number; vertices: number[]; indices: number[]; vertex_count: number; triangle_count: number; bounds: {x:number;y:number;z:number}; volume:number; valid:boolean; model:Model; mode:string; trace?: any[]; assistant_message?:string }

const API = 'http://127.0.0.1:8000/api'
const canvas = ref<HTMLCanvasElement>()
const viewport = ref<HTMLDivElement>()
const result = ref<BuildResult | null>(null)
const model = ref<Model | null>(null)
const message = ref('')
const messages = ref([{ role: 'assistant', text: '欢迎使用 ChatCAD。描述形状和尺寸，或选择下方内置案例开始建模。' }])
const loading = computed(() => Boolean(busy.value))
const error = ref('')
const displayMode = ref<'solid' | 'wire'>('solid')
const projection = ref<'perspective' | 'orthographic'>('perspective')
const tolerance = ref(0.1)
const experimentRows = ref<any[]>([])
const replayTrace = ref<any[]>([])
const replayIndex = ref(-1)
const replayMode = ref(false)
const replayPlaying = ref(false)
const settingsOpen = ref(false)
const settingsConfigured = ref(false)
const settingsStatus = ref<'configured' | 'unconfigured' | 'checking' | 'connected' | 'failed' | 'storage-error'>('unconfigured')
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
const showGrid = ref(true)
const showAxes = ref(false)
const examples = ref<Record<string, Model>>({})
const selected = ref('')
const currentOp = computed(() => operations.value.find(op => op.id === selected.value) ?? operations.value[0])
const names: Record<string,string> = {box:'长方体', cylinder:'圆柱', cone:'圆锥', sphere:'球体', sketch:'草图', translate:'平移', rotate:'旋转', hole:'开孔', subtract:'差集', union:'并集', intersect:'交集', fillet:'圆角', chamfer:'倒角', extrude:'拉伸'}
const labels: Record<string,string> = {length:'长度',width:'宽度',height:'高度',radius:'半径',diameter:'直径',top_radius:'顶半径',amount:'倒角量',depth:'深度',angle:'角度 (°)'}
const busy = ref('')
const chatList = ref<HTMLElement>()
let grid: THREE.GridHelper
let axes: THREE.AxesHelper
let environment: THREE.WebGLRenderTarget
const home = new THREE.Vector3(0.85, -1.4, 1.18)
const source = computed(() => model.value?.metadata?.example ? '内置案例' : model.value?.metadata?.generated ? 'LLM 建模' : '当前项目')
watch(showGrid, value => grid.visible = value)
watch(showAxes, value => axes.visible = value)
watch(() => messages.value.length, async () => {
  await nextTick()
  if (chatList.value) chatList.value.scrollTop = chatList.value.scrollHeight
})
const sizeText = computed(() => result.value?.valid ? `${result.value.bounds.x.toFixed(1)} × ${result.value.bounds.y.toFixed(1)} × ${result.value.bounds.z.toFixed(1)} mm` : '—')
const modeLabel = computed(() => {
  if (!result.value) return '等待后端连接'
  if (result.value.mode === 'llm') return '真实 LLM 模式'
  if (result.value.mode === 'configuration-error') return 'LLM 配置错误'
  return '本地演示模式'
})
const settingsStatusLabel = computed(() => ({ configured:'已配置 · 未测试', unconfigured: '未配置', checking: '检测中', connected: '连接成功', failed: '连接失败', 'storage-error': '安全存储不可用' }[settingsStatus.value]))
const replayLabel = computed(() => replayMode.value ? `回放中 · Step ${replayIndex.value + 1}/${replayTrace.value.length}` : '')
const maxTriangles = computed(() => Math.max(1, ...experimentRows.value.map(row => row.triangle_count || 0)))
const maxMeshTime = computed(() => Math.max(1, ...experimentRows.value.map(row => row.mesh_time_ms || 0)))

function setupScene() {
  if (!canvas.value || !viewport.value) return
  scene = new THREE.Scene()
  scene.background = new THREE.Color('#101923')
  camera = new THREE.PerspectiveCamera(38, viewport.value.clientWidth / viewport.value.clientHeight, 1, 100000)
  camera.up.set(0, 0, 1)
  camera.position.copy(home)
  renderer = new THREE.WebGLRenderer({ canvas: canvas.value, antialias: true, powerPreference: "high-performance" })
  renderer.setPixelRatio(Math.min(2, Math.max(window.devicePixelRatio, 1.25)))
  renderer.setSize(viewport.value.clientWidth, viewport.value.clientHeight)
  controls = new OrbitControls(camera, canvas.value)
  controls.enableDamping = true
  const pmrem = new THREE.PMREMGenerator(renderer)
  const room = new RoomEnvironment()
  environment = pmrem.fromScene(room, 0.04)
  scene.environment = environment.texture
  scene.environmentIntensity = 0.72
  room.dispose()
  pmrem.dispose()
  scene.add(new THREE.HemisphereLight('#eff6ff', '#6c8299', 0.85))
  const key = new THREE.DirectionalLight('#fff5e8', 2.15)
  key.position.set(-4, -5, 7)
  const rim = new THREE.DirectionalLight('#a0d4ff', 2.3)
  rim.position.set(3, 5, 2)
  scene.add(key, rim)
  grid = new THREE.GridHelper(4, 40, '#3a5267', '#243545')
  grid.rotation.x = Math.PI / 2
  axes = new THREE.AxesHelper(1)
  for (const helper of [grid, axes]) {
    helper.material.depthTest = true
    helper.material.depthWrite = false
    helper.material.transparent = true
    helper.material.opacity = helper === grid ? 0.62 : 0.95
    scene.add(helper)
  }
  axes.visible = showAxes.value
  window.addEventListener('resize', resize)
  animate()
}
function animate() { requestAnimationFrame(animate); controls?.update(); renderer?.render(scene, camera) }
function resize() {
  if (!viewport.value || !renderer) return
  const {clientWidth:w, clientHeight:h} = viewport.value
  renderer.setSize(w,h)
  if ('aspect' in camera) camera.aspect = w/h
  else {
    camera.right = camera.top*w/h
    camera.left = -camera.right
  }
  camera.updateProjectionMatrix()
}

// OCC supplies separate vertex ranges for each face. Blend only near-parallel
// duplicates at a periodic seam, keeping the cap and wall normals separate.
function smoothSeams(geometry: THREE.BufferGeometry) {
  geometry.computeVertexNormals()
  const {position, normal} = geometry.attributes
  const seen = new Map<string, number[]>()
  const a = new THREE.Vector3(), b = new THREE.Vector3()
  for (let i = 0; i < position.count; ++i) {
    const key = [position.getX(i),position.getY(i),position.getZ(i)].map(v=>v.toFixed(6).replace('-0.000000','0.000000')).join(',')
    const group = seen.get(key) ?? []
    a.fromBufferAttribute(normal, i)
    for (const j of group) {
      b.fromBufferAttribute(normal, j)
      if (a.dot(b) < 0.995) continue
      a.add(b).normalize()
      normal.setXYZ(i,a.x,a.y,a.z)
      normal.setXYZ(j,a.x,a.y,a.z)
    }
    group.push(i)
    seen.set(key,group)
  }
}
function setSceneMesh(data: any, shouldFit = true) {
  if (!scene) return
  if (mesh) { mesh.geometry.dispose(); (mesh.material as THREE.Material).dispose(); scene.remove(mesh) }
  if (wire) { wire.geometry.dispose(); (wire.material as THREE.Material).dispose(); scene.remove(wire) }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(data.vertices, 3))
  geometry.setIndex(data.indices); smoothSeams(geometry); geometry.computeBoundingSphere(); geometry.computeBoundingBox()
  mesh = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ color: '#85b5cb', metalness: 0.58, roughness: 0.29, side: THREE.DoubleSide }))
  wire = new THREE.LineSegments(new THREE.WireframeGeometry(geometry), new THREE.LineBasicMaterial({ color: '#b5fff1', transparent: true, opacity: 0.28 }))
  scene.add(mesh); scene.add(wire); wire.visible = displayMode.value === 'wire'; mesh.visible = displayMode.value === 'solid'
  if (!data.vertex_count) return
  const box = geometry.boundingBox!
  const scale = Math.max(...box.getSize(new THREE.Vector3()).toArray())
  grid.scale.setScalar(scale)
  grid.position.copy(geometry.boundingSphere!.center)
  grid.position.z = box.min.z - scale*0.006
  axes.scale.setScalar(scale*0.72)
  if (shouldFit) fitCamera(home)
}
function updateMesh(data: BuildResult) {
  clearReplayTimer(); replayMode.value = false; replayIndex.value = -1
  replayTrace.value = []
  experimentRows.value = []
  tolerance.value = data.linear_tolerance ?? 0.1
  result.value = data; model.value = data.model
  setSceneMesh(data, true)
}
function fitCamera(direction = camera.position.clone().sub(controls.target)) {
  const sphere = mesh?.geometry.boundingSphere
  if (!sphere?.radius || !viewport.value) return
  const aspect = viewport.value.clientWidth / viewport.value.clientHeight
  const half = sphere.radius * 1.22 / Math.min(1,aspect)
  const distance = half / Math.sin(19 * Math.PI / 180)
  camera.zoom = 1
  camera.near = distance/1000
  camera.far = distance*100
  if ('top' in camera) {
    camera.top = half
    camera.bottom = -half
  }
  controls.target.copy(sphere.center)
  camera.position.copy(direction).normalize().multiplyScalar(distance).add(sphere.center)
  resize()
  controls.update()
}
function changeView(view: string) {
  const directions: Record<string, THREE.Vector3> = {
    '等轴':home, '正视':new THREE.Vector3(0,-1,0),
    '俯视':new THREE.Vector3(0,-0.00001,1), '右视':new THREE.Vector3(1,0,0)
  }
  fitCamera(directions[view])
}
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
  camera.up.set(0,0,1)
  camera.position.copy(position)
  camera.lookAt(target)
  controls = new OrbitControls(camera, canvas.value!)
  controls.enableDamping = true
  controls.target.copy(target)
  projection.value = value
  fitCamera(position.sub(target))
}
async function request(path: string, options: RequestInit = {}) { const response = await fetch(`${API}${path}`, { headers: { 'Content-Type': 'application/json' }, ...options }); if (!response.ok) { const body = await response.json().catch(() => ({})); throw new Error(Array.isArray(body.detail) ? body.detail.map((d:any)=>d.msg).join(' · ') : body.detail || `HTTP ${response.status}`) } return response }
async function loadSettings() { try { const data = await (await request('/settings/status')).json(); settingsConfigured.value = Boolean(data.configured); settingsStatus.value = data.status === 'storage-error' ? 'storage-error' : data.configured ? 'configured' : 'unconfigured'; settingsInfo.value = { provider: data.provider, model: data.model, base_url: data.base_url }; if (!data.configured) settingsOpen.value = true } catch (e:any) { settingsStatus.value = 'failed'; settingsMessage.value = e.message; settingsOpen.value = true } }
async function testSettings() { settingsBusy.value = true; settingsStatus.value = 'checking'; settingsMessage.value = ''; try { const data = await (await request('/settings/test', { method: 'POST', body: JSON.stringify({ api_key: settingsKey.value || undefined }) })).json(); settingsStatus.value = data.success ? 'connected' : 'failed'; settingsMessage.value = data.message } catch (e:any) { settingsStatus.value = 'failed'; settingsMessage.value = e.message } finally { settingsBusy.value = false } }
async function saveSettings() { if (!settingsKey.value.trim()) { settingsStatus.value = 'failed'; settingsMessage.value = '请先输入 API Key'; return } settingsBusy.value = true; settingsMessage.value = ''; try { const data = await (await request('/settings/save', { method: 'POST', body: JSON.stringify({ api_key: settingsKey.value }) })).json(); settingsConfigured.value = Boolean(data.configured); settingsStatus.value = 'configured'; settingsMessage.value = data.message || 'API Key 已保存并启用'; settingsKey.value = ''; showSettingsKey.value = false; await loadCurrent() } catch (e:any) { settingsStatus.value = 'failed'; settingsMessage.value = e.message } finally { settingsBusy.value = false } }
async function deleteSettings() { settingsBusy.value = true; try { const data = await (await request('/settings/key', { method: 'DELETE' })).json(); settingsConfigured.value = false; settingsStatus.value = 'unconfigured'; settingsMessage.value = data.message || 'API Key 已删除'; settingsKey.value = ''; settingsOpen.value = true; await loadCurrent() } catch (e:any) { settingsStatus.value = 'failed'; settingsMessage.value = e.message } finally { settingsBusy.value = false } }
async function run(label: string, task: () => Promise<void>) {
  if (loading.value) return
  busy.value = label
  error.value = ''
  try { await task() }
  catch (e:any) {
    error.value = e.message === 'Failed to fetch' ? '无法连接后端，请检查 8000 端口并重新启动。' : e.message
  } finally { busy.value = '' }
}
async function post(path:string, payload:any) {
  return (await request(path, {method:'POST',body:JSON.stringify(payload)})).json()
}
function loadCurrent() {
  return run('正在读取项目', async () => {
    updateMesh(await (await request('/model/current')).json())
    examples.value = await (await request('/examples')).json()
  })
}
function openExample(key:string) {
  run('正在构建内置案例', async () => {
    const copy = JSON.parse(JSON.stringify(examples.value[key]))
    copy.metadata.example = key
    updateMesh(await post('/model/build',{model:copy,tolerance:0.1}))
    selected.value = ''
    messages.value.push({role:'assistant',text:'已载入内置案例「'+copy.name+'」。可在结构树中选择操作，修改尺寸或查看依赖。'})
  })
}
async function sendMessage() {
  const text = message.value.trim()
  if (!text || loading.value) return
  messages.value.push({role:'user', text})
  message.value = ''
  await run('正在解析指令并重建几何', async () => {
    const data = await post('/chat',{message:text, model:model.value,tolerance:tolerance.value,angular_tolerance:tolerance.value})
    updateMesh(data)
    messages.value.push({role:'assistant', text:data.assistant_message})
  })
  if (error.value) {
    messages.value.push({role:'assistant',text:error.value})
    if (!message.value) message.value = text
  }
}
function historyAction(kind: 'undo'|'redo') {
  run('正在恢复模型', async () => updateMesh(await post('/model/'+kind,{})))
}
async function saveProject() { if (!model.value) return; const blob = new Blob([JSON.stringify(model.value, null, 2)], { type: 'application/json' }); const link = document.createElement('a'); link.href = URL.createObjectURL(blob); link.download = 'chatcad-project.json'; link.click(); URL.revokeObjectURL(link.href) }
async function exportModel(format: 'step'|'stl'|'json') { if (!model.value) return; try { const response = await request('/model/export', { method: 'POST', body: JSON.stringify({ model: model.value, format, tolerance: 0.5 }) }); const blob = await response.blob(); const link = document.createElement('a'); link.href = URL.createObjectURL(blob); link.download = `chatcad-model.${format}`; link.click(); URL.revokeObjectURL(link.href) } catch (e:any) { error.value = e.message } }
function runExperiment() {
  run('正在计算五组网格与 STL',async () => {
    experimentRows.value = (await post('/model/mesh-experiment',{model:model.value,tolerances:[0.1,0.25,0.5,1,2],angular_tolerance:0.5})).rows
  })
}
function preview(value:number) {
  if (!model.value || replayMode.value) return
  run('正在离散化曲面', async () => {
    const data = await post('/model/preview',{model:model.value,tolerance:value})
    result.value = data
    tolerance.value = value
    setSceneMesh(data,false)
  })
}
function loadReplay() {
  clearReplayTimer()
  run('正在生成中间几何', async () => {
    const data = await (await request('/model/trace?include_mesh=true')).json()
    replayTrace.value = data.trace.filter((step:any)=>step.status==='success' && step.mesh)
    if (replayTrace.value.length) selectReplayStep(0)
  })
}
function selectReplayStep(index: number) { if (!replayTrace.value[index]) return; replayMode.value = true; replayIndex.value = index; setSceneMesh(replayTrace.value[index].mesh, true) }
function replayPrevious() { selectReplayStep(Math.max(0, replayIndex.value - 1)) }
function replayNext() { selectReplayStep(Math.min(replayTrace.value.length - 1, replayIndex.value + 1)) }
function clearReplayTimer() { if (replayTimer !== undefined) { window.clearInterval(replayTimer); replayTimer = undefined } replayPlaying.value = false }
function toggleReplay() { if (replayPlaying.value) { clearReplayTimer(); return } if (!replayTrace.value.length) return; replayPlaying.value = true; replayTimer = window.setInterval(() => { if (replayIndex.value >= replayTrace.value.length - 1) { clearReplayTimer(); return } replayNext() }, 900) }
function returnFinalModel() { clearReplayTimer(); replayMode.value = false; replayIndex.value = -1; if (result.value) setSceneMesh(result.value, true) }
async function editParameter(operation:Operation, key:string, event:Event, index=0, axis=0) {
  const input = event.target as HTMLInputElement
  const numeric = input.valueAsNumber
  const old = operation.parameters[key]
  input.value = String(key==='points' ? old[index][axis] : old)
  if (!Number.isFinite(numeric)) { error.value = '请输入有效数字'; return }
  await run('正在重建依赖几何', async () => {
    const copy:Model = JSON.parse(JSON.stringify(model.value))
    const p = copy.operations.find(item=>item.id===operation.id)!.parameters
    if (key==='points') p.points[index][axis] = numeric
    else p[key] = numeric
    updateMesh(await post('/model/build',{model:copy,tolerance:tolerance.value}))
  })
}
watch(displayMode, (value) => { if (mesh && wire) { mesh.visible = value === 'solid'; wire.visible = value === 'wire' } })
onMounted(() => { setupScene(); loadCurrent(); loadSettings() })
onBeforeUnmount(() => { clearReplayTimer(); window.removeEventListener('resize', resize); environment?.dispose(); renderer?.dispose(); controls?.dispose() })
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="brand"><span class="brand-mark">✦</span><div><strong>ChatCAD</strong><small>PARAMETRIC WORKBENCH</small></div></div>
      <div class="top-actions" :inert="loading"><span class="status"><i></i> {{ modeLabel }}</span><button class="settings-entry" @click="settingsOpen=true">模型设置 <b>{{ settingsConfigured ? '已配置' : '未配置' }}</b></button><button @click="loadCurrent">重新载入</button><button @click="saveProject">保存项目</button><button class="icon-btn" title="撤销" @click="historyAction('undo')">↶</button><button class="icon-btn" title="恢复" @click="historyAction('redo')">↷</button><div class="export-menu"><button class="primary">导出最终模型 ▾</button><div class="export-options"><button @click="exportModel('step')">STEP 精确几何</button><button @click="exportModel('stl')">STL 三角网格</button><button @click="exportModel('json')">JSON 参数描述</button></div></div></div>
    </header>
    <main class="workspace">
      <aside class="left-panel panel">
        <div class="panel-heading"><span>AI 建模助手</span><em>{{ result?.mode === 'llm' ? 'LLM' : result?.mode === 'local-demo' ? 'LOCAL' : '—' }}</em></div>
        <div ref="chatList" class="chat-list"><div v-for="(item, index) in messages" :key="index" :class="['chat-bubble', item.role]"><span class="avatar">{{ item.role === 'assistant' ? '✦' : 'U' }}</span><p>{{ item.text }}</p></div></div>
        <div class="catalog" :inert="loading">
          <div class="section-title">内置案例 <small>本地构建 · 不调用 LLM</small></div>
          <div class="tiles">
            <button v-for="(example,key) in examples" :key="key" :class="{chosen:model?.metadata.example===key}" @click="openExample(String(key))">{{ example.name }}</button>
          </div>
        </div>
        <div class="quick-prompts"><span>快捷指令 · 点击填入</span>
          <button @click="message='新建一个长60、宽40、高10毫米的长方体，中心开直径20毫米的通孔'">通孔底板</button>
          <template v-if="result?.mode==='llm'">
            <button @click="message='新建外径120毫米、厚15毫米、中心孔直径50毫米的法兰盘，在直径90毫米的分度圆上均布6个直径8毫米的安装通孔'">六孔法兰</button>
            <button @click="message='将所有安装孔均布为8个，保持孔径和分度圆直径不变'">调整孔数</button>
            <button @click="message='将主体厚度改为25毫米，保持所有孔贯穿'">修改厚度</button>
          </template>
        </div>
        <div class="composer"><textarea v-model="message" placeholder="描述你想要创建或修改的模型..." @keydown.enter.exact.prevent="sendMessage"></textarea><button class="send-btn" :disabled="loading" @click="sendMessage">{{ loading ? '…' : '↑' }}</button></div>
        <div class="notice"><span>⌁</span><div><strong>参数化建模</strong><small>Enter 发送 · Shift + Enter 换行</small></div></div>
      </aside>
      <section class="viewport-panel panel">
        <div class="viewport-toolbar">
          <span class="crumb">{{ source }} / <b>{{ model?.name }}</b></span>
          <div class="view-actions">
            <button :class="{active:displayMode==='solid'}" @click="displayMode='solid'">实体</button>
            <button :class="{active:displayMode==='wire'}" @click="displayMode='wire'">线框</button>
            <button :class="{active:projection==='perspective'}" @click="setProjection('perspective')">透视</button>
            <button :class="{active:projection==='orthographic'}" @click="setProjection('orthographic')">正交</button>
            <button :class="{active:showAxes}" @click="showAxes=!showAxes">坐标轴</button>
            <button :class="{active:showGrid}" @click="showGrid=!showGrid">网格</button>
          </div>
        </div>
        <div ref="viewport" class="viewport">
          <canvas ref="canvas"></canvas>
          <div class="corner" :class="{playing: replayMode}">
            {{ replayMode ? replayLabel + ' · ' + replayTrace[replayIndex].id : '最终模型' }}
            <button v-if="replayMode" class="mini-button" @click="returnFinalModel">退出回放</button>
          </div>
          <div class="view-actions camera">
            <button v-for="v in ['等轴','正视','俯视','右视']" :key="v" @click="changeView(v)">{{ v }}</button>
            <button @click="fitCamera()">适配</button>
          </div>
          <div v-if="busy" class="busy" role="status">{{ busy }}…</div>
          <button v-if="error" class="error-box" role="alert" @click="error=''">{{ error }}　×</button>
          <div class="axis-labels" v-if="showAxes"><span class="x">X</span><span class="y">Y</span><span class="z">Z</span></div>
          <div class="view-hint">拖动旋转 · 滚轮缩放 · 右键平移</div>
        </div>
        <div class="viewport-footer">
          <span><i class="dot green"></i>{{ replayMode ? '中间几何' : result?.valid ? '实体有效' : '暂无实体' }}</span>
          <span>{{ replayMode ? replayTrace[replayIndex].mesh.triangle_count : result?.triangle_count }} 三角面</span>
          <label v-if="!replayMode">精细
            <input :value="tolerance" :disabled="loading" type="range" min="0.1" max="2" step="0.05" @change="preview(($event.target as HTMLInputElement).valueAsNumber)">
            粗略 · {{ tolerance.toFixed(2) }} / {{ tolerance.toFixed(2) }} rad
          </label>
          <span v-else>回放网格 · 0.25 / 0.25 rad</span>
        </div>
      </section>
      <aside class="right-panel panel" :inert="loading">
        <div class="panel-heading"><span>模型检查器</span><span class="valid-badge">{{ result?.valid ? '● VALID' : '—' }}</span></div>
        <details class="inspector-section" open>
          <summary>模型结构 <small>{{ operations.length }} 个操作</small></summary>
          <div class="tree">
            <button v-for="op in operations" :key="op.id" class="tree-item" :class="{chosen:currentOp?.id===op.id}" @click="selected=op.id" :title="op.inputs.join(' + ')">
              <span class="tree-icon">{{ model?.outputs.includes(op.id) ? '◆' : op.inputs.length ? '└' : '◇' }}</span>
              <strong>{{ names[op.type] }}</strong><span>{{ op.id }}</span><code>{{ op.type }}</code>
            </button>
          </div>
        </details>
        <details class="inspector-section" open>
          <summary>参数编辑 <small>mm</small></summary>
          <div v-for="op in currentOp ? [currentOp] : []" :key="op.id" class="operation-card">
            <div class="operation-title">{{ names[op.type] }} · {{ op.id }} <code>{{ op.type }}</code></div>
            <div class="inputs" v-if="op.inputs.length">依赖 {{ op.inputs.join(' + ') }}</div>
            <template v-for="(value,key) in op.parameters" :key="key">
              <template v-if="key==='points' && Array.isArray(value)">
                <label v-for="(point,index) in value" :key="index">点 {{ Number(index)+1 }}
                  <template v-for="a in [0,1]" :key="a"><span>{{ a?'Y':'X' }}</span><input :value="point[a]" type="number" step="any" @change="editParameter(op,'points',$event,Number(index),a)"></template>
                </label>
              </template>
              <label v-else><span>{{ labels[key] || key }}</span>
                <input v-if="typeof value==='number'" :value="value" type="number" step="any" @change="editParameter(op,String(key),$event)">
                <span v-else>{{ value }}</span>
              </label>
            </template>
          </div>
        </details>
        <details class="inspector-section" open>
          <summary>几何统计 <small>最终模型</small></summary>
          <div class="stat-grid">
            <div><small>包围盒 X × Y × Z</small><strong>{{ sizeText }}</strong></div>
            <div><small>体积 mm³</small><strong>{{ result?.volume.toFixed(2) }}</strong></div>
            <div><small>顶点 / 三角面</small><strong>{{ result?.vertex_count }} / {{ result?.triangle_count }}</strong></div>
          </div>
        </details>
        <details class="inspector-section" open>
          <summary>网格精度实验 <small>5 组</small></summary>
          <button class="mini-button" :disabled="replayMode" @click="runExperiment">运行网格实验</button>
          <div v-if="experimentRows.length" class="experiment-table">
            <div class="experiment-head"><span>线性 / rad</span><span>三角面</span><span>STL (B)</span><span>网格 ms</span></div>
            <button v-for="row in experimentRows" :key="row.linear_tolerance" :disabled="replayMode" :class="{chosen:tolerance===row.linear_tolerance}" @click="preview(row.linear_tolerance)">
              <span>{{ row.linear_tolerance }} / {{ row.angular_tolerance }}</span><span>{{ row.triangle_count }}</span><span>{{ row.stl_bytes }}</span><span>{{ row.mesh_time_ms }}</span>
              <div class="metric-bars"><i :style="{width:row.triangle_count/maxTriangles*100+'%'}"></i><b :style="{width:row.mesh_time_ms/maxMeshTime*100+'%'}"></b></div>
            </button>
          </div>
        </details>
        <details class="inspector-section" open>
          <summary>建模操作记录 <small>{{ result?.trace?.length }} 步</small></summary>
          <div class="replay-controls">
            <button class="mini-button" @click="loadReplay">回放</button>
            <button class="mini-button" :disabled="!replayMode" @click="replayPrevious">上一步</button>
            <button class="mini-button" :disabled="!replayMode" @click="toggleReplay">{{ replayPlaying ? '暂停' : '播放' }}</button>
            <button class="mini-button" :disabled="!replayMode" @click="replayNext">下一步</button>
            <button class="mini-button" :disabled="!replayMode" @click="returnFinalModel">最终模型</button>
          </div>
          <button v-for="(step,index) in result?.trace" :key="step.id" class="trace-item trace-button" :class="{chosen:replayIndex===index}" :disabled="!replayTrace[index]" @click="selectReplayStep(index)">
            <span class="trace-dot success"></span>{{ index+1 }} · {{ names[step.type] }} · {{ step.id }}<small>{{ step.duration_ms }} ms</small>
          </button>
        </details>
      </aside>
    </main>
    <div v-if="settingsOpen" class="settings-overlay" role="dialog" aria-modal="true" aria-labelledby="settings-title">
      <section class="settings-dialog">
        <div class="settings-header"><div><span class="settings-kicker">AI MODEL CONFIGURATION</span><h2 id="settings-title">AI 模型设置</h2></div><button class="settings-close" aria-label="关闭模型设置" @click="settingsOpen=false">×</button></div>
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
