# ResQAI GIS Routing & Resource Optimization Starter

This package is the first structured implementation for the GIS/Routing + Optimization workstream.

## Run routing demo
From the repository root:
```bash
python -m gis.routing.demo
```

## Run tests
```bash
python -m unittest discover -s tests -v
```

## Install optimization dependency
```bash
python -m pip install -r requirements.txt
```

## Scope boundary
This starter uses illustrative sample data. It does not claim to use real roads, live traffic, real-time disaster feeds, or production-grade dispatch logic. Replace sample data only after agreeing interfaces and schemas with the data/backend team.

## Team integration
- Manoj: data ingestion, database, Digital Twin/current operational state
- Jeevan: GIS graph, A* routing, road closure handling, resource optimization
- Lankesh: backend/API and agents
- Praveen: frontend and map visualization

Keep routing independent of FastAPI and expose it through `RoutingService`.
