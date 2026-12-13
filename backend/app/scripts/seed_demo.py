# Sinh dữ liệu mẫu nhiều ngày cho posture_readings, alerts và focus_sessions để demo trang Phân tích.
from __future__ import annotations

import argparse
import asyncio
import math
import random
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, insert, or_, select

from app.core.config import settings
from app.core.monitoring_config import POMODORO
from app.db.session import AsyncSessionLocal
from app.models.monitoring import Alert, Device, FocusSession, PostureReading
from app.models.user import User

STEP_S = 5
HOLD_S = 10
DEMO_PREFIX = "demo-seed-"
BATCH = 5000
POMODORO_SHARE = 0.65


# Tên thiết bị mẫu của người dùng.
def edge_key(user_id: int) -> str:
    return f"{DEMO_PREFIX}{user_id}"


# Mô phỏng một ngày ngồi của một người dùng.
class DaySim:
    # Khởi tạo bộ sinh ngẫu nhiên và danh sách kết quả.
    def __init__(self, rng: random.Random, zone: ZoneInfo, progress: float) -> None:
        self.rng = rng
        self.zone = zone
        self.progress = progress
        self.readings: list[dict] = []
        self.alerts: list[dict] = []
        self.focus: list[dict] = []

    # Thêm một cảnh báo mẫu.
    def alert(self, kind: str, start: datetime, end: datetime, **extra) -> None:
        self.alerts.append({"type": kind, "started_at": start, "ended_at": end,
                            "duration_s": max(0, int((end - start).total_seconds())), **extra})

    # Xác suất ngồi sai đủ lâu để sinh cảnh báo trong mỗi bước 5 giây.
    def bad_rate(self, local: datetime, into_s: float) -> float:
        base = 0.0065 - 0.002 * self.progress
        h = local.hour + local.minute / 60
        hour_f = 1.7 if 13.5 <= h < 16.5 else 1.35 if h >= 21 else 1.0
        fatigue = 1 + 1.6 * min(into_s / 2700, 1.5)
        return base * hour_f * fatigue

    # Xác suất cúi xuống ngắn chưa đủ sinh cảnh báo.
    def dip_rate(self, into_s: float) -> float:
        return 0.06 * (1 + 0.8 * min(into_s / 2700, 1.5))

    # Số bước của một lần ngồi sai, gồm thời gian chờ đèn đỏ và thời gian phản ứng.
    def fix_steps(self) -> int:
        react = self.rng.expovariate(1 / (38 - 22 * self.progress))
        return max(1, round((HOLD_S + react) / STEP_S))

    # Phủ các phiên Pomodoro lên một lần ngồi, phần cuối ngắn hơn thì là phiên dở dang.
    def pomodoro(self, t0: datetime, minutes: float) -> None:
        focus_min, break_min = self.rng.choice(POMODORO["presets"])
        at = 0.0
        while minutes - at >= POMODORO["focus_min"]:
            actual = min(focus_min, minutes - at)
            start = t0 + timedelta(minutes=at)
            self.focus.append({"started_at": start, "ended_at": start + timedelta(minutes=actual),
                               "planned_min": float(focus_min), "actual_min": round(actual, 1),
                               "completed": actual >= focus_min * POMODORO["complete_ratio"]})
            at += focus_min + break_min

    # Sinh dữ liệu cho một phiên ngồi.
    def session(self, t0: datetime, minutes: float) -> None:
        rng = self.rng
        n = int(minutes * 60 / STEP_S)
        local0 = t0.astimezone(self.zone)
        evening = local0.hour >= 19
        dark = evening and rng.random() < 0.25
        dark_from = rng.randrange(n // 3, max(n // 3 + 1, n - 30)) if dark else -1
        dark_len = rng.randint(12, 40)
        close_from = rng.randrange(0, max(1, n - 30)) if rng.random() < 0.45 else -1
        close_len = rng.randint(4, 18)
        late = local0.hour >= 21
        nod_at = sorted(rng.sample(range(n), k=min(n, 4))) if late and rng.random() < 0.5 else []
        slump_from = rng.randrange(n // 2, n - 10) if late and n > 40 and rng.random() < 0.08 else -1

        bad_left = 0
        bad_start: int | None = None
        for i in range(n):
            ts = t0 + timedelta(seconds=i * STEP_S)
            local = ts.astimezone(self.zone)
            into = i * STEP_S
            if bad_left == 0 and rng.random() < self.bad_rate(local, into):
                bad_left = self.fix_steps()
                bad_start = i
            elif bad_left == 0 and rng.random() < self.dip_rate(into):
                bad_left = rng.choice([1, 1, 2])
                bad_start = i
            slumped = 0 <= slump_from <= i < slump_from + 9
            status = "slumped" if slumped else "bad" if bad_left else "good"
            if bad_left:
                bad_left -= 1
                if bad_left == 0 and bad_start is not None and (i + 1 - bad_start) * STEP_S > HOLD_S:
                    self.alert("bad_posture", t0 + timedelta(seconds=bad_start * STEP_S + HOLD_S),
                               t0 + timedelta(seconds=(i + 1) * STEP_S))
            close = 0 <= close_from <= i < close_from + close_len
            is_dark = 0 <= dark_from <= i < dark_from + dark_len
            bright = (rng.uniform(18, 34) if is_dark else rng.uniform(55, 95) if evening
                      else rng.uniform(110, 170))
            bad = status != "good"
            self.readings.append({
                "ts": ts, "status": status,
                "neck_angle_deg": round(rng.gauss(40 if bad else 13, 5), 1),
                "nose_rel": round(rng.gauss(-0.08 if bad else -0.5, 0.06), 3),
                "shoulder_tilt_deg": round(abs(rng.gauss(7 if bad else 3, 2)), 1),
                "brightness": round(bright, 1), "confidence": round(rng.uniform(0.55, 0.7) if is_dark
                                                                    else rng.uniform(0.85, 0.98), 3),
                "distance_cm": round(rng.uniform(36, 47) if close else rng.gauss(62, 6), 1),
                "led": "red" if bad or close else "yellow" if is_dark else "green",
            })

        # Khoảng thời gian cảnh báo của một đoạn, tính sau thời gian chờ.
        def span(a: int, length: int, hold: int = HOLD_S) -> tuple[datetime, datetime]:
            return (t0 + timedelta(seconds=a * STEP_S + hold), t0 + timedelta(seconds=(a + length) * STEP_S))

        if close_from >= 0 and close_len * STEP_S > HOLD_S:
            self.alert("too_close", *span(close_from, close_len))
        if dark_from >= 0 and dark_len * STEP_S > HOLD_S:
            self.alert("poor_environment", *span(dark_from, dark_len))
        if slump_from >= 0:
            self.alert("slumped", *span(slump_from, 9), sos_sent=False)
        if rng.random() < POMODORO_SHARE:
            self.pomodoro(t0, minutes)
        if len(nod_at) >= 3:
            self.alert("drowsy", t0 + timedelta(seconds=nod_at[2] * STEP_S),
                       t0 + timedelta(seconds=min(n, nod_at[-1] + 24) * STEP_S))

    # Sinh dữ liệu cho cả ngày.
    def day(self, d: date, until: datetime) -> None:
        rng = self.rng
        weekend = d.weekday() >= 5
        slots = [(8.0, 11.0), (13.3, 16.5), (19.5, 22.2)]
        k = rng.choice([0, 1, 1, 2]) if weekend else rng.choice([2, 3, 3, 3])
        for lo, hi in sorted(rng.sample(slots, k)):
            h = rng.uniform(lo, hi)
            start = datetime.combine(d, time(int(h), int(h % 1 * 60)), self.zone)
            minutes = min(95.0, max(12.0, rng.lognormvariate(math.log(38), 0.45)))
            parts = [minutes] if rng.random() < 0.6 or minutes < 40 else [minutes * 0.55, minutes * 0.45]
            for m in parts:
                end = start + timedelta(minutes=m)
                if end > until:
                    m = (until - start).total_seconds() / 60
                if m >= 2:
                    self.session(start, m)
                start = end + timedelta(minutes=rng.uniform(4, 12))


# Tìm người dùng theo username hoặc email.
async def resolve_user(db, who: str) -> User:
    user = await db.scalar(select(User).where(or_(User.username == who, User.email == who.lower())))
    if user is None:
        raise SystemExit(f"No account with username or email '{who}'.")
    return user


# Đọc tham số, xóa dữ liệu cũ và ghi dữ liệu mẫu.
async def main(who: str, days: int, clear: bool, seed: int) -> None:
    zone = ZoneInfo(settings.APP_TIMEZONE)
    async with AsyncSessionLocal() as db:
        user = await resolve_user(db, who)
        removed = (await db.execute(delete(Device).where(Device.edge_key == edge_key(user.id)))).rowcount
        await db.commit()
        if clear:
            print(f"Removed the sample data of {user.username}." if removed else "No sample data to remove.")
            return

        device = Device(edge_key=edge_key(user.id), name="Dữ liệu mẫu (demo)", owner_id=user.id)
        db.add(device)
        await db.flush()

        rng = random.Random(seed)
        now = datetime.now(zone)
        first = now.date() - timedelta(days=days - 1)
        readings = alerts = focus_n = 0
        for i in range(days):
            d = first + timedelta(days=i)
            sim = DaySim(rng, zone, i / max(1, days - 1))
            sim.day(d, until=now - timedelta(minutes=1))
            rows = [{**r, "device_id": device.id, "user_id": user.id} for r in sim.readings]
            for j in range(0, len(rows), BATCH):
                await db.execute(insert(PostureReading), rows[j:j + BATCH])
            old = d < now.date() - timedelta(days=1)
            arows = [{"device_id": device.id, "user_id": user.id, "acknowledged": old and rng.random() < 0.7,
                      "sos_sent": False, **a} for a in sim.alerts]
            if arows:
                await db.execute(insert(Alert), arows)
            frows = [{"user_id": user.id, "device_id": device.id, **f} for f in sim.focus]
            if frows:
                await db.execute(insert(FocusSession), frows)
            readings += len(rows)
            alerts += len(arows)
            focus_n += len(frows)
        await db.commit()
        print(f"Seeded {readings} readings ({readings * STEP_S / 3600:.1f} h of sitting), {alerts} alerts and {focus_n} focus sessions "
              f"over {days} days for {user.username} on device '{device.name}'.\n"
              f"Remove with: python -m app.scripts.seed_demo --user {user.username} --clear")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--user", required=True, help="username or email of the account")
    p.add_argument("--days", type=int, default=56,
                   help="days of history, ending today (1-120); 56 lets the 7 and 30 day views compare "
                        "with the period before")
    p.add_argument("--clear", action="store_true", help="only remove the sample data")
    p.add_argument("--seed", type=int, default=6, help="random seed (same seed = same data)")
    a = p.parse_args()
    if not 1 <= a.days <= 120:
        p.error("--days must be between 1 and 120")
    asyncio.run(main(a.user, a.days, a.clear, a.seed))
