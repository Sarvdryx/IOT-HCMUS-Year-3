# Nghiệp vụ giám sát: nhận dữ liệu edge, cài đặt ngưỡng, thiết bị, dashboard, lịch sử, cảnh báo.
import asyncio
import logging
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import Integer, cast, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings as app_settings
from app.core.monitoring_config import DISPLAY, USER_DEFAULTS, USER_LIMITS
from app.db.session import AsyncSessionLocal
from app.models.monitoring import Alert, Device, MonitorSettings, PostureReading
from app.models.user import User
from app.schemas.live import EdgeState
from app.schemas.monitoring import (
    DailySummary,
    DashboardData,
    DeviceRead,
    EdgeConfig,
    HourValue,
    MonitorSettingsRead,
    MonitorSettingsUpdate,
    PostureAlertRead,
    StatusSegment,
)
from app.services import mqtt, notify
from app.services.live_state import DeviceRuntime, live_store

logger = logging.getLogger(__name__)

SAVE_EVERY_S = 5.0
MQTT_EVERY_S = 2.0
ONLINE_S = 10.0
SEGMENT_GAP_S = 20.0
STALE_ALERT_S = 15.0
TRACKED_ALERTS = {"bad_posture", "too_close", "poor_environment", "slumped", "drowsy"}

ALERT_MESSAGE = {
    "bad_posture": "Ngồi sai tư thế (cúi đầu / gù lưng) kéo dài",
    "too_close": "Ngồi quá gần thiết bị",
    "poor_environment": "Môi trường kém: phòng thiếu ánh sáng",
    "slumped": "Nghi gục xuống bàn",
    "drowsy": "Có dấu hiệu buồn ngủ: gật gù nhiều lần trong một phút",
    "device_offline": "Mất kết nối thiết bị",
}
SETTING_FIELDS = list(MonitorSettingsUpdate.model_fields)
_bg_tasks: set[asyncio.Task] = set()


# Chạy coroutine nền và giữ tham chiếu tới khi xong.
def _bg(coro) -> None:
    task = asyncio.create_task(coro)
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)


# Đọc cài đặt của người dùng, tạo theo mặc định trong config nếu chưa có.
async def get_settings(db: AsyncSession, user_id: int) -> MonitorSettings:
    ms = await db.get(MonitorSettings, user_id)
    if ms is None:
        ms = MonitorSettings(user_id=user_id, **USER_DEFAULTS)
        db.add(ms)
        await db.flush()
        await db.refresh(ms)
    return ms


# Đổi model cài đặt thành schema trả về.
def settings_read(ms: MonitorSettings) -> MonitorSettingsRead:
    data = {f: getattr(ms, f) for f in SETTING_FIELDS}
    return MonitorSettingsRead(
        **data,
        baseline_neck_deg=ms.baseline_neck_deg,
        baseline_nose_rel=ms.baseline_nose_rel,
        calibrated_at=ms.calibrated_at,
        calibration_pending=ms.user_id in live_store.calibrate_req,
        telegram_enabled=bool(app_settings.TELEGRAM_BOT_TOKEN),
        email_enabled=app_settings.smtp_enabled,
        ntfy_server=app_settings.NTFY_SERVER,
        mqtt_enabled=mqtt.publisher.enabled,
        mqtt_connected=mqtt.publisher.connected,
        mqtt_broker=f"{app_settings.MQTT_HOST}:{app_settings.MQTT_PORT}" if app_settings.mqtt_enabled else "",
        mqtt_topic=mqtt.user_topic(ms.user_id) if app_settings.mqtt_enabled else "",
        limits=USER_LIMITS,
        display=DISPLAY,
    )


# Lưu cài đặt người dùng sửa.
async def update_settings(db: AsyncSession, user_id: int, data: MonitorSettingsUpdate) -> MonitorSettingsRead:
    ms = await get_settings(db, user_id)
    for f in SETTING_FIELDS:
        setattr(ms, f, getattr(data, f))
    await db.commit()
    await db.refresh(ms)
    return settings_read(ms)


