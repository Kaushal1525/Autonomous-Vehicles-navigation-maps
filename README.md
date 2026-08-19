
# Offline Campus Navigation System using Dijkstra's Algorithm

## Overview

This project is an offline campus navigation system developed using Python, Flask, and Folium. It demonstrates shortest path navigation within a campus environment by implementing Dijkstra's Algorithm on a predefined graph of campus locations.

The application generates an interactive map, simulates real-time vehicle movement along the computed route, displays building footprints with a simple 2.5D visualization, and provides live location updates through a Flask API.

Unlike cloud-based navigation systems, this project is designed to operate without requiring external navigation APIs or GPS services, making it suitable for research, educational purposes, and autonomous navigation simulations.

---

## Features

- Offline campus navigation
- Dijkstra's shortest path algorithm
- Interactive web map using Folium
- Flask-based web application
- Real-time simulated vehicle movement
- Local image overlay support
- Building footprint visualization
- Geohash generation for location encoding
- Campus node and road network representation
- REST API for real-time vehicle position updates
- Browser-based visualization

---

## Technologies Used

- Python 3
- Flask
- Folium
- NumPy
- Heapq
- HTML
- JavaScript
- CSS

---

## Project Structure

```text
Offline-Campus-Navigation/
│
├── app.py
├── kluniv_map.png
├── README.md
└── requirements.txt
```

---

## Installation

### Clone the repository

```bash
git clone https://github.com/Kaushal1525/Offline-Campus-Navigation.git
```

### Navigate to the project directory

```bash
cd Offline-Campus-Navigation
```

### Install the required dependencies

```bash
pip install -r requirements.txt
```

or

```bash
pip install flask folium numpy
```

---

## Running the Application

Start the Flask server by executing:

```bash
python app.py
```

Once the server starts, open your browser and visit:

```text
http://127.0.0.1:5000/
```

To simulate different routes, use URL parameters:

```text
http://127.0.0.1:5000/?src=MainGate&dst=Hostel
```

---

## Working Principle

1. A campus is represented as a weighted graph.
2. Nodes represent campus locations.
3. Edges represent roads connecting locations.
4. Dijkstra's Algorithm computes the shortest path.
5. The computed route is interpolated into multiple coordinate points.
6. A simulation thread continuously updates the vehicle position.
7. Flask provides the current vehicle position through a JSON endpoint.
8. JavaScript periodically fetches the latest position and updates the marker on the Folium map.
9. Building footprints are displayed with a simple 2.5D visualization effect.

---

## Campus Components

### Campus Nodes

- Main Gate
- Library
- Admin Block
- CSE Block
- EEE Block
- Hostel
- Parking Area

### Road Network

Each campus road is represented as a weighted edge indicating the travel distance between two locations.

---

## Building Visualization

The application includes building footprints represented as polygons.

Each building contains:

- Name
- Height
- Polygon coordinates

A simple offset polygon creates a lightweight 2.5D appearance for improved visualization.

---

## Geohash Encoding

The project includes a custom implementation of Geohash encoding that converts latitude and longitude coordinates into compact location identifiers.

This can be extended for:

- Autonomous vehicle localization
- Map indexing
- Route optimization
- Spatial search

---

## API Endpoint

### Current Vehicle Position

```text
GET /position
```

Example Response

```json
{
    "lat": 16.518350,
    "lon": 80.650720,
    "index": 12,
    "time": 1710000000.00,
    "geohash": "tdr5u6yq"
}
```

---

## Future Enhancements

- GPS integration
- Live vehicle tracking
- Dynamic obstacle avoidance
- A* path planning
- Multiple vehicle support
- Indoor navigation
- Mobile application integration
- Voice-guided navigation
- ROS integration
- Autonomous robot navigation
- Real campus GIS data support
- 3D building visualization
- Route recalculation
- Traffic-aware routing

---

## Applications

- Smart Campus Navigation
- Autonomous Mobile Robots
- Delivery Robots
- Indoor Navigation Systems
- Educational Demonstrations
- Autonomous Vehicle Research
- Robotics Simulation
- GIS Applications
- Fleet Management
- Intelligent Transportation Systems

---

## Requirements

- Python 3.8 or later
- Flask
- Folium
- NumPy

---

## Author

Kaushal Jammula

Graduate | Former Vice President @Aprameya | Entrepreneur | Focused - Automotive Systems Specialist | Space Tech Enthusiast | Researcher | Emerging Tech Innovator| Engineering Beyond Limits

GitHub: https://github.com/Kaushal1525
````
