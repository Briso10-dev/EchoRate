import pytest

from scripts.run_tripadvisor import parse_location_id


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("187686", "187686"),
        (
            "https://www.tripadvisor.com/Hotel_Review-g186338-d187686-Reviews-The_Savoy.html",
            "187686",
        ),
    ],
)
def test_parse_location_id(value: str, expected: str) -> None:
    assert parse_location_id(value) == expected


def test_parse_location_id_rejects_invalid_url() -> None:
    with pytest.raises(ValueError):
        parse_location_id("https://www.tripadvisor.com/Hotels")
