# ResQAI: AI-Driven Disaster Response and Resource Intelligence

ResQAI is a disaster-response decision-support platform designed to support
emergency coordination, resource allocation, and route planning using
geospatial intelligence and AI.

## Project Modules

### 1. GIS Routing and Resource Optimization
**Owner:** Jeevan

- A* pathfinding for route planning.
- Road-closure-aware routing.
- Travel-time-based route selection.
- Resource allocation using Google OR-Tools.
- Integration with simulated road and resource datasets.

### 2. Data Ingestion and Digital Twin
**Owner:** Manoj

- Disaster and environmental data ingestion.
- Database integration.
- Digital Twin and operational-state management.

### 3. Backend and APIs
**Owner:** Lankesh

- FastAPI backend.
- API development and data validation.
- Earthquake data integration.
- Backend services for disaster-response coordination.

### 4. Frontend and Map Visualization
**Owner:** Praveen

- User interface.
- Interactive maps using Leaflet.
- Visualization of disaster locations and response resources.

## Repository Structure

```text
ResQAI-Intelligence/
├── data/             # Shared datasets
├── gis/              # GIS routing and resource optimization
├── tests/            # Project tests
├── .gitignore
├── requirements.txt  # Python dependencies
└── README.md         # Project overview