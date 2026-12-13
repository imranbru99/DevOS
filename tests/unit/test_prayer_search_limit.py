import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/islamic")))
import prayer_times


def test_non_positive_limit_is_empty():
    assert prayer_times.search_cities("Dhaka", 0) == []
    assert prayer_times.search_cities("Dhaka", -3) == []
    assert "Dhaka" in prayer_times.search_cities("dha", 5)


def test_detected_place_picks_a_listed_city():
    place = prayer_times.parse_public_place({
        "success": True, "city": "Dhaka", "country": "Bangladesh",
        "latitude": 23.81, "longitude": 90.41,
        "timezone": {"id": "Asia/Dhaka"},
    })
    choice = prayer_times.choose_detected_place(place["lat"], place["lon"], place["city"], place["tz"])
    assert choice == {"kind": "city", "name": "Dhaka"}
    # A neighbourhood that is not itself a listed city still lands on Dhaka.
    near = prayer_times.choose_detected_place(23.78, 90.42, "Gulshan", "Asia/Dhaka")
    assert near["kind"] == "city" and near["name"] == "Dhaka"
    assert near["km"] < 10


def test_detected_place_keeps_coordinates_when_nothing_is_close():
    choice = prayer_times.choose_detected_place(0.1, 0.1, "Nowhere", "")
    assert choice["kind"] == "manual"
    assert choice["lat"] == 0.1
    assert choice["tz"]


def test_parse_public_place_rejects_an_empty_answer():
    import pytest
    with pytest.raises(ValueError):
        prayer_times.parse_public_place({"success": False})
    with pytest.raises(ValueError):
        prayer_times.parse_public_place({"city": "Dhaka"})
