import re
from database.landslide.landslide_repository import search_landslides
from backend.app.rag.landslide.llm.gemini_client import generate_polished_answer
def process_question(question: str) -> dict:
    q = question.lower()
    filters = {}

    # 1. City-to-District Mapping & Extraction
    # Maps common city names to their official GSI district names
    # Maps common user inputs to the exact spelling in the Database
    district_map = {
        "mangaluru": "Dakshin Kannada",
        "mangalore": "Dakshin Kannada",
        "magaluru": "Dakshin Kannada",
        "dakshina kannada": "Dakshin Kannada",
        "dakshin kannada": "Dakshin Kannada",
        "madikeri": "Kodagu",
        "kodagu": "Kodagu",
        "shivamogga": "Shimoga",
        "shimoga": "Shimoga",
        "manipal": "Udupi",
        "udupi": "Udupi",
        "karwar": "Uttar Kannada",
        "sirsi": "Uttar Kannada",
        "uttara kannada": "Uttar Kannada",
        "uttar kannada": "Uttar Kannada",
        "chikkamagaluru": "Chikkamagaluru",
        "hassan": "Hassan"
    }
    
    # Check if any mapped city/district is in the question
    found_district = None
    for keyword, db_district in district_map.items():
        if keyword in q:
            found_district = db_district
            break
            
    if found_district:
        filters["district"] = found_district
    else:
        # FALLBACK: If they typed a district name we didn't map, try to match it directly
        raw_districts = ["kodagu", "udupi", "uttara kannada", "dakshina kannada", "chikkamagaluru", "shimoga", "hassan"]
        for d in raw_districts:
            if d in q:
                filters["district"] = d.title()
                break

    # 2. Extract Year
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
        filters["min_volume"] = 500
    elif "small" in q or "least" in q or "minor" in q:
        filters["sort_asc"] = True
        
    # 5. Force a limit if they ask to see it on the map
    if "show" in q or "map" in q or "where" in q or "least" in q:
        filters["limit"] = 10
        
    # 5. Force a limit if they ask to see it
    if "show" in q or "map" in q or "where" in q:
        filters["limit"] = 10  # Just return the top 10 for the map # Tell SQL to sort small to large

    # 5. Fetch data from DB
    results = search_landslides(filters)
    count = len(results)

    # ... (your filtering logic above this is fine) ...

    # 6. Build the Answer
    if count == 0:
        answer = "I could not find any landslide records matching those criteria in the database."
    else:
        context = []
        if "district" in filters: context.append(f"in {filters['district']}")
        if "year" in filters: context.append(f"for the year {filters['year']}")
        if "activity" in filters: context.append(f"that are {filters['activity']}")
        if "min_volume" in filters: context.append("with a massive volume (>500 m³)")

        context_str = " ".join(context)

        if "how many" in q or "count" in q:
            answer = f"I found {count} landslide records {context_str}."
        else:
            top_landslide = results[0]
            size_word = "smallest" if filters.get("sort_asc") else "largest"
            answer = (
                f"I found {count} landslide records {context_str}. "
                f"The {size_word} one is {top_landslide['volume_cum']} m³ located at {top_landslide['location_name']}."
            )

    # 7. PASS TO LLM FOR POLISHING
    polished_answer = generate_polished_answer(question, answer, count)

    # 8. Return BOTH the polished text and the data
    return {
        "answer": polished_answer,
        "data": results
    }