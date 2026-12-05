Native selects, buttons, details, a semantic table and two custom SVGs were selected to avoid external runtime requests and support keyboard and narrow layouts. No component library or external tile service is required. The bundled simplified outline comes from https://github.com/johan/world.geo.json/blob/master/countries/PAK.geo.json; station coordinates come from the frozen source manifest. The map provides orientation, not spatially estimated concentrations.

Geographic chapter: native radio-style surface buttons, independent sensor checkbox and station selector. Each raster is generated from its own archived array via canvas and positioned in SVG from its own cell centres and half-cell bounds; no online tiles or invented interpolation.

Tracker redesign: local regional outlines from https://github.com/johan/world.geo.json plus native buttons/selects and existing SVG/canvas; draggable viewport, keyboard-accessible zoom and extent presets. No external tile provider or UI library.

Playback uses native range, date/run and lead selectors plus play/pause and step buttons. Background vectors: OpenFreeMap / OpenMapTiles from OpenStreetMap contributors, snapshot 20261122_124456_pt. Cached source PBFs and exporter retained locally. Generalised motorway/trunk roads, waterways and admin-4 boundaries at national scale; city presets add primary/secondary roads and place labels. Attribution remains visible on map; no standard OSM raster tiles fetched.

Use native buttons, links, select and details for the summary toggle, forecast-horizon rail, study selector and province directory. No external assets, component library or remote inference added.
