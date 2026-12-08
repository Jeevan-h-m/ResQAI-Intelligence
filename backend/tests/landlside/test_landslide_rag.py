import pytest
from unittest.mock import patch
from backend.app.rag.landslide.engine.rag_engine import process_question

# --- TEST 1: Test District and Year Extraction ---
@patch("backend.app.rag.landslide.engine.rag_engine.search_landslides")
@patch("backend.app.rag.landslide.engine.rag_engine.generate_polished_answer")
def test_rag_extracts_filters_correctly(mock_generate, mock_search):
    # 1. Setup mock data
    mock_search.return_value = [
        {"id": 1, "district": "Kodagu", "volume_cum": 500, "location_name": "Test Road"}
    ]
    mock_generate.return_value = "Mocked AI Answer"

    # 2. Ask a question
    question = "How many active landslides in Kodagu in 2017?"
    result = process_question(question)

    # 3. Verify that the SQL search was called with the right filters!
    expected_filters = {
        "district": "Kodagu",
        "year": "2017",
        "activity": "Active"
    }
    
    mock_search.assert_called_once_with(expected_filters)
    assert result["answer"] == "Mocked AI Answer"
    assert len(result["data"]) == 1

# --- TEST 2: Test City-to-District Mapping (Mangaluru -> Dakshin Kannada) ---
@patch("backend.app.rag.landslide.engine.rag_engine.search_landslides")
@patch("backend.app.rag.landslide.engine.rag_engine.generate_polished_answer")
def test_rag_city_mapping(mock_generate, mock_search):
    mock_search.return_value = []
    mock_generate.return_value = "No records found."

    # Ask about Mangaluru
    process_question("Show me landslides in Mangaluru")

    # Verify the engine mapped it to "Dakshin Kannada"
    expected_filters = {"district": "Dakshin Kannada"}
    mock_search.assert_called_once_with(expected_filters)

# --- TEST 3: Test Massive Volume Filter ---
@patch("backend.app.rag.landslide.engine.rag_engine.search_landslides")
@patch("backend.app.rag.landslide.engine.rag_engine.generate_polished_answer")
def test_rag_massive_filter(mock_generate, mock_search):
    mock_search.return_value = []
    mock_generate.return_value = "None found."

    process_question("Are there massive landslides?")

    # Verify the engine added min_volume: 500
    expected_filters = {"min_volume": 500}
    mock_search.assert_called_once_with(expected_filters)

# --- TEST 4: Test No Filters (Fallback case) ---
@patch("backend.app.rag.landslide.engine.rag_engine.search_landslides")
@patch("backend.app.rag.landslide.engine.rag_engine.generate_polished_answer")
def test_rag_no_filters(mock_generate, mock_search):
    mock_search.return_value = []
    mock_generate.return_value = "None found."

    process_question("Show me everything")

    # Verify the engine searched with empty filters
    mock_search.assert_called_once_with({})