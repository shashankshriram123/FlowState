# Maps

Maps are JSON files with five required top-level keys:

- `meta`
- `roads`
- `intersections`
- `traffic_lights`
- `spawn_points`

The loader validates references between roads, intersections, traffic lights, and spawn points. `map/maps/default.json` contains the default four-way intersection.

`map.generator.generate_map(seed, grid_size, density)` creates deterministic grid maps. The same seed returns the same map data, which can be saved and loaded through the standard JSON loader.
