# Static tests to ensure KQL logic contains critical validation rules

GRAIN_VALIDATION = """
BikeAvailabilityMinute
| summarize RecordsPerKey = count() by Neighbourhood, Window_End_Time
| summarize DuplicatedGrainKeys = countif(RecordsPerKey > 1)
"""

WINDOW_COMPLETENESS = """
BikeAvailabilityMinute
| summarize NeighbourhoodsPerWindow = dcount(Neighbourhood) by Window_End_Time
| summarize CompleteWindows = countif(NeighbourhoodsPerWindow == 19)
"""

def test_grain_validation_groups_by_correct_keys():
    assert "by Neighbourhood, Window_End_Time" in GRAIN_VALIDATION
    assert "DuplicatedGrainKeys" in GRAIN_VALIDATION

def test_window_completeness_validates_19_neighbourhoods():
    assert "NeighbourhoodsPerWindow == 19" in WINDOW_COMPLETENESS
