from datetime import datetime

import pandas as pd
from fastf1.exceptions import F1AuthError

from app.ingestion.fastf1_loader import is_auth_error, load_kwargs, sessions_to_ingest


def _event(names, dates):
    d = {}
    for i in range(5):
        d[f"Session{i + 1}"] = names[i] if i < len(names) else ""
        d[f"Session{i + 1}DateUtc"] = pd.Timestamp(dates[i]) if i < len(dates) else pd.NaT
    return pd.Series(d)


NORMAL = _event(["Practice 1", "Practice 2", "Practice 3", "Qualifying", "Race"],
                ["2025-12-05 09:30", "2025-12-05 13:00", "2025-12-06 10:30", "2025-12-06 14:00", "2025-12-07 13:00"])


def test_sessions_to_ingest_skips_future_and_done():
    now = datetime(2025, 12, 6, 20, 0)
    assert sessions_to_ingest(NORMAL, now, done={"fp1"}, force=False) == ["fp2", "fp3", "q"]
    assert sessions_to_ingest(NORMAL, now, done={"fp1"}, force=True) == ["fp1", "fp2", "fp3", "q"]


def test_sessions_to_ingest_skips_session_still_running():
    now = datetime(2025, 12, 7, 14, 0)  # race started 1 h ago
    assert "race" not in sessions_to_ingest(NORMAL, now, done=set(), force=False)


def test_sessions_to_ingest_sprint_weekend():
    ev = _event(["Practice 1", "Sprint Qualifying", "Sprint", "Qualifying", "Race"],
                ["2025-05-02 16:30", "2025-05-02 20:30", "2025-05-03 16:00", "2025-05-03 20:00", "2025-05-04 20:00"])
    assert sessions_to_ingest(ev, datetime(2025, 6, 1), done=set(), force=False) == ["fp1", "sq", "sprint", "q", "race"]


def test_is_auth_error():
    assert is_auth_error(RuntimeError("No F1 account credentials entered"))
    assert is_auth_error(F1AuthError("token expired"))
    assert not is_auth_error(ValueError("boom"))


def test_load_kwargs_full():
    assert load_kwargs(False) == {"laps": True, "telemetry": True, "weather": True, "messages": True}


def test_load_kwargs_laps_only_keeps_messages_for_validity():
    assert load_kwargs(True) == {"laps": True, "telemetry": False, "weather": True, "messages": True}
