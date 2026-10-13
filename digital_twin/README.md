# ResQAI Digital Twin

## Purpose

The Digital Twin maintains a unified representation of the
known disaster environment and its operational state.

## Initial Data Sources

1. MySQL earthquake database
2. Simulated road network
3. Simulated locations
4. Simulated resources
5. Simulated resource requirements

## Main Components

- state_schema.json: Defines the expected state structure.
- builder.py: Assembles the Digital Twin state.
- updater.py: Applies changes to the state.

## Development Status

Initial schema design.

The first version uses real earthquake data where available
and simulated operational data for testing.

Simulated records must not be represented as verified
real-world emergency information.