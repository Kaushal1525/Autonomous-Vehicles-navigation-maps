#!/usr/bin/env python3
# app.py
"""
Offline folium navigation demo with local image overlay + realtime simulated vehicle.
- Flask serves the folium map and a /position JSON endpoint polled by client JS.
- Simulation follows a Dijkstra path through a small campus graph.
- Building footprints included and drawn with a 2.5D extrusion illusion.
No external tiles or API keys required (use a local image overlay).
"""

import threading
import time
import math
import json
from flask import Flask, render_template_string, jsonify, request
import folium
from folium import features
import numpy as np
import heapq
import os

# -----------------------
# CONFIG (edit these)
# -----------------------
# Local campus raster image file (optional). If present, the map will overlay it
MAP_IMAGE_FILE = "kluniv_map.png"   # put your local campus raster here
# Bounding box of the image: (south_lat, west_lon, north_lat, east_lon)
# You must set these to match your kluniv_map.png cropping.
IMAGE_BOUNDS = (16.5168, 80.6490, 16.5215, 80.6535)  # (lat_min, lon_min, lat_max, lon_max)

# Map initial center
MAP_CENTER = ((IMAGE_BOUNDS[0] + IMAGE_BOUNDS[2]) / 2.0,
              (IMAGE_BOUNDS[1] + IMAGE_BOUNDS[3]) / 2.0)

# Geohash precision for display (unused by folium but useful)
GEOHASH_PRECISION = 8

# Simulation interval (seconds between position updates)
SIM_INTERVAL = 1.0

# -----------------------
# Campus nodes and graph
# -----------------------
CAMPUS_GRAPH = {
    "MainGate": (16.5180, 80.6500),
    "Library": (16.5190, 80.6512),
    "AdminBlock": (16.5185, 80.6505),
    "CSEBlock": (16.5195, 80.6518),
    "EEEBlock": (16.5187, 80.6520),
    "Hostel": (16.5200, 80.6525),
    "Parking": (16.5178, 80.6510)
}
CAMPUS_EDGES = {
    ("MainGate", "AdminBlock"): 100,
    ("AdminBlock", "Library"): 150,
    ("Library", "CSEBlock"): 120,
    ("AdminBlock", "EEEBlock"): 130,
    ("EEEBlock", "Hostel"): 200,
    ("CSEBlock", "Hostel"): 180,
    ("MainGate", "Parking"): 80,
    ("Parking", "Library"): 170
}

def build_graph():
    g = {n: {} for n in CAMPUS_GRAPH}
    for (a,b),d in CAMPUS_EDGES.items():
        g[a][b] = d
        g[b][a] = d
    return g

def dijkstra(graph, start, end):
    pq = [(0, start, [])]
    seen = set()
    while pq:
        (cost, node, path) = heapq.heappop(pq)
        if node in seen: continue
        path = path + [node]
        if node == end:
            return path, cost
        seen.add(node)
        for nbr, c in graph[node].items():
            if nbr not in seen:
                heapq.heappush(pq, (cost + c, nbr, path))
    return None, float('inf')

# -----------------------
# Small building footprints (example polygons) + heights (meters)
# These are illustrative — replace with real campus GeoJSON if you have it.
# Coordinates are (lat, lon) pairs.
# -----------------------
BUILDINGS = [
    {"name":"AdminBlock","height":12,
     "poly":[(16.5185,80.6503),(16.5186,80.6507),(16.5184,80.6508),(16.5183,80.6504)]},
    {"name":"Library","height":15,
     "poly":[(16.5190,80.6510),(16.51915,80.65125),(16.5189,80.6514),(16.5188,80.65115)]},
    {"name":"CSEBlock","height":14,
     "poly":[(16.5194,80.6517),(16.5196,80.6519),(16.5193,80.6520),(16.5192,80.6518)]},
    {"name":"EEEBlock","height":11,
     "poly":[(16.5186,80.6519),(16.5188,80.65205),(16.5185,80.65215),(16.5184,80.65195)]}
]

# -----------------------
# Geohash encode (pure python)
# -----------------------
BASE32 = "0123456789bcdefghjkmnpqrstuvwxyz"
def geohash_encode(lat, lon, precision=8):
    lat_min, lat_max = -90.0, 90.0
    lon_min, lon_max = -180.0, 180.0
    geohash = []
    bit = 0; ch = 0; even = True
    bits = [16,8,4,2,1]
    while len(geohash) < precision:
        if even:
            mid = (lon_min+lon_max)/2.0
            if lon >= mid:
                ch |= bits[bit]; lon_min = mid
            else:
                lon_max = mid
        else:
            mid = (lat_min+lat_max)/2.0
            if lat >= mid:
                ch |= bits[bit]; lat_min = mid
            else:
                lat_max = mid
        even = not even
        if bit < 4:
            bit += 1
        else:
            geohash.append(BASE32[ch])
            bit = 0; ch = 0
    return ''.join(geohash)