# Đưa ngưỡng về mặc định, giữ hiệu chỉnh và kênh SOS.
async def reset_settings(db: AsyncSession, user_id: int) -> MonitorSettingsRead:
    ms = await get_settings(db, user_id)
    for f, v in USER_DEFAULTS.items():
        setattr(ms, f, v)
    await db.commit()
    await db.refresh(ms)
    return settings_read(ms)


# Bật hoặc tắt chế độ demo.
async def set_demo(db: AsyncSession, user_id: int, on: bool) -> MonitorSettingsRead:
    ms = await get_settings(db, user_id)
    ms.demo_mode = on
    await db.commit()
    await db.refresh(ms)
    return settings_read(ms)


# Dựng cài đặt gửi về edge worker.
def edge_config(ms: MonitorSettings | None) -> EdgeConfig:
    if ms is None:
        return EdgeConfig(owned=False)
    data = {f: getattr(ms, f) for f in EdgeConfig.model_fields if hasattr(ms, f)}
    return EdgeConfig(owned=True, **data, calibrate_id=live_store.calibrate_req.get(ms.user_id, 0),
                      buzzer_test_id=live_store.buzzer_test_req.get(ms.user_id, 0))


# Lấy hoặc tạo trạng thái trực tiếp của thiết bị.
async def _runtime(db: AsyncSession, edge_key: str) -> DeviceRuntime:
    rt = live_store.devices.get(edge_key)
    if rt is not None:
        return rt
    dev = await db.scalar(select(Device).where(Device.edge_key == edge_key))
    if dev is None:
        dev = Device(edge_key=edge_key, name=f"Thiết bị {edge_key}")
        db.add(dev)
        await db.commit()
        await db.refresh(dev)
    rt = DeviceRuntime(device_id=dev.id, device_uuid=str(dev.uuid), name=dev.name, owner_id=dev.owner_id)
    live_store.devices[edge_key] = rt
    return rt


# Đóng trong DB các cảnh báo đang mở của thiết bị, mốc kết thúc là lần cuối nhận dữ liệu.
async def _close_open(db: AsyncSession, rt: DeviceRuntime) -> None:
    ids = list(rt.open_alert_ids.values())
    rt.open_alert_ids.clear()
    rt.active_alerts.clear()
    if not ids:
        return
    end = func.greatest(Alert.started_at, rt.received_at or datetime.now(timezone.utc))
    await db.execute(update(Alert).where(Alert.id.in_(ids), Alert.ended_at.is_(None)).values(
        ended_at=end, duration_s=cast(func.extract("epoch", end - Alert.started_at), Integer)))


# Đóng mọi cảnh báo còn mở từ lần chạy trước của backend, mốc kết thúc là lần cuối thiết bị gửi dữ liệu.
async def close_orphan_alerts() -> int:
    async with AsyncSessionLocal() as db:
        res = await db.execute(text("""
            UPDATE alerts a
            SET ended_at = greatest(a.started_at, coalesce(d.last_seen_at, a.started_at)),
                duration_s = extract(epoch FROM greatest(a.started_at, coalesce(d.last_seen_at, a.started_at))
                                                - a.started_at)::int
            FROM devices d
            WHERE d.id = a.device_id AND a.ended_at IS NULL
        """))
        await db.commit()
        return res.rowcount or 0


# Đóng cảnh báo của các thiết bị đã ngừng gửi dữ liệu quá STALE_ALERT_S giây.
async def close_stale_alerts() -> None:
    now = time.monotonic()
    stale = [rt for rt in live_store.devices.values() if rt.open_alert_ids and now - rt.mono > STALE_ALERT_S]
    if not stale:
        return
    async with AsyncSessionLocal() as db:
        for rt in stale:
            await _close_open(db, rt)
        await db.commit()


# Cập nhật chủ và tên thiết bị trong bộ nhớ, đóng cảnh báo đang mở nếu thiết bị đổi chủ.
async def _refresh_owner(db: AsyncSession, device: Device) -> None:
    rt = live_store.devices.get(device.edge_key)
    if rt is None:
        return
    if rt.owner_id != device.owner_id:
        await _close_open(db, rt)
        await db.commit()
    rt.owner_id, rt.name = device.owner_id, device.name


# Danh sách thiết bị của người dùng và thiết bị chưa có chủ đang online.
async def list_devices(db: AsyncSession, user: User) -> list[DeviceRead]:
    rows = (await db.execute(
        select(Device, User.username).outerjoin(User, User.id == Device.owner_id)
        .where((Device.owner_id == user.id)
               | (Device.owner_id.is_(None) & ~Device.edge_key.startswith("demo-seed-")))
        .order_by(Device.id)
    )).all()
    out = []
    for dev, owner_name in rows:
        rt = live_store.devices.get(dev.edge_key)
        age = live_store.age(rt) if rt else None
        st = rt.state if rt else None
        online = st is not None and age is not None and age < ONLINE_S
        ms = await db.get(MonitorSettings, user.id) if dev.owner_id == user.id else None
        out.append(DeviceRead(
            id=str(dev.uuid), name=dev.name, owner_username=owner_name or "",
            status="online" if online else "offline",
            last_seen=(dev.last_seen_at or dev.created_at).isoformat(),
            camera={"resolution": "", "fps": round(st.fps) if st else 0},
            led=st.led if online else "off",
            buzzer_enabled=ms.buzzer_enabled if ms else True,
            sensors={"ultrasonic": online and st.distance_cm is not None, "camera": online,
                     "led": online and st.board_output, "buzzer": online and st.board_output},
            claimable=dev.owner_id is None, owned_by_me=dev.owner_id == user.id,
        ))
    return out


# Gán thiết bị chưa có chủ cho người dùng.
async def claim_device(db: AsyncSession, user: User, device_uuid: str) -> DeviceRead | None:
    dev = await db.scalar(select(Device).where(Device.uuid == device_uuid).with_for_update())
    if dev is None or dev.owner_id not in (None, user.id):
        return None
    dev.owner_id = user.id
    await get_settings(db, user.id)
    await db.commit()
    await _refresh_owner(db, dev)
    return next(d for d in await list_devices(db, user) if d.id == device_uuid)


# Bỏ chủ của thiết bị.
async def release_device(db: AsyncSession, user: User, device_uuid: str) -> bool:
    dev = await db.scalar(select(Device).where(Device.uuid == device_uuid, Device.owner_id == user.id))
    if dev is None:
        return False
    dev.owner_id = None
    await db.commit()
    await _refresh_owner(db, dev)
    return True


# Đổi tên thiết bị.
async def rename_device(db: AsyncSession, user: User, device_uuid: str, name: str) -> bool:
    dev = await db.scalar(select(Device).where(Device.uuid == device_uuid, Device.owner_id == user.id))
    if dev is None:
        return False
    dev.name = name
    await db.commit()
    await _refresh_owner(db, dev)
    return True


# Đẩy trạng thái lên MQTT khi đổi trạng thái hoặc mỗi 2 giây, và đẩy ngay cảnh báo bắt đầu/kết thúc.
def _publish_mqtt(rt: DeviceRuntime, state: EdgeState, user_id: int,
                  started: list[str], ended: list[str], now: float) -> None:
    if not mqtt.publisher.enabled:
        return
    key = mqtt.user_key(user_id)
    at = datetime.now(timezone.utc).isoformat()
    for event, kinds in (("start", started), ("end", ended)):
        for kind in kinds:
            mqtt.publisher.publish(f"{key}/alert", {
                "event": event, "type": kind, "message": ALERT_MESSAGE.get(kind, kind),
                "device": rt.name, "at": at,
            }, qos=1)
    if state.status == rt.last_mqtt_status and now - rt.last_mqtt < MQTT_EVERY_S:
        return
    rt.last_mqtt, rt.last_mqtt_status = now, state.status
    mqtt.publisher.publish(f"{key}/status", state.status, retain=True)
    mqtt.publisher.publish(f"{key}/state", {
        "status": state.status,
        "led": state.led,
        "neck_angle_deg": round(state.neck_angle_deg, 1) if state.ear_in_frame and state.neck_angle_deg is not None else None,
        "distance_cm": round(state.distance_cm) if state.distance_cm is not None else None,
        "alerts": sorted(rt.active_alerts),
        "device": rt.name,
        "at": at,
    }, retain=True)


# Xử lý một trạng thái từ edge: lưu cảnh báo, bản ghi 5 giây, SOS, hiệu chỉnh.
async def ingest(db: AsyncSession, state: EdgeState) -> EdgeConfig:
    rt = await _runtime(db, state.device_key)
    live_store.put(rt, state)
    now = time.monotonic()
    if now - rt.last_seen_written > 10:
        rt.last_seen_written = now
        await db.execute(update(Device).where(Device.id == rt.device_id).values(last_seen_at=func.now()))

    if rt.owner_id is None:
        await db.commit()
        return EdgeConfig(owned=False)
    user_id = rt.owner_id
    ms = await get_settings(db, user_id)

    cal = state.calibration
    if cal is not None:
        if cal.ok:
            ms.baseline_neck_deg, ms.baseline_nose_rel = cal.neck_deg, cal.nose_rel
            ms.calibrated_at = datetime.now(timezone.utc)
        if live_store.calibrate_req.get(user_id) == cal.id or cal.ok:
            live_store.calibrate_req.pop(user_id, None)

    active = {a for a in state.active_alerts if a in TRACKED_ALERTS}
    started, ended = sorted(active - rt.active_alerts), sorted(rt.active_alerts - active)
    for kind in started:
        alert = Alert(device_id=rt.device_id, user_id=user_id, type=kind)
        db.add(alert)
        await db.flush()
        rt.open_alert_ids[kind] = alert.id
    for kind in ended:
        alert_id = rt.open_alert_ids.pop(kind, None)
        if alert_id is not None:
            await db.execute(update(Alert).where(Alert.id == alert_id).values(
                ended_at=func.now(),
                duration_s=cast(func.extract("epoch", func.now() - Alert.started_at), Integer)))
    rt.active_alerts = active
    _publish_mqtt(rt, state, user_id, started, ended, now)

    if state.sos:
        alert_id = rt.open_alert_ids.get("slumped")
        if alert_id is not None:
            await db.execute(update(Alert).where(Alert.id == alert_id).values(sos_sent=True))
        user = await db.get(User, user_id)
        _bg(notify.send_sos(user_id=user_id, user_name=user.full_name or user.username, device_name=rt.name,
                            when=datetime.now(timezone.utc), email=ms.sos_email, hold_s=round(ms.slump_sos_s),
                            telegram_chat_id=ms.sos_telegram_chat_id, ntfy_topic=ms.sos_ntfy_topic))

    if now - rt.last_saved >= SAVE_EVERY_S:
        rt.last_saved = now
        db.add(PostureReading(
            device_id=rt.device_id, user_id=user_id, status=state.status,
            neck_angle_deg=state.neck_angle_deg if state.ear_in_frame else None,
            nose_rel=state.nose_rel, shoulder_tilt_deg=state.shoulder_tilt_deg,
            brightness=state.brightness, confidence=state.confidence, distance_cm=state.distance_cm,
            led=state.led,
        ))
    config = edge_config(ms)
    await db.commit()
    return config


# Múi giờ hiển thị.
def _tz() -> str:
    return app_settings.APP_TIMEZONE


