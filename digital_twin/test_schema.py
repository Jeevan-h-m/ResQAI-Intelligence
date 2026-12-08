import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from digital_twin.builder import build_twin_state


# Locate the project directory.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

SCHEMA_PATH = PROJECT_ROOT / "digital_twin" / "state_schema.json"


def validate_schema():

    # Load the JSON Schema.
    with SCHEMA_PATH.open("r", encoding="utf-8") as file:
        schema = json.load(file)

    # Check whether the schema itself is valid.
    Draft202012Validator.check_schema(schema)

    # Build the actual Digital Twin state.
    twin_state = build_twin_state()

    # Create a validator.
    validator = Draft202012Validator(
        schema,
        format_checker=FormatChecker()
    )

    # Find all validation errors.
    errors = sorted(
        validator.iter_errors(twin_state),
        key=lambda error: list(error.absolute_path)
    )

    print("\nDigital Twin Schema Validation")
    print("==============================")

    if errors:

        print(f"\nSchema validation failed: {len(errors)} issue(s).")

        for error in errors:
            location = ".".join(str(item) for item in error.absolute_path)

            print(f"\nLocation: {location}")
            print(f"Problem: {error.message}")

    else:

        print("\nSchema validation successful!")
        print("Generated Digital Twin matches state_schema.json.")


if __name__ == "__main__":
    validate_schema()