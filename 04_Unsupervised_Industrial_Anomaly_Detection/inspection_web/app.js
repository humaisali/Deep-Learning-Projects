const get = (selector) => document.querySelector(selector)
const category = get('#category')
const upload = get('#upload')
const run = get('#inspect')
const workspace = get('.workspace')
const feedback = get('#feedback')

let samples = []
let source
let results
let request
let method = 'conv'
let view = 'overlay'

function tell(message, error = false) {
  feedback.textContent = message
  feedback.classList.toggle('error', error)
}

function renderSamples() {
  const buttons = samples.filter((sample) => sample.category === category.value).map((sample) => {
    const button = document.createElement('button')
    button.className = 'sample'
    button.type = 'button'
    button.dataset.sample = sample.id
    button.setAttribute('aria-pressed', String(source?.id === sample.id))
    const image = document.createElement('img')
    image.src = '/samples/' + sample.id
    image.alt = ''
    const label = document.createElement('span')
    label.textContent = sample.label
    button.append(image, label)
    return button
  })
  get('#sample-list').replaceChildren(...buttons)
}

function renderView() {
  document.querySelectorAll('[data-method]').forEach((button) => {
    button.setAttribute('aria-pressed', String(button.dataset.method === method))
  })
  get('[data-view="reconstruction"]').hidden = method === 'patch'
  document.querySelectorAll('[data-view]').forEach((button) => {
    button.setAttribute('aria-pressed', String(button.dataset.view === view))
  })
  document.querySelectorAll('[data-card]').forEach((card) => {
    card.toggleAttribute('data-active', card.dataset.card === method)
  })
  const title = {overlay: 'Anomaly overlay', heatmap: 'Anomaly heatmap', reconstruction: 'Autoencoder reconstruction'}
  get('#map-title').textContent = title[view]
  get('#legend').hidden = view === 'reconstruction'
  get('#legend-unit').textContent = method === 'conv' ? 'Absolute RGB error' : 'Feature distance'
  const original = get('#original')
  const resultImage = get('#result-image')
  original.hidden = resultImage.hidden = !results
  if (!results) {
    get('#legend-max').textContent = '—'
    return
  }
  const result = results.results[method]
  original.src = results.original
  resultImage.src = view === 'reconstruction' ? results.reconstruction : result[view]
  resultImage.alt = title[view] + (view === 'reconstruction' ? '' : ' from ' + (method === 'conv' ? 'the autoencoder' : 'patch features'))
  get('#legend-max').textContent = result.scale_max.toFixed(3)
}

function renderDecisions() {
  document.querySelectorAll('[data-card]').forEach((card) => {
    const result = results?.results[card.dataset.card]
    const status = card.querySelector('.status-pill')
    status.className = 'status-pill'
    if (result) status.classList.add(result.decision.toLowerCase())
    status.textContent = result?.decision ?? '—'
    card.querySelector('[data-score]').textContent = result ? result.score.toFixed(6) : '—'
    card.querySelector('[data-threshold]').textContent = result ? result.threshold.toFixed(6) : '—'
    card.querySelector('[data-latency]').textContent = result ? result.elapsed_ms.toFixed(1) + ' ms' : '—'
  })
  renderView()
}

function selectSource(next) {
  request?.abort()
  request = undefined
  source = next
  results = undefined
  run.disabled = !source
  workspace.setAttribute('aria-busy', 'false')
  get('#source-name').textContent = source?.label || ''
  get('#result-source').textContent = source ? 'Ready to inspect' : 'Select a sample or upload an image'
  tell('')
  Array.from(get('#sample-list').children).forEach((button) => {
    button.setAttribute('aria-pressed', String(button.dataset.sample === source?.id))
  })
  renderDecisions()
}

async function inspect() {
  if (!source) return
  request?.abort()
  const current = new AbortController()
  request = current
  const selected = source
  const selectedCategory = category.value
  run.disabled = true
  workspace.setAttribute('aria-busy', 'true')
  get('#result-source').textContent = 'Running both detectors'
  tell('Inspecting image…')
  try {
    let image = selected.file
    if (!image) {
      const response = await fetch('/samples/' + selected.id, {signal: current.signal})
      if (!response.ok) throw new Error('Could not load the benchmark sample.')
      image = await response.blob()
    }
    const response = await fetch('/api/inspect?category=' + encodeURIComponent(selectedCategory), {
      method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: image, signal: current.signal
    })
    const data = await response.json()
    if (!response.ok) throw new Error(data.error || 'Inspection failed.')
    if (request !== current) return
    results = data
    get('#result-source').textContent = category.options[category.selectedIndex].text + ' · ' + selected.label
    tell('Inspection complete.')
    renderDecisions()
  } catch (error) {
    if (request !== current) return
    results = undefined
    renderDecisions()
    get('#result-source').textContent = 'Inspection could not be completed'
    tell(error.message || 'The demo server could not process the image.', true)
  } finally {
    if (request === current) {
      request = undefined
      run.disabled = false
      workspace.setAttribute('aria-busy', 'false')
    }
  }
}

get('#sample-list').addEventListener('click', (event) => {
  const button = event.target.closest('[data-sample]')
  if (!button) return
  selectSource(samples.find((sample) => sample.id === button.dataset.sample))
  inspect()
})
category.addEventListener('change', () => {
  selectSource(samples.find((sample) => sample.category === category.value))
  renderSamples()
  inspect()
})
get('#choose-file').addEventListener('click', () => upload.click())
upload.addEventListener('change', () => {
  const file = upload.files[0]
  upload.value = ''
  if (!file) return
  selectSource({file, label: file.name})
  if (!file.size || file.size > 12 * 1024 ** 2) {
    tell('Choose a nonempty image up to 12 MiB.', true)
    run.disabled = true
  }
})
run.addEventListener('click', inspect)
document.querySelectorAll('[data-method]').forEach((button) => button.addEventListener('click', () => {
  method = button.dataset.method
  if (method === 'patch' && view === 'reconstruction') view = 'overlay'
  renderView()
}))
document.querySelectorAll('[data-view]').forEach((button) => button.addEventListener('click', () => {
  view = button.dataset.view
  renderView()
}))

async function initialize() {
  try {
    const response = await fetch('/api/samples')
    if (!response.ok) throw new Error('Benchmark samples are unavailable.')
    samples = (await response.json()).samples
    if (source) {
      renderSamples()
      return
    }
    selectSource(samples.find((sample) => sample.category === category.value && sample.id.endsWith('-defect')))
    renderSamples()
    inspect()
  } catch (error) {
    workspace.setAttribute('aria-busy', 'false')
    get('#result-source').textContent = 'Select or upload an image'
    tell(error.message, true)
  }
}

initialize()
