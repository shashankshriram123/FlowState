# Routing

FlowState Optimizer builds a weighted road graph from map intersections and road segments.

- Nodes are intersections.
- Edges are road segments connecting intersections.
- Base edge weight is travel time.
- Density updates add congestion penalty based on vehicles currently assigned to each road.

Agents in optimizer mode periodically run A* and store the selected route. This initial implementation proves the routing layer and can be extended to make route waypoints directly control lane choice.