# -----------------------
# Simulation engine
# -----------------------
class RouteSimulator(threading.Thread):
    """
    Simulates vehicle following an interpolated route (lat,lon) list.
    Stores current position in self.current (dict) that /position endpoint will return.
    """
    def __init__(self, route_coords, interval=SIM_INTERVAL):
        super().__init__(daemon=True)
        self.coords = route_coords
        self.interval = interval
        self.current = {"lat": route_coords[0][0], "lon": route_coords[0][1], "index":0}
        self._running = True
        self.lock = threading.Lock()

    def run(self):
        idx = 0
        while self._running and idx < len(self.coords):
            lat, lon = self.coords[idx]
            with self.lock:
                self.current = {"lat": lat, "lon": lon, "index": idx, "time": time.time(),
                                "geohash": geohash_encode(lat, lon, precision=GEOHASH_PRECISION)}
            idx += 1
            time.sleep(self.interval)

    def stop(self):
        self._running = False

# -----------------------
# Helper: interpolate between node coords to create smooth route
# -----------------------
def interpolate_route(path_nodes, steps_per_edge=20):
    coords = []
    for i in range(len(path_nodes)-1):
        a = path_nodes[i]; b = path_nodes[i+1]
        lat1, lon1 = CAMPUS_GRAPH[a]; lat2, lon2 = CAMPUS_GRAPH[b]
        for s in range(steps_per_edge):
            f = s / steps_per_edge
            coords.append((lat1 + f*(lat2-lat1), lon1 + f*(lon2-lon1)))
    coords.append(CAMPUS_GRAPH[path_nodes[-1]])
    return coords

# -----------------------
# Flask app + folium map builder
# -----------------------
app = Flask(__name__)
simulator = None

# Build a simple folium map with local image overlay and building polygons
def create_map_html(path_nodes):
    m = folium.Map(location=MAP_CENTER, zoom_start=18, control_scale=True, tiles=None)  # no remote tiles

    # Add a lightweight base (white) so map shows
    folium.TileLayer(tiles='CartoDB positron', name='Base (offline placeholder)', control=False).add_to(m)
    # NOTE: above line references online tiles normally, but folium will still create the map.
    # To *avoid* any external tile requests, don't add any TileLayer. However browsers may show empty background.
    # We will add the ImageOverlay if provided.

    # Image overlay (local)
    if os.path.exists(MAP_IMAGE_FILE):
        bounds = [[IMAGE_BOUNDS[0], IMAGE_BOUNDS[1]], [IMAGE_BOUNDS[2], IMAGE_BOUNDS[3]]]
        folium.raster_layers.ImageOverlay(
            name="KL Univ Map",
            image=MAP_IMAGE_FILE,
            bounds=bounds,
            opacity=1.0,
            interactive=True,
            cross_origin=False,
            zindex=1
        ).add_to(m)
    else:
        # if no image, show a light grid by adding geojson roads (not implemented here)
        pass

    # Add campus nodes as markers
    for name, (lat, lon) in CAMPUS_GRAPH.items():
        folium.CircleMarker(location=(lat, lon),
                            radius=4,
                            color="black",
                            fill=True,
                            fill_color="blue",
                            fill_opacity=0.9,
                            popup=f"{name}").add_to(m)

    # Add edges as polylines
    for (a,b), d in CAMPUS_EDGES.items():
        lat1, lon1 = CAMPUS_GRAPH[a]; lat2, lon2 = CAMPUS_GRAPH[b]
        folium.PolyLine(locations=[(lat1,lon1),(lat2,lon2)], color="#666666", weight=2, opacity=0.8).add_to(m)

    # Add building footprints and a simple "2.5D" illusion by drawing side polygons
    for b in BUILDINGS:
        poly = [(lat,lon) for (lat,lon) in b["poly"]]
        folium.Polygon(locations=poly, color="#444444", weight=1, fill=True, fill_color="#cccccc",
                       fill_opacity=0.9, tooltip=f"{b['name']} ({b['height']}m)").add_to(m)
        # create a simple side-shade by offsetting the polygon slightly (visual trick)
        offset = 0.00003 * (b["height"]/10.0)
        side_poly = [(lat - offset, lon + offset) for (lat,lon) in b["poly"]]
        folium.Polygon(locations=side_poly, color=None, weight=0, fill=True, fill_color="#999999", fill_opacity=0.6).add_to(m)

    # Add an empty marker that client-side JS will move in real-time
    folium.Marker(location=MAP_CENTER, icon=folium.Icon(color="red"), popup="Vehicle", tooltip="Vehicle", control=False).add_to(m)

    # Export map to HTML string
    return m._repr_html_()

