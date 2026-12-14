from datetime import datetime, timedelta


def get_session_start_time(collect_date: float) -> datetime:
    """
    Return the start time of the session from "Tanksummary.CollectDate" of the events file.

    The value is an OLE Automation date, the number of days since 1899-12-30
    (e.g. 42537.626 is 2016-06-16 15:01).
    """
    return datetime(1899, 12, 30) + timedelta(days=float(collect_date))
