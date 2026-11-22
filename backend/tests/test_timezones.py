from datetime import date

from app.services.common import day_bounds


def test_local_midnight_bounds_handle_daylight_saving_transitions():
    spring_start, spring_end = day_bounds(date(2026, 3, 8), "America/New_York")
    fall_start, fall_end = day_bounds(date(2026, 11, 1), "America/New_York")
    assert spring_end - spring_start == 23 * 3600 * 1000
    assert fall_end - fall_start == 25 * 3600 * 1000
