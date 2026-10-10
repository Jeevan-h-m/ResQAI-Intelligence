
from backend.app.schemas.earthquake import Earthquake
from backend.app.schemas.disaster_assessment import DisasterAssessment


def assess_earthquake(earthquake: Earthquake) -> DisasterAssessment:
    """
    Analyse one validated earthquake record
    and return a preliminary assessment.
    """

    magnitude = earthquake.magnitude

    if magnitude is None:
        assessment = "Insufficient data"
        reason = "Earthquake magnitude is unavailable."

    elif magnitude >= 7.0:
        assessment = "High-priority review"
        reason = "The earthquake has a magnitude of 7.0 or above."

    elif magnitude >= 5.0:
        assessment = "Further impact assessment needed"
        reason = "The magnitude warrants checking for possible impacts."

    else:
        assessment = "Continue monitoring"
        reason = "Review other available information before determining impact."

    return DisasterAssessment(
        event_id=earthquake.source_event_id,
        magnitude=magnitude,
        place=earthquake.place,
        assessment=assessment,
        reason=reason,
        next_action=(
            "Check nearby population, infrastructure, "
            "and available emergency resources."
        ),
    )


def assess_all_earthquakes(earthquakes: list[Earthquake],) -> list[DisasterAssessment]:
    """Assess every earthquake record."""
    assessments = []

    for earthquake in earthquakes:
        assessment = assess_earthquake(earthquake)
        assessments.append(assessment)

    return assessments



def rank_earthquakes(
    assessments: list[DisasterAssessment],
) -> list[DisasterAssessment]:
    """Rank earthquake assessments by magnitude, highest first."""
    return sorted(
        assessments,
        key=lambda item: (
            item.magnitude if item.magnitude is not None else -1
        ),
        reverse=True,
    )

