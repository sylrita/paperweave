import { useCallback, useEffect, useMemo, type MouseEvent as ReactMouseEvent } from "react";
import {
  Background,
  Controls,
  ReactFlow,
  ReactFlowProvider,
  useNodesState,
  useReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { PaperGraph } from "../types";

interface GraphCanvasProps {
  graph: PaperGraph;
  selectedNodeId: string | null;
  selectedNodeIds?: string[];
  selectedEdgeId: string | null;
  onSelectNode: (nodeId: string) => void;
  onToggleNodeSelection?: (nodeId: string) => void;
  onSelectEdge: (edgeId: string) => void;
  labels: {
    fitGraph: string;
    zoomIn: string;
    zoomOut: string;
    resetGraph: string;
    centerGraph: string;
    noGraphRelations: string;
    lockedRelation: string;
  };
}

interface PaperNodeData extends Record<string, unknown> {
  nodeId: string;
  title: string;
  arxivId: string | null;
  status: string;
  isCenter: boolean;
  degree: number;
  isSelected: boolean;
  onSelect: (nodeId: string) => void;
  onToggleSelection?: (nodeId: string) => void;
}

type PaperFlowNode = Node<PaperNodeData, "paper">;

function PaperNodeComponent({ data }: NodeProps<PaperFlowNode>) {
  function handleClick(event: ReactMouseEvent<HTMLButtonElement>) {
    event.stopPropagation();
    if ((event.ctrlKey || event.metaKey) && data.onToggleSelection) {
      data.onToggleSelection(data.nodeId);
      return;
    }
    data.onSelect(data.nodeId);
  }

  return (
    <div className={data.isCenter ? "graph-node center" : "graph-node"} data-selected={data.isSelected ? "true" : "false"}>
      <button type="button" className="graph-node-button nodrag" onClick={handleClick}>
        <strong>{data.title}</strong>
      </button>
      <span>{data.arxivId || data.status}</span>
      <small>{data.degree}</small>
    </div>
  );
}

const nodeTypes = { paper: PaperNodeComponent };
const emptySelectedNodeIds: string[] = [];

function layoutNodes(
  graph: PaperGraph,
  selectedNodeId: string | null,
  selectedNodeIds: string[],
  onSelectNode: (nodeId: string) => void,
  onToggleNodeSelection?: (nodeId: string) => void,
): PaperFlowNode[] {
  const center = graph.nodes.find((node) => node.is_center) ?? graph.nodes[0];
  const satellites = graph.nodes.filter((node) => node.id !== center?.id);
  const radius = satellites.length > 4 ? 280 : 230;
  const centerX = 360;
  const centerY = 220;
  const positioned = satellites.map((node, index) => {
    const angle = satellites.length === 1 ? 0 : (Math.PI * 2 * index) / satellites.length;
    return toFlowNode(node, {
      x: centerX + Math.cos(angle) * radius,
      y: centerY + Math.sin(angle) * radius,
    }, selectedNodeId, selectedNodeIds, onSelectNode, onToggleNodeSelection);
  });
  return [
    toFlowNode(center, { x: centerX, y: centerY }, selectedNodeId, selectedNodeIds, onSelectNode, onToggleNodeSelection),
    ...positioned,
  ];
}

function toFlowNode(
  node: PaperGraph["nodes"][number],
  position: { x: number; y: number },
  selectedNodeId: string | null,
  selectedNodeIds: string[],
  onSelectNode: (nodeId: string) => void,
  onToggleNodeSelection?: (nodeId: string) => void,
): PaperFlowNode {
  const selectedSet = new Set(selectedNodeIds);
  return {
    id: node.id,
    type: "paper",
    position,
    draggable: true,
    data: {
      nodeId: node.id,
      title: node.title || node.arxiv_id || "Untitled paper",
      arxivId: node.arxiv_id,
      status: node.import_status,
      isCenter: node.is_center,
      degree: node.degree,
      isSelected: selectedNodeId === node.id || selectedSet.has(node.id),
      onSelect: onSelectNode,
      onToggleSelection: onToggleNodeSelection,
    },
  };
}

function graphEdges(graph: PaperGraph, selectedEdgeId: string | null): Edge[] {
  return graph.edges.map((edge) => ({
    id: edge.id,
    source: edge.source,
    target: edge.target,
    animated: selectedEdgeId === edge.id,
    className: selectedEdgeId === edge.id ? "graph-edge selected" : "graph-edge",
    label: "",
  }));
}

function GraphCanvasInner({
  graph,
  selectedNodeId,
  selectedNodeIds,
  selectedEdgeId,
  onSelectNode,
  onToggleNodeSelection,
  onSelectEdge,
  labels,
}: GraphCanvasProps) {
  const reactFlow = useReactFlow();
  const effectiveSelectedNodeIds = selectedNodeIds ?? emptySelectedNodeIds;
  const initialNodes = useMemo(() => (
    layoutNodes(graph, selectedNodeId, effectiveSelectedNodeIds, onSelectNode, onToggleNodeSelection)
  ), [effectiveSelectedNodeIds, graph, onSelectNode, onToggleNodeSelection, selectedNodeId]);
  const edges = useMemo(() => graphEdges(graph, selectedEdgeId), [graph, selectedEdgeId]);
  const [nodes, setNodes, onNodesChange] = useNodesState<PaperFlowNode>(initialNodes);

  useEffect(() => {
    setNodes(layoutNodes(graph, selectedNodeId, effectiveSelectedNodeIds, onSelectNode, onToggleNodeSelection));
  }, [effectiveSelectedNodeIds, graph, onSelectNode, onToggleNodeSelection, selectedNodeId, setNodes]);

  const resetLayout = useCallback(() => {
    setNodes(layoutNodes(graph, selectedNodeId, effectiveSelectedNodeIds, onSelectNode, onToggleNodeSelection));
    window.setTimeout(() => reactFlow.fitView({ padding: 0.2 }), 0);
  }, [effectiveSelectedNodeIds, graph, onSelectNode, onToggleNodeSelection, reactFlow, selectedNodeId, setNodes]);

  return (
    <section className="graph-canvas-shell" aria-label="Paper graph canvas">
      <div className="graph-toolbar" aria-label="Graph canvas tools">
        <button type="button" className="secondary-button compact-button" onClick={() => reactFlow.fitView({ padding: 0.2 })}>{labels.fitGraph}</button>
        <button type="button" className="secondary-button compact-button" onClick={() => { void reactFlow.zoomIn(); }}>{labels.zoomIn}</button>
        <button type="button" className="secondary-button compact-button" onClick={() => { void reactFlow.zoomOut(); }}>{labels.zoomOut}</button>
        <button type="button" className="secondary-button compact-button" onClick={resetLayout}>{labels.resetGraph}</button>
        <button type="button" className="secondary-button compact-button" onClick={() => reactFlow.fitView({ nodes: [{ id: graph.center_paper_id }], padding: 0.5 })}>{labels.centerGraph}</button>
      </div>
      <div className="graph-flow">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          onNodesChange={onNodesChange}
          onNodeClick={(event, node) => {
            if ((event.ctrlKey || event.metaKey) && onToggleNodeSelection) {
              onToggleNodeSelection(node.id);
              return;
            }
            onSelectNode(node.id);
          }}
          onEdgeClick={(_, edge) => onSelectEdge(edge.id)}
          fitView
          minZoom={0.35}
          maxZoom={1.8}
        >
          <Background />
          <Controls showInteractive={false} />
        </ReactFlow>
      </div>
      {graph.edges.length === 0 ? (
        <p className="graph-empty-state">{labels.noGraphRelations}</p>
      ) : (
        <div className="graph-edge-tags" aria-label="Graph edge labels">
          {graph.edges.map((edge) => (
            <button
              key={edge.id}
              type="button"
              className={selectedEdgeId === edge.id ? "graph-edge-tag selected" : "graph-edge-tag"}
              onClick={() => onSelectEdge(edge.id)}
            >
              {edge.relation_type}
              {edge.ai_score !== null && <small>{edge.ai_score.toFixed(2)}</small>}
              {edge.user_locked && <small>{labels.lockedRelation}</small>}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

export function GraphCanvas(props: GraphCanvasProps) {
  return (
    <ReactFlowProvider>
      <GraphCanvasInner {...props} />
    </ReactFlowProvider>
  );
}
