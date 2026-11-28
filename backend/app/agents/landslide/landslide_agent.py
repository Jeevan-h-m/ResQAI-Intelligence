from backend.app.schemas.landslide.landslide import LandslideResponse
from backend.app.schemas.landslide.landslide_assessment import LandslideAssessment

def assess_landslide(landslide: LandslideResponse) -> LandslideAssessment:
    """
    Analyse one validated landslide record
    and return a preliminary assessment.
    """
    volume = landslide.volume_cum
    activity = landslide.activity or ""

    # 1. Assess based on volume (or missing data)
    if volume is None:
        assessment = "Insufficient data"
        reason = "Landslide volume is unavailable."
        
    elif volume >= 10000.0:
        assessment = "High-priority review"
        reason = f"Massive volume ({volume} m³) detected. High potential for severe infrastructure damage."
        
    elif volume >= 1000.0:
        assessment = "Further impact assessment needed"
        reason = f"Significant volume ({volume} m³). Road blockage and structural damage likely."
        
    else:
        assessment = "Continue monitoring"
        reason = "Moderate to low volume reported. Localized disruption possible."

    # 2. Override/Upgrade if the landslide is active
    if activity.lower() in ["active", "suspended"] and assessment != "Insufficient data":
        if "High-priority" not in assessment:
            assessment = "High-priority review"
        reason += " The slide is currently active or suspended, posing ongoing danger."

    return LandslideAssessment(
        event_id=landslide.source_record_id,
        district=landslide.district,
        volume=volume,
        assessment=assessment,
        reason=reason,
        next_action=(
            "Check nearby population, infrastructure, "
            "and available emergency resources."
        ),
    )

def assess_all_landslides(landslides: list[LandslideResponse]) -> list[LandslideAssessment]:
    """Assess every landslide record."""
    assessments = []

    for landslide in landslides:
        assessment = assess_landslide(landslide)
        assessments.append(assessment)

    return assessments

def rank_landslides(assessments: list[LandslideAssessment]) -> list[LandslideAssessment]:
    """Rank landslide assessments by volume, highest first."""
    return sorted(
        assessments,
        key=lambda item: (
            item.volume if item.volume is not None else -1
        ),
        reverse=True,
    )