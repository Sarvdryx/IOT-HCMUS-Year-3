"""Analytics page (History -> Phân tích). Mirrors AnalyticsData in frontend/src/types/iot.ts."""

from typing import Literal

from pydantic import BaseModel


class AlertTypeStat(BaseModel):
    """One row of the alert summary table: this period vs the period before it."""

    type: str
    count: int
    prev_count: int
    total_s: int
    avg_s: float | None
    max_s: int | None
    ack_rate: float | None          # 0..1, share of alerts the user opened


class FixTimePoint(BaseModel):
    date: str
    avg_s: float | None


class FixTime(BaseModel):
    """How long the user takes to sit properly again after the red LED (bad posture, too close)."""

    avg_s: float | None
    median_s: float | None
    prev_avg_s: float | None
    samples: int
    by_day: list[FixTimePoint]


class HeatCell(BaseModel):
    weekday: int                    # 0 = Monday
    hour: int                       # 0..23, local time
    bad_ratio: float                # 0..1 of the time seated
    minutes: float                  # time seated in this cell over the period


class Sessions(BaseModel):
    """A session = seated without a break longer than 2 minutes."""

    count: int
    per_day: float | None           # over the days that have at least one session
    avg_min: float | None
    longest_min: float | None
    over_limit: int                 # longer than the user's sitting limit
    limit_min: float
    breaks_per_day: float | None


class FatigueBucket(BaseModel):
    label: str                      # "0–15 phút", ...
    bad_ratio: float | None
    minutes: float


class Insight(BaseModel):
    tone: Literal["good", "bad", "neutral"]
    text: str


class AnalyticsData(BaseModel):
    days: int
    start: str                      # first day of the period (local date)
    alerts_by_type: list[AlertTypeStat]
    fix_time: FixTime
    heatmap: list[HeatCell]
    sessions: Sessions
    fatigue: list[FatigueBucket]
    insights: list[Insight]
