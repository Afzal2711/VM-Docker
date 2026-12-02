import { forwardRef, useEffect, useImperativeHandle, useRef } from 'react'
import { InteractiveNvlWrapper } from '@neo4j-nvl/react'

const MIN_ZOOM = 0.1
const MAX_ZOOM = 4

const OPTIONS = {
  layout: 'forceDirected',
  // Captions are drawn by the canvas renderer only.
  renderer: 'canvas',
  initialZoom: 0.8,
  minZoom: MIN_ZOOM,
  maxZoom: MAX_ZOOM,
  allowDynamicMinZoom: true,
  disableTelemetry: true,
}

// The graph canvas: drag nodes, pan, zoom, click a node or the background.
// The ref exposes fit(ids?, options?) to bring the given nodes (default: all) into view, and zoom(factor).
const GraphCanvas = forwardRef(function GraphCanvas({ nodes, rels, onNodeClick, onCanvasClick }, ref) {
  const nvl = useRef(null)
  const shown = useRef(nodes)
  useEffect(() => { shown.current = nodes }, [nodes])
  const fitAll = () => nvl.current?.fit(shown.current.map(node => node.id))
  // The layout keeps settling for a moment after the nodes change, so bring everything into view once it has.
  const count = nodes.length
  useEffect(() => {
    const timer = window.setTimeout(() => nvl.current?.fit(shown.current.map(node => node.id)), 700)
    return () => window.clearTimeout(timer)
  }, [count])
  useImperativeHandle(ref, () => ({
    fit: (ids, options) => nvl.current?.fit(ids || shown.current.map(node => node.id), options),
    zoom: factor => nvl.current?.setZoom(Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, nvl.current.getScale() * factor))),
  }), [])

  return <InteractiveNvlWrapper
    ref={nvl}
    className="nvl-canvas"
    nodes={nodes}
    rels={rels}
    nvlOptions={OPTIONS}
    nvlCallbacks={{ onLayoutDone: fitAll }}
    mouseEventCallbacks={{
      onNodeClick: node => onNodeClick(node.id),
      onCanvasClick: () => onCanvasClick(),
      onZoomAndPan: true,
      onPan: true,
      onDrag: true,
    }}
  />
})

export default GraphCanvas
