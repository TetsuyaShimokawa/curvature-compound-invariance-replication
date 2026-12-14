"""Brand-neutral mobile-phone cohort filter for the July 2026 PWF--CI analyses."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "results" / "20260715"
AGENT_CSV = DATA / "Studentid_agent_2026-07-15_14.csv"


def classify_terminal(value: str) -> str:
    """Map the recorded terminal label to a brand-neutral device class."""
    normalized = str(value).strip().casefold()
    if any(token in normalized for token in ("tablet", "ipad")):
        return "tablet"
    if (
        "phone" in normalized
        or "iphone" in normalized
        or ("android" in normalized and "mobile" in normalized)
        or normalized == "mobile"
    ):
        return "mobile phone"
    if any(token in normalized for token in ("windows", "mac", "desktop", "laptop", "computer")):
        return "desktop or laptop computer"
    raise ValueError(f"Unclassified terminal label: {value!r}")


def exclude_mobile_phone_sessions(sessions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return non-phone sessions and a brand-neutral terminal audit table.

    ``sessions`` must already be restricted to the completed 8726 cohort. The
    session and participant join is one to one, so missing or duplicate device
    records fail rather than silently changing the sample.
    """
    agents = pd.read_csv(
        AGENT_CSV,
        dtype={"session_id": str, "student_id": str, "terminal_type": str},
    )
    agents["terminal_type"] = agents["terminal_type"].fillna("").str.strip()
    linked = sessions.merge(
        agents[["session_id", "student_id", "terminal_type"]],
        on=["session_id", "student_id"],
        how="left",
        validate="one_to_one",
    )
    if linked["terminal_type"].eq("").any():
        missing = int(linked["terminal_type"].eq("").sum())
        raise ValueError(f"Terminal type missing for {missing} selected session(s).")
    linked["device_class"] = linked["terminal_type"].map(classify_terminal)
    linked["included_analysis"] = ~linked["device_class"].eq("mobile phone")
    audit = (
        linked.groupby(["device_class", "included_analysis"], as_index=False)
        .agg(participants=("student_id", "nunique"), sessions=("session_id", "nunique"))
        .sort_values(["included_analysis", "device_class"], ascending=[False, True])
        .reset_index(drop=True)
    )
    retained = linked.loc[linked["included_analysis"]].drop(columns=["included_analysis"])
    return retained, audit
