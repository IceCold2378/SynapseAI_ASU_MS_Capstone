import { useState, useCallback, useRef, useEffect, useMemo } from 'react'
import ForceGraph2D from 'react-force-graph-2d'
import {
  Search, Network, Loader2, X, Pill, Activity, Shield,
  AlertTriangle, ChevronRight, RefreshCw, Link2, Maximize2, Minimize2, Plus, Minus
} from 'lucide-react'

const API_BASE = '/api'

// Node colors matching the backend
const NODE_COLORS = {
  Disease: '#FF4B4B',
  Symptom: '#FFA500',
  Precaution: '#636EFA',
  Drug: '#00CC96',
  Condition: '#E879F9',
  Patient: '#555555',
}

const LEGEND_ITEMS = [
  { label: 'Disease', color: '#FF4B4B', icon: '🦠' },
  { label: 'Symptom', color: '#FFA500', icon: '⚠️' },
  { label: 'Drug', color: '#00CC96', icon: '💊' },
  { label: 'Precaution', color: '#636EFA', icon: '🛡️' },
]

const GRAPH_ZOOM_LIMITS = { min: 0.35, max: 4 }

const QUALIFIER_PATTERN = /\b(organism unspecified|unspecified|not otherwise specified|nos|without mention of complication|site not specified|unknown etiology)\b/gi

const prettifyGraphTerm = (term) => {
  return term
    .split(' ')
    .filter(Boolean)
    .map((word) => {
      if (word.length <= 4 && word === word.toUpperCase()) return word
      return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase()
    })
    .join(' ')
}

const normalizeGraphTerm = (term) => {
  if (!term) return ''

  let cleaned = String(term)
    .replace(/\((?:[^)(]+)\)/g, ' ')
    .replace(/[_/]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()

  const commaParts = cleaned.split(',').map(part => part.trim()).filter(Boolean)
  if (commaParts.length > 1) {
    const qualifierTail = commaParts.slice(1).join(' ')
    if (QUALIFIER_PATTERN.test(qualifierTail)) {
      cleaned = commaParts[0]
    }
    QUALIFIER_PATTERN.lastIndex = 0
  }

  cleaned = cleaned
    .replace(QUALIFIER_PATTERN, ' ')
    .replace(/\s*,\s*/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()

  if (!cleaned) return ''
  return prettifyGraphTerm(cleaned)
}

const extractGraphTerms = (rawContext) => {
  if (!rawContext) return []

  const rawParts = String(rawContext)
    .split(/\n|;|•|\. (?=[A-Za-z])/g)
    .map(part => part.trim())
    .filter(Boolean)

  const sourceParts = rawParts.length > 0 ? rawParts : [rawContext]
  const seen = new Set()
  const normalized = []

  for (const part of sourceParts) {
    const cleaned = normalizeGraphTerm(part)
    if (!cleaned) continue
    const key = cleaned.toLowerCase()
    if (seen.has(key)) continue
    seen.add(key)
    normalized.push(cleaned)
  }

  return normalized
}

const getCenterNodeId = (nodes = []) => {
  if (!nodes.length) return null
  const disease = nodes.find((n) => n.type === 'Disease')
  return (disease || nodes[0]).id
}

const formatNodeLabel = (node) => {
  const label = node?.label || ''
  if (!label) return ''

  if (node.type === 'Disease') {
    return label.length > 24 ? label.slice(0, 22).trim() + '…' : label
  }

  if (node.type === 'Precaution') {
    // Keep precaution labels concise to prevent crowded canvas text
    return label.length > 20 ? label.slice(0, 18).trim() + '…' : label
  }

  if (node.type === 'Symptom' || node.type === 'Drug' || node.type === 'Condition') {
    return label.length > 22 ? label.slice(0, 20).trim() + '…' : label
  }

  return label.length > 22 ? label.slice(0, 20).trim() + '…' : label
}

function KnowledgeGraphPanel({
  syncedSearchTerm = '',
  patientId = null,
  syncLabel = '',
  allowManualOverride = true,
}) {
  const [searchInput, setSearchInput] = useState('')
  const [manualSearchTerm, setManualSearchTerm] = useState('')
  const [manualOverride, setManualOverride] = useState(false)
  const [activeSyncedTerm, setActiveSyncedTerm] = useState('')
  const [graphData, setGraphData] = useState({ nodes: [], links: [] })
  const [stats, setStats] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [isExpanded, setIsExpanded] = useState(false)
  const [error, setError] = useState(null)
  const [selectedNode, setSelectedNode] = useState(null)
  const [hoveredNode, setHoveredNode] = useState(null)
  const graphRef = useRef()
  const fitTimerRef = useRef(null)
  const requestIdRef = useRef(0)
  const loadedKeyRef = useRef('')
  const [dimensions, setDimensions] = useState({ width: 0, height: 0 })
  const syncedTerms = useMemo(() => extractGraphTerms(syncedSearchTerm), [syncedSearchTerm])

  const queueGraphFit = useCallback((delay = 180) => {
    if (fitTimerRef.current) {
      window.clearTimeout(fitTimerRef.current)
    }

    fitTimerRef.current = window.setTimeout(() => {
      if (!graphRef.current || !dimensions.width || !dimensions.height) return

      const bbox = graphRef.current.getGraphBbox?.()
      if (!bbox) return

      const [x0, x1] = bbox.x
      const [y0, y1] = bbox.y
      const bboxWidth = Math.max(x1 - x0, 1)
      const bboxHeight = Math.max(y1 - y0, 1)
      const centerX = (x0 + x1) / 2
      const centerY = (y0 + y1) / 2

      const minDim = Math.min(dimensions.width, dimensions.height)
      const padding = isExpanded
        ? Math.max(84, minDim * 0.11)
        : Math.max(64, Math.min(minDim * 0.17, 120))

      const fitScale = Math.min(
        (dimensions.width - padding * 2) / bboxWidth,
        (dimensions.height - padding * 2) / bboxHeight
      )
      const boundedScale = Math.max(GRAPH_ZOOM_LIMITS.min, Math.min(1.15, fitScale))

      graphRef.current.centerAt(centerX, centerY, 0)
      graphRef.current.zoom(boundedScale, 360)
    }, delay)
  }, [dimensions.width, dimensions.height, isExpanded])

  const observerRef = useRef(null)

  const canvasWrapRefCallback = useCallback((node) => {
    if (observerRef.current) {
      observerRef.current.disconnect()
      observerRef.current = null
    }

    if (node) {
      const rect = node.getBoundingClientRect()
      if (rect.width > 0 && rect.height > 0) {
        setDimensions({
          width: Math.max(rect.width, 260),
          height: Math.max(rect.height, 320)
        })
      }
      const observer = new ResizeObserver((entries) => {
        for (const entry of entries) {
          const w = entry.contentRect?.width || entry.target.clientWidth || 260
          const h = entry.contentRect?.height || entry.target.clientHeight || 320
          setDimensions({
            width: Math.max(w, 260),
            height: Math.max(h, 320)
          })
        }
      })
      observer.observe(node)
      observerRef.current = observer
    }
  }, [])

  useEffect(() => {
    return () => {
      if (observerRef.current) {
        observerRef.current.disconnect()
      }
    }
  }, [])

  useEffect(() => {
    return () => {
      if (fitTimerRef.current) {
        window.clearTimeout(fitTimerRef.current)
      }
    }
  }, [])

  const fetchGraph = useCallback(async (term, activePatientId = patientId) => {
    if (!term || term.trim().length < 2) return

    const cacheKey = `${term.trim().toLowerCase()}::${activePatientId || ''}`
    if (loadedKeyRef.current === cacheKey && graphData.nodes.length > 0) {
      return
    }

    const reqId = ++requestIdRef.current
    setIsLoading(true)
    setError(null)
    setSelectedNode(null)

    try {
      const params = new URLSearchParams({ search_term: term.trim() })
      if (activePatientId) {
        params.set('patient_id', activePatientId)
      }
      const res = await fetch(`${API_BASE}/graph?${params.toString()}`)
      if (reqId !== requestIdRef.current) return
      if (!res.ok) throw new Error('Failed to fetch graph data')
      const data = await res.json()
      if (reqId !== requestIdRef.current) return

      if (data.error) {
        setError(data.error)
        setGraphData({ nodes: [], links: [] })
        setStats(null)
        loadedKeyRef.current = ''
        return
      }

      if (!data.nodes || data.nodes.length === 0) {
        setError(`No results found for "${term}"`)
        setGraphData({ nodes: [], links: [] })
        setStats(null)
        loadedKeyRef.current = ''
        return
      }

      // Convert edges to links
      const links = data.edges.map((e, i) => ({
        id: `edge_${i}`,
        source: e.source,
        target: e.target,
        color: e.color || '#888',
        label: e.label || '',
        dashes: e.dashes || false,
        width: e.width || 1,
      }))

      // Radial star layout with generous radius to prevent crowding
      const centerNodeId = getCenterNodeId(data.nodes)
      const peripheralCount = Math.max(data.nodes.length - 1, 1)
      let peripheralIndex = 0
      const ringRadius = Math.max(160, Math.min(270, 95 + peripheralCount * 13))

      const nodes = data.nodes.map((n) => {
        const isCenter = n.id === centerNodeId
        let x = 0
        let y = 0
        if (!isCenter) {
          const theta = (2 * Math.PI * peripheralIndex) / peripheralCount
          x = Math.cos(theta) * ringRadius
          y = Math.sin(theta) * ringRadius
          peripheralIndex += 1
        }

        return {
          ...n,
          x,
          y,
          val: n.size || 20,
          nodeColor: n.color || NODE_COLORS[n.type] || '#888',
          fx: isCenter ? 0 : undefined,
          fy: isCenter ? 0 : undefined,
        }
      })

      loadedKeyRef.current = cacheKey
      setGraphData({ nodes, links })
      setStats(data.stats || null)
      queueGraphFit(220)
    } catch (err) {
      if (reqId === requestIdRef.current) {
        setError(err.message)
      }
    } finally {
      if (reqId === requestIdRef.current) {
        setIsLoading(false)
      }
    }
  }, [patientId, graphData.nodes.length, queueGraphFit])

  // Sync terms whenever syncedTerms or patientId changes
  useEffect(() => {
    setManualOverride(false)
    setManualSearchTerm('')
    setSearchInput('')
    setActiveSyncedTerm(syncedTerms[0] || '')
  }, [patientId, syncedTerms])

  // Fetch graph when active term changes
  useEffect(() => {
    const activeTerm = (manualOverride ? manualSearchTerm : activeSyncedTerm || '').trim()
    if (activeTerm.length < 2) {
      if (!patientId) {
        setGraphData({ nodes: [], links: [] })
        setStats(null)
        setError(null)
        setSelectedNode(null)
        loadedKeyRef.current = ''
      }
      return
    }
    fetchGraph(activeTerm, patientId)
  }, [fetchGraph, manualOverride, manualSearchTerm, activeSyncedTerm, patientId])

  // Configure d3 forces with strong repulsion for spacious, readable layouts
  useEffect(() => {
    if (graphRef.current) {
      graphRef.current.d3Force('charge')?.strength(-580)
      graphRef.current.d3Force('link')?.distance(120)
      graphRef.current.d3Force('center')?.x(0)
      graphRef.current.d3Force('center')?.y(0)
    }
  }, [graphData.nodes.length])

  // Refit when the detail sidebar opens/closes
  useEffect(() => {
    if (!graphData.nodes.length) return
    queueGraphFit(180)
  }, [selectedNode, graphData.nodes.length, queueGraphFit])

  useEffect(() => {
    if (!isExpanded) return undefined

    const previousOverflow = document.body.style.overflow
    const handleEscape = (event) => {
      if (event.key === 'Escape') {
        setIsExpanded(false)
      }
    }

    document.body.style.overflow = 'hidden'
    window.addEventListener('keydown', handleEscape)

    return () => {
      document.body.style.overflow = previousOverflow
      window.removeEventListener('keydown', handleEscape)
    }
  }, [isExpanded])

  const handleSearch = (e) => {
    e.preventDefault()
    const nextTerm = normalizeGraphTerm(searchInput.trim()) || searchInput.trim()
    if (!allowManualOverride || nextTerm.length < 2) return
    setManualSearchTerm(nextTerm)
    setManualOverride(true)
    setSearchInput(nextTerm)
  }

  const resetToSyncedContext = () => {
    setManualOverride(false)
    setManualSearchTerm('')
    setSearchInput('')
  }

  const handleZoomByStep = useCallback((direction) => {
    if (!graphRef.current) return
    const currentZoom = graphRef.current.zoom() || 1
    const nextZoom = direction === 'in' ? currentZoom * 1.18 : currentZoom / 1.18
    const boundedZoom = Math.max(GRAPH_ZOOM_LIMITS.min, Math.min(GRAPH_ZOOM_LIMITS.max, nextZoom))
    graphRef.current.zoom(boundedZoom, 180)
  }, [])

  // Custom node rendering with clean, reduced font sizes and compact pills
  const nodeCanvasObject = useCallback((node, ctx, globalScale) => {
    if (!Number.isFinite(node.x) || !Number.isFinite(node.y)) return

    const nodeRadius = Math.sqrt(node.val) * 1.4
    const isSelected = selectedNode?.id === node.id
    const isHovered = hoveredNode === node.id
    const isDiseaseNode = node.type === 'Disease'
    const isPrecaution = node.type === 'Precaution'

    // Glow effect for disease center node
    if (isDiseaseNode) {
      const gradient = ctx.createRadialGradient(node.x, node.y, nodeRadius, node.x, node.y, nodeRadius * 2.4)
      gradient.addColorStop(0, 'rgba(255, 75, 75, 0.28)')
      gradient.addColorStop(1, 'rgba(255, 75, 75, 0)')
      ctx.beginPath()
      ctx.arc(node.x, node.y, nodeRadius * 2.4, 0, 2 * Math.PI)
      ctx.fillStyle = gradient
      ctx.fill()
    }

    // Node circle
    ctx.beginPath()
    ctx.arc(node.x, node.y, nodeRadius, 0, 2 * Math.PI)
    ctx.fillStyle = node.nodeColor
    ctx.fill()

    // Selection / hover ring
    if (isSelected || isHovered) {
      ctx.strokeStyle = isSelected ? '#ffffff' : 'rgba(255,255,255,0.6)'
      ctx.lineWidth = (isSelected ? 2.5 : 1.5) / globalScale
      ctx.stroke()
    }

    // Scaled font sizes:
    // Disease: 10.5px, Precaution: 7.8px (reduced), Symptom/Drug: 8.5px
    const fontSize = isDiseaseNode
      ? Math.max(10.5 / globalScale, 4.2)
      : isPrecaution
        ? Math.max(7.8 / globalScale, 2.4)
        : Math.max(8.5 / globalScale, 2.8)

    ctx.font = `${isDiseaseNode ? 'bold ' : ''}${fontSize}px 'Inter', 'Segoe UI', -apple-system, sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'

    if (globalScale > 0.35) {
      const rawShortLabel = formatNodeLabel(node)
      const displayLabel = isDiseaseNode ? rawShortLabel.toUpperCase() : rawShortLabel
      const textWidth = ctx.measureText(displayLabel).width
      const padX = 2.8 / globalScale
      const padY = 1.4 / globalScale
      const textY = node.y + nodeRadius + fontSize / 2 + 3 / globalScale

      // Pill background
      ctx.fillStyle = isDiseaseNode
        ? 'rgba(255, 255, 255, 0.95)'
        : 'rgba(255, 255, 255, 0.90)'
      ctx.beginPath()
      const bgRadius = 2.5 / globalScale
      const bgX = node.x - textWidth / 2 - padX
      const bgY = textY - fontSize / 2 - padY
      const bgW = textWidth + padX * 2
      const bgH = fontSize + padY * 2
      ctx.roundRect(bgX, bgY, bgW, bgH, bgRadius)
      ctx.fill()

      // Subtle pill border
      ctx.strokeStyle = 'rgba(0, 0, 0, 0.08)'
      ctx.lineWidth = 0.5 / globalScale
      ctx.stroke()

      // Text
      ctx.fillStyle = isDiseaseNode ? '#111827' : isPrecaution ? '#374151' : '#1f2937'
      ctx.fillText(displayLabel, node.x, textY)
    }
  }, [selectedNode, hoveredNode])

  // Custom link rendering — no labels on canvas to keep it clean
  const linkCanvasObject = useCallback((link, ctx) => {
    const start = link.source
    const end = link.target
    if (!Number.isFinite(start.x) || !Number.isFinite(end.x)) return

    ctx.beginPath()
    ctx.strokeStyle = link.color || '#555'
    ctx.lineWidth = link.width || 1

    if (link.dashes) {
      ctx.setLineDash([4, 4])
    } else {
      ctx.setLineDash([])
    }

    ctx.moveTo(start.x, start.y)
    ctx.lineTo(end.x, end.y)
    ctx.stroke()
    ctx.setLineDash([])
  }, [])

  const handleNodeClick = useCallback((node) => {
    setSelectedNode(prev => prev?.id === node.id ? null : node)
  }, [])

  const hasData = graphData.nodes.length > 0
  const activeContextTerm = (manualOverride ? manualSearchTerm : activeSyncedTerm || '').trim()
  const contextLabel = manualOverride ? 'Manual Override' : 'Synced Context'
  const contextDescription = manualOverride
    ? 'Using a manual graph search. Reset to resume automatic sync.'
    : (syncLabel || 'Auto-synced to the active patient and latest clinical context.')
  const visibleContextTerms = manualOverride
    ? [manualSearchTerm].filter(Boolean)
    : syncedTerms

  const handleSyncedTermSelect = (term) => {
    if (manualOverride) return
    setActiveSyncedTerm(term)
  }

  // Get edges connected to selected node
  const getNodeEdges = (nodeId) => {
    return graphData.links.filter(l =>
      (l.source?.id || l.source) === nodeId ||
      (l.target?.id || l.target) === nodeId
    )
  }

  return (
    <>
      {isExpanded && (
        <div
          className="graph-panel-backdrop"
          onClick={() => setIsExpanded(false)}
          aria-hidden="true"
        />
      )}
      <div className={`graph-panel ${isExpanded ? 'graph-panel--expanded' : ''}`}>
        <div className="graph-sync-bar">
          <div className="graph-sync-top">
            <div className="graph-sync-pill">
              <Link2 size={12} />
              <span>{contextLabel}</span>
            </div>
            {visibleContextTerms.length > 1 && !manualOverride && (
              <div className="graph-sync-count">{visibleContextTerms.length} linked contexts</div>
            )}
            <button
              type="button"
              className="graph-expand-btn"
              onClick={() => setIsExpanded(prev => !prev)}
              title={isExpanded ? 'Close enlarged view' : 'Open enlarged view'}
            >
              {isExpanded ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
              <span>{isExpanded ? 'Close view' : 'Enlarge view'}</span>
            </button>
            {allowManualOverride && manualOverride && (
              <button type="button" className="graph-sync-reset" onClick={resetToSyncedContext}>
                <RefreshCw size={14} />
                Reset
              </button>
            )}
          </div>

          {visibleContextTerms.length > 0 ? (
            <div className="graph-context-chips">
              {visibleContextTerms.map((term) => (
                <button
                  key={term}
                  type="button"
                  className={`graph-context-chip ${activeContextTerm === term ? 'active' : ''}`}
                  onClick={() => handleSyncedTermSelect(term)}
                  disabled={manualOverride}
                  title={term}
                >
                  {term}
                </button>
              ))}
            </div>
          ) : (
            <div className="graph-sync-empty">No synced context yet.</div>
          )}

        <div className="graph-sync-desc">
          {contextDescription}
          {patientId && !manualOverride ? ` Patient ${patientId} is included in the graph query.` : ''}
        </div>
      </div>

      {/* Search bar */}
      <form className="graph-search" onSubmit={handleSearch}>
        <div className="graph-search-input-wrap">
          <Search size={18} className="graph-search-icon" />
          <input
            type="text"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder={activeContextTerm ? `Override "${activeContextTerm}"` : 'Override graph focus'}
            className="graph-search-input"
          />
        </div>
        <button
          type="submit"
          className="graph-search-btn"
          disabled={!allowManualOverride || isLoading || searchInput.trim().length < 2}
        >
          {isLoading && manualOverride ? <Loader2 size={16} className="spin" /> : 'Apply'}
        </button>
      </form>

        {/* Stats bar */}
        {stats && hasData && (
          <div className="graph-stats-bar">
            <div className="graph-stat">
              <Activity size={14} />
              <span>{stats.symptoms} symptoms</span>
            </div>
            <div className="graph-stat">
              <Pill size={14} />
              <span>{stats.drugs} drugs</span>
            </div>
            <div className="graph-stat">
              <Shield size={14} />
              <span>{stats.precautions} precautions</span>
            </div>
            {stats.interactions > 0 && (
              <div className="graph-stat graph-stat-warn">
                <AlertTriangle size={14} />
                <span>{stats.interactions} interactions</span>
              </div>
            )}
            {stats.contraindications > 0 && (
              <div className="graph-stat graph-stat-danger">
                <AlertTriangle size={14} />
                <span>{stats.contraindications} contraindicated</span>
              </div>
            )}
          </div>
        )}

        {/* Error */}
        {error && <div className="graph-error">{error}</div>}

        {/* Empty state */}
        {!hasData && !isLoading && !error && (
          <div className="graph-empty">
            <Network size={64} strokeWidth={1} />
            <h3>Knowledge Graph</h3>
            <p>
              {activeContextTerm
                ? `No graph data is available for "${activeContextTerm}" yet.`
                : 'Select a patient or ask a question to sync the graph automatically.'}
            </p>
          </div>
        )}

        {/* Graph + optional detail sidebar */}
        {hasData && (
          <div className={`graph-content-area ${isExpanded ? 'graph-content-area--expanded' : ''}`}>
            <div className="graph-canvas-wrap" ref={canvasWrapRefCallback}>
              <div className="graph-canvas-controls">
                <button
                  type="button"
                  className="graph-canvas-control"
                  onClick={() => handleZoomByStep('in')}
                  aria-label="Zoom in graph"
                  title="Zoom in"
                >
                  <Plus size={14} />
                </button>
                <button
                  type="button"
                  className="graph-canvas-control"
                  onClick={() => handleZoomByStep('out')}
                  aria-label="Zoom out graph"
                  title="Zoom out"
                >
                  <Minus size={14} />
                </button>
              </div>
              {dimensions.width > 0 && dimensions.height > 0 && (
                <ForceGraph2D
                  ref={graphRef}
                  graphData={graphData}
                  width={dimensions.width}
                  height={dimensions.height}
                  nodeCanvasObject={nodeCanvasObject}
                  nodePointerAreaPaint={(node, color, ctx) => {
                    if (!Number.isFinite(node.x)) return
                    const r = Math.sqrt(node.val) * 1.5 + 4
                    ctx.beginPath()
                    ctx.arc(node.x, node.y, r, 0, 2 * Math.PI)
                    ctx.fillStyle = color
                    ctx.fill()
                  }}
                  linkCanvasObject={linkCanvasObject}
                  onNodeHover={(node) => setHoveredNode(node?.id || null)}
                  onNodeClick={handleNodeClick}
                  backgroundColor="transparent"
                  cooldownTicks={140}
                  d3AlphaDecay={0.025}
                  d3VelocityDecay={0.3}
                  onEngineStop={() => queueGraphFit(64)}
                />
              )}
            </div>

            {/* Detail sidebar */}
            {selectedNode && (
              <div className="graph-detail-sidebar">
                <div className="graph-detail-header">
                  <div className="graph-detail-type-badge" style={{ background: selectedNode.color }}>
                    {selectedNode.type}
                  </div>
                  <button className="graph-detail-close" onClick={() => setSelectedNode(null)}>
                    <X size={16} />
                  </button>
                </div>

                <h3 className="graph-detail-name">{selectedNode.label}</h3>

                {selectedNode.title && (
                  <p className="graph-detail-desc">{selectedNode.title}</p>
                )}

                {selectedNode.cui && (
                  <div className="graph-detail-meta">
                    <span className="graph-detail-meta-label">CUI:</span>
                    <span>{selectedNode.cui}</span>
                  </div>
                )}

                {selectedNode.drug_class && (
                  <div className="graph-detail-meta">
                    <span className="graph-detail-meta-label">Class:</span>
                    <span>{selectedNode.drug_class}</span>
                  </div>
                )}

                {selectedNode.dosage && (
                  <div className="graph-detail-meta">
                    <span className="graph-detail-meta-label">Dosage:</span>
                    <span>{selectedNode.dosage}</span>
                  </div>
                )}

                {selectedNode.line && (
                  <div className="graph-detail-meta">
                    <span className="graph-detail-meta-label">Line:</span>
                    <span className={`graph-line-badge ${selectedNode.line === 'first_line' ? 'first' : 'second'}`}>
                      {selectedNode.line === 'first_line' ? '1st Line' : '2nd Line'}
                    </span>
                  </div>
                )}

                {selectedNode.severity && (
                  <div className="graph-detail-meta">
                    <span className="graph-detail-meta-label">Severity:</span>
                    <span>{selectedNode.severity}/7</span>
                  </div>
                )}

                {/* Connected nodes */}
                <div className="graph-detail-connections">
                  <h4>Connections</h4>
                  {getNodeEdges(selectedNode.id).map((edge, i) => {
                    const otherId = (edge.source?.id || edge.source) === selectedNode.id
                      ? (edge.target?.id || edge.target)
                      : (edge.source?.id || edge.source)
                    const otherNode = graphData.nodes.find(n => n.id === otherId)
                    if (!otherNode) return null
                    return (
                      <div
                        key={i}
                        className="graph-detail-connection"
                        onClick={() => setSelectedNode(otherNode)}
                      >
                        <span className="graph-conn-dot" style={{ background: otherNode.color }} />
                        <span className="graph-conn-name">{otherNode.label}</span>
                        <span className="graph-conn-rel">{edge.label}</span>
                        <ChevronRight size={12} className="graph-conn-arrow" />
                      </div>
                    )
                  })}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Legend */}
        {hasData && (
          <div className="graph-legend">
            {LEGEND_ITEMS.map((item) => (
              <div key={item.label} className="legend-item">
                <span className="legend-dot" style={{ backgroundColor: item.color }} />
                <span>{item.label}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </>
  )
}

export default KnowledgeGraphPanel