# Tổng hợp tư thế theo ngày.
async def _daily(db: AsyncSession, user_id: int, days: int) -> list[DailySummary]:
    tz = _tz()
    rows = (await db.execute(text("""
        WITH d AS (
          SELECT generate_series((now() AT TIME ZONE :tz)::date - (:days - 1), (now() AT TIME ZONE :tz)::date, '1 day')::date AS day
        ),
        r AS (
          SELECT (ts AT TIME ZONE :tz)::date AS day,
                 count(*) FILTER (WHERE status = 'good') AS good,
                 count(*) FILTER (WHERE status IN ('bad', 'slumped')) AS bad,
                 count(*) FILTER (WHERE status IN ('no_person', 'unknown')) AS away,
                 avg(neck_angle_deg) AS neck
          FROM posture_readings
          WHERE user_id = :uid AND ts >= now() - make_interval(days => :days + 1)
          GROUP BY 1
        ),
        a AS (
          SELECT (started_at AT TIME ZONE :tz)::date AS day, count(*) AS n
          FROM alerts WHERE user_id = :uid AND started_at >= now() - make_interval(days => :days + 1)
          GROUP BY 1
        )
        SELECT d.day, coalesce(r.good, 0), coalesce(r.bad, 0), coalesce(r.away, 0), r.neck, coalesce(a.n, 0)
        FROM d LEFT JOIN r ON r.day = d.day LEFT JOIN a ON a.day = d.day ORDER BY d.day
    """), {"tz": tz, "uid": user_id, "days": days})).all()
    out = []
    for day, good, bad, away, neck, n_alerts in rows:
        to_min = SAVE_EVERY_S / 60
        score = round(100 * good / (good + bad)) if good + bad else 0
        out.append(DailySummary(
            date=day.isoformat(), score=score, good_minutes=round(good * to_min, 1),
            bad_minutes=round(bad * to_min, 1), away_minutes=round(away * to_min, 1),
            alerts=int(n_alerts), avg_neck_angle_deg=round(float(neck), 1) if neck is not None else 0,
        ))
    return out


# Dữ liệu trang Lịch sử; compare=True trả thêm kỳ trước liền kề (gấp đôi số ngày).
async def history(db: AsyncSession, user_id: int, days: int, compare: bool = False) -> list[DailySummary]:
    return await _daily(db, user_id, days * 2 if compare else days)


# Đổi trạng thái lưu trữ thành trạng thái hiển thị.
def _ui_status(s: str) -> str:
    return "good" if s == "good" else "bad" if s in ("bad", "slumped") else "away"


# Dựng dòng thời gian trạng thái trong một ngày (mặc định hôm nay).
async def _timeline(db: AsyncSession, user_id: int, day: date | None = None) -> list[StatusSegment]:
    rows = (await db.execute(text("""
        SELECT ts, status FROM posture_readings
        WHERE user_id = :uid AND (ts AT TIME ZONE :tz)::date = coalesce(CAST(:day AS date), (now() AT TIME ZONE :tz)::date)
        ORDER BY ts
    """), {"uid": user_id, "tz": _tz(), "day": day})).all()
    segs: list[StatusSegment] = []
    cur_start = cur_end = cur_status = None
    for ts, status in rows:
        st = _ui_status(status)
        if cur_status == st and (ts - cur_end).total_seconds() <= SEGMENT_GAP_S:
            cur_end = ts
            continue
        if cur_status is not None:
            segs.append(StatusSegment(start=cur_start.isoformat(), end=cur_end.isoformat(), status=cur_status))
        cur_start = cur_end = ts
        cur_status = st
    if cur_status is not None:
        end = cur_end + timedelta(seconds=SAVE_EVERY_S)
        segs.append(StatusSegment(start=cur_start.isoformat(), end=end.isoformat(), status=cur_status))
    return segs


# Góc cổ trung bình theo giờ.
async def _hourly_neck(db: AsyncSession, user_id: int) -> list[HourValue]:
    rows = dict((await db.execute(text("""
        SELECT extract(hour FROM ts AT TIME ZONE :tz)::int, avg(neck_angle_deg)
        FROM posture_readings
        WHERE user_id = :uid AND (ts AT TIME ZONE :tz)::date = (now() AT TIME ZONE :tz)::date
        GROUP BY 1
    """), {"uid": user_id, "tz": _tz()})).all())
    return [HourValue(hour=h, value=round(float(rows[h]), 1) if rows.get(h) is not None else None) for h in range(24)]


