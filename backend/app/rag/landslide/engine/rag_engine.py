import re
from database.landslide.landslide_repository import search_landslides

def process_question(question: str) -> str:
    q = question.lower()
    filters = {}

    # 1. Extract District
    districts = ["kodagu", "udupi", "uttara kannada", "dakshina kannada", "chikkamagaluru", "shivamogga", "hassan"]
    for d in districts:
        if d in q:
            filters["district"] = d.title()
            break

    # 2. Extract Year (Looks for a 4-digit number starting with 20)
    year_match = re.search(r'\b(20\d{2})\b', q)
    if year_match:
        filters["year"] = year_match.group(1)

    # 3. Extract Activity
    if "active" in q:
        filters["activity"] = "Active"
    elif "dormant" in q:
        filters["activity"] = "Dormant"

    # 4. Extract Severity
    if "massive" in q or "large" in q or "big" in q:
        filters["min_volume"] = 10000

    # 5. Fetch data from DB
    results = search_landslides(filters)
    count = len(results)

    # 6. Build the Answer
    if count == 0:
        return "I could not find any landslide records matching those criteria in the database."
    
    context = []
    if "district" in filters: context.append(f"in {filters['district']}")
    if "year" in filters: context.append(f"for the year {filters['year']}")
    if "activity" in filters: context.append(f"that are {filters['activity']}")
    if "min_volume" in filters: context.append("with a massive volume (>10,000 m³)")

    context_str = " ".join(context)

    if "how many" in q or "count" in q:
        return f"I found {count} landslide records {context_str}."
    
    top_landslide = results[0]
    return (
        f"I found {count} landslide records {context_str}. "
        f"The largest one is {top_landslide['volume_cum']} m³ located at {top_landslide['location_name']}."
    )