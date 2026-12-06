import * as React from "react"
import ForceGraph2D, { ForceGraphMethods, ForceGraphProps } from "react-force-graph-2d"

export interface GraphNode {
  id: string
  color?: string
  [key: string]: unknown
}

export interface GraphLink {
  source: string | GraphNode
  target: string | GraphNode
  [key: string]: unknown
}

export interface GraphViewerProps extends ForceGraphProps {
  data: {
    nodes: GraphNode[]
    links: GraphLink[]
  }
  width?: number
  height?: number
}

export function GraphViewer({ data, width = 800, height = 600, ...props }: GraphViewerProps) {
  const fgRef = React.useRef<ForceGraphMethods>()

  React.useEffect(() => {
    // Optional: add custom forces or behavior on mount
    if (fgRef.current) {
      fgRef.current.d3Force('charge')?.strength(-120)
    }
  }, [])

  return (
    <div className="border rounded-md overflow-hidden bg-background">
      <ForceGraph2D
        ref={fgRef}
        graphData={data}
        width={width}
        height={height}
        nodeLabel="id"
        nodeColor={(node) => (node as GraphNode).color || "hsl(var(--primary))"}
        linkColor={() => "hsl(var(--border))"}
        backgroundColor="hsl(var(--background))"
        {...props}
      />
    </div>
  )
}