# Đổi model cảnh báo thành schema trả về.
def _alert_read(a: Alert, device_uuid: str) -> PostureAlertRead:
    if a.duration_s is not None:
        dur = a.duration_s
    else:
        dur = int((datetime.now(timezone.utc) - a.started_at).total_seconds())
    return PostureAlertRead(
        id=str(a.uuid), ts=a.started_at.isoformat(), type=a.type,
        message=ALERT_MESSAGE.get(a.type, a.type) + ("" if a.ended_at or a.type == "device_offline" else " (đang diễn ra)"),
        duration_seconds=max(0, dur), device_id=device_uuid, acknowledged=a.acknowledged, sos_sent=a.sos_sent,
    )


# Danh sách cảnh báo gần đây.
async def alerts(db: AsyncSession, user_id: int, limit: int = 200) -> list[PostureAlertRead]:
    rows = (await db.execute(
        select(Alert, Device.uuid).join(Device, Device.id == Alert.device_id)
        .where(Alert.user_id == user_id).order_by(Alert.started_at.desc()).limit(limit)
    )).all()
    return [_alert_read(a, str(dev_uuid)) for a, dev_uuid in rows]


# Cảnh báo bắt đầu trong khoảng thời gian, cũ trước.
async def alerts_between(db: AsyncSession, user_id: int, start: datetime, end: datetime) -> list[PostureAlertRead]:
    rows = (await db.execute(
        select(Alert, Device.uuid).join(Device, Device.id == Alert.device_id)
        .where(Alert.user_id == user_id, Alert.started_at >= start, Alert.started_at < end)
        .order_by(Alert.started_at)
    )).all()
    return [_alert_read(a, str(dev_uuid)) for a, dev_uuid in rows]


# Cảnh báo của một ngày theo giờ địa phương, mới trước.
async def alerts_on(db: AsyncSession, user_id: int, day: date) -> list[PostureAlertRead]:
    start = datetime.combine(day, datetime.min.time(), ZoneInfo(app_settings.APP_TIMEZONE))
    return list(reversed(await alerts_between(db, user_id, start, start + timedelta(days=1))))


# Số cảnh báo và số chưa xem theo từng ngày trong khoảng [start, end].
async def alert_days(db: AsyncSession, user_id: int, start: date, end: date) -> list[dict]:
    rows = (await db.execute(text("""
        SELECT (started_at AT TIME ZONE :tz)::date AS d, count(*), count(*) FILTER (WHERE NOT acknowledged)
        FROM alerts
        WHERE user_id = :uid AND (started_at AT TIME ZONE :tz)::date BETWEEN :start AND :end
        GROUP BY 1 ORDER BY 1
    """), {"tz": app_settings.APP_TIMEZONE, "uid": user_id, "start": start, "end": end})).all()
    return [{"date": d.isoformat(), "count": n, "unread": u} for d, n, u in rows]


# Đánh dấu đã xem cảnh báo.
async def ack_alerts(db: AsyncSession, user_id: int, alert_uuid: str | None) -> int:
    q = update(Alert).where(Alert.user_id == user_id, Alert.acknowledged.is_(False))
    if alert_uuid:
        q = q.where(Alert.uuid == alert_uuid)
    res = await db.execute(q.values(acknowledged=True))
    await db.commit()
    return res.rowcount or 0


# Dữ liệu trang Dashboard.
async def dashboard(db: AsyncSession, user: User) -> DashboardData:
    week = await _daily(db, user.id, 7)
    devices = [d for d in await list_devices(db, user) if d.owned_by_me]
    devices.sort(key=lambda d: d.status != "online")
    return DashboardData(
        today=week[-1], week=week, timeline=await _timeline(db, user.id),
        hourly_neck_angle=await _hourly_neck(db, user.id),
        device=devices[0] if devices else None,
        recent_alerts=(await alerts(db, user.id, 5)),
    )