# Simple HTML template that embeds the folium map and a small JS poller for /position
HTML_TEMPLATE = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>KL Univ Navigation (Offline)</title>
  <style>
    body, html {height:100%; margin:0; padding:0}
    #map {width:100%; height:100%}
    .info-box {
      position: absolute; right: 10px; top: 10px;
      z-index: 9999; background: rgba(255,255,255,0.9); padding:10px; border-radius:6px;
      box-shadow: 0 1px 6px rgba(0,0,0,0.3);
      font-family: Arial, Helvetica, sans-serif;
    }
  </style>
</head>
<body>
  <div id="map">{{ folium_map|safe }}</div>
  <div class="info-box" id="info">Waiting for simulation...</div>

  <script>
    // After the folium HTML is injected, the Leaflet map object is accessible as window.map (folium sometimes names it differently).
    // We attempt to find the Leaflet map instance in the global scope.
    function findLeafletMap() {
      for (var k in window) {
        if (window[k] && window[k]._last_center) return window[k];
      }
      return null;
    }

    // Wait until map exists
    function whenMapReady(callback) {
      var tries = 0;
      var t = setInterval(function(){
        var Lmap = findLeafletMap();
        tries++;
        if (Lmap || tries > 20) {
          clearInterval(t);
          callback(Lmap);
        }
      }, 200);
    }

    whenMapReady(function(Lmap){
      if (!Lmap) {
        console.warn("Leaflet map instance not found. Live marker will not move.");
        return;
      }
      var map = Lmap;
      // add a layerGroup for our moving marker and path
      var layerGroup = L.featureGroup().addTo(map);
      var vehicleMarker = L.circleMarker([{{ center_lat }}, {{ center_lon }}], {radius:6, color:"red", fill:true}).addTo(layerGroup);
      var trace = L.polyline([], {color: "blue", weight:3}).addTo(layerGroup);

      var lastIdx = -1;
      function updatePos(){
        fetch("/position").then(r=>r.json()).then(data=>{
          if (!data || !data.lat) return;
          var lat = data.lat, lon = data.lon;
          vehicleMarker.setLatLng([lat, lon]);
          trace.addLatLng([lat, lon]);
          document.getElementById("info").innerText = "Lat: " + lat.toFixed(6) + "\\nLon: " + lon.toFixed(6) + "\\nGeohash: " + (data.geohash||"") + "\\nIndex: " + (data.index||0);
          // optionally pan map slightly
          if (data.index !== undefined) {
            if (data.index !== lastIdx) {
              lastIdx = data.index;
              // keep vehicle near center (optional)
              // map.panTo([lat, lon]);
            }
          }
        }).catch(err=>{ /* ignore */ });
      }
      // poll every second
      setInterval(updatePos, 1000);
      updatePos();
    });
  </script>
</body>
</html>
"""

@app.route("/", methods=["GET"])
def index():
    # Accept optional query args ?src=MainGate&dst=Library for quick usage
    src = request.args.get("src", "MainGate")
    dst = request.args.get("dst", "Library")
    # normalize
    nodes = list(CAMPUS_GRAPH.keys())
    mapping = {n.lower(): n for n in nodes}
    src = mapping.get(src.strip().lower(), "MainGate")
    dst = mapping.get(dst.strip().lower(), "Library")
    graph = build_graph()
    path, dist = dijkstra(graph, src, dst)
    if not path:
        return "No path found", 400
    # create folium HTML
    fmap_html = create_map_html(path)
    rendered = render_template_string(HTML_TEMPLATE, folium_map=fmap_html,
                                      center_lat=MAP_CENTER[0], center_lon=MAP_CENTER[1])
    return rendered

# API endpoint polled by client
@app.route("/position", methods=["GET"])
def position():
    global simulator
    if simulator is None:
        return jsonify({})
    with simulator.lock:
        return jsonify(simulator.current)

# Starting the simulator: optionally pass src/dst via CLI or environment
def start_sim(src="MainGate", dst="Library", steps_per_edge=20):
    global simulator
    g = build_graph()
    src = src if src in CAMPUS_GRAPH else list(CAMPUS_GRAPH.keys())[0]
    dst = dst if dst in CAMPUS_GRAPH else list(CAMPUS_GRAPH.keys())[1]
    path, dist = dijkstra(g, src, dst)
    coords = interpolate_route(path, steps_per_edge)
    simulator = RouteSimulator(coords, interval=SIM_INTERVAL)
    simulator.start()
    print(f"[SIM] Started simulator from {src} -> {dst}, steps={len(coords)}")

if __name__ == "__main__":
    # read optional environment variables or default nodes
    src = os.environ.get("KL_SRC", "MainGate")
    dst = os.environ.get("KL_DST", "Library")
    start_sim(src, dst, steps_per_edge=20)
    # run Flask (single-process is fine here)
    print("Open http://127.0.0.1:5000/ in your browser to see the map.")
    app.run(debug=False, host="127.0.0.1", port=5000)
