from datetime import date


def financial_year_bounds(day: date) -> tuple[date, date, str]:
    """Indian financial year, 1 April through 31 March."""
    start_year = day.year if day.month >= 4 else day.year - 1
    start = date(start_year, 4, 1)
    end = date(start_year + 1, 3, 31)
    label = f"{start_year}-{str(start_year + 1)[-2:]}"
    return start, end, label
