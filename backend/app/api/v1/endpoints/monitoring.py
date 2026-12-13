# Endpoint giám sát: thiết bị, servo, dashboard, lịch sử, phân tích, phiên Pomodoro, dữ liệu gốc, cảnh báo, cài đặt ngưỡng.
import uuid
from datetime import date, datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession
from app.schemas.analytics import AnalyticsData
from app.schemas.raw_data import AlertRow, ReadingPage
from app.schemas.monitoring import (
    AlertDay,
    DailySummary,
    DashboardData,
    DayDetail,
    DemoToggle,
    DayFocus,
    DeviceRead,
    FocusSessionCreate,
    FocusSessionRead,
    MessageOut,
    MonitorSettingsRead,
    MonitorSettingsUpdate,
    PostureAlertRead,
    ServoAngles,
    ServoMove,
)
from app.services import analytics, focus, monitoring, mqtt, notify, raw_data, servo
from app.services.live_state import live_store

router = APIRouter(tags=["monitoring"])
RANGE_DAYS = {"week": 7, "month": 30, "quarter": 90}


# Dữ liệu đổi tên thiết bị.
class DeviceRename(BaseModel):
    name: str = Field(min_length=1, max_length=100)


# Danh sách thiết bị của người dùng và thiết bị chưa có chủ đang online.
@router.get("/devices", response_model=list[DeviceRead])
async def my_devices(user: CurrentUser, db: DbSession) -> list[DeviceRead]:
    return await monitoring.list_devices(db, user)


# Nhận một thiết bị chưa có chủ.
@router.post("/devices/{device_id}/claim", response_model=DeviceRead)
async def claim(device_id: uuid.UUID, user: CurrentUser, db: DbSession) -> DeviceRead:
    dev = await monitoring.claim_device(db, user, str(device_id))
    if dev is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Thiết bị không tồn tại hoặc đã thuộc tài khoản khác")
    return dev


# Bỏ quyền sở hữu thiết bị.
@router.post("/devices/{device_id}/release", response_model=MessageOut)
async def release(device_id: uuid.UUID, user: CurrentUser, db: DbSession) -> MessageOut:
    if not await monitoring.release_device(db, user, str(device_id)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy thiết bị của bạn")
    return MessageOut(message="Đã gỡ thiết bị khỏi tài khoản")


# Đổi tên thiết bị.
@router.patch("/devices/{device_id}", response_model=MessageOut)
async def rename(device_id: uuid.UUID, body: DeviceRename, user: CurrentUser, db: DbSession) -> MessageOut:
    if not await monitoring.rename_device(db, user, str(device_id), body.name.strip()):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy thiết bị của bạn")
    return MessageOut(message="Đã đổi tên thiết bị")


# Góc hiện tại của hai servo.
@router.get("/devices/{device_id}/servo", response_model=ServoAngles)
async def servo_angles(device_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ServoAngles:
    return await servo.control(db, user.id, str(device_id))


# Gửi lệnh xoay servo tới ESP32-CAM.
@router.post("/devices/{device_id}/servo", response_model=ServoAngles)
async def move_servo(device_id: uuid.UUID, body: ServoMove, user: CurrentUser, db: DbSession) -> ServoAngles:
    return await servo.control(db, user.id, str(device_id), body)


# Số liệu tổng quan cho trang Dashboard.
@router.get("/posture/dashboard", response_model=DashboardData)
async def dashboard(user: CurrentUser, db: DbSession) -> DashboardData:
    return await monitoring.dashboard(db, user)


# Thống kê tư thế theo ngày cho trang Lịch sử.
@router.get("/posture/history", response_model=list[DailySummary])
async def history(user: CurrentUser, db: DbSession,
                  range: Annotated[Literal["week", "month", "quarter"], Query()] = "week",  # noqa: A002
                  compare: bool = False) -> list[DailySummary]:
    return await monitoring.history(db, user.id, RANGE_DAYS[range], compare)


# Dòng thời gian và cảnh báo của một ngày.
@router.get("/posture/day", response_model=DayDetail)
async def posture_day(user: CurrentUser, db: DbSession, day: Annotated[date, Query(alias="date")]) -> DayDetail:
    return await analytics.day_detail(db, user.id, day)


# Số liệu phân tích chuyên sâu trong một khoảng ngày.
@router.get("/posture/analytics", response_model=AnalyticsData)
async def posture_analytics(user: CurrentUser, db: DbSession,
                            range: Annotated[Literal["week", "month", "quarter"], Query()] = "week",  # noqa: A002
                            ) -> AnalyticsData:
    return await analytics.analytics(db, user.id, RANGE_DAYS[range])


# Ghi một phiên tập trung Pomodoro vừa kết thúc.
@router.post("/focus-sessions", response_model=FocusSessionRead, status_code=status.HTTP_201_CREATED)
async def create_focus_session(body: FocusSessionCreate, user: CurrentUser, db: DbSession) -> FocusSessionRead:
    return await focus.record(db, user.id, body)


# Các phiên tập trung của một ngày, mặc định là hôm nay.
@router.get("/focus-sessions", response_model=DayFocus)
async def list_focus_sessions(user: CurrentUser, db: DbSession,
                              day: Annotated[date | None, Query(alias="date")] = None) -> DayFocus:
    result = await focus.day(db, user.id, day or analytics.today())
    await db.commit()
    return result


# Bản ghi tư thế gốc của một ngày, phân trang và lọc theo trạng thái.
@router.get("/raw/readings", response_model=ReadingPage)
async def raw_readings(user: CurrentUser, db: DbSession, day: Annotated[date, Query(alias="date")],
                       status_: Annotated[Literal["good", "bad", "slumped", "no_person", "unknown"] | None,
                                          Query(alias="status")] = None,
                       offset: Annotated[int, Query(ge=0)] = 0,
                       limit: Annotated[int, Query(ge=1, le=500)] = 100) -> ReadingPage:
    page = await raw_data.readings(db, user.id, day, status_, offset, limit)
    await db.commit()
    return page


# Toàn bộ bản ghi tư thế gốc của một ngày dạng CSV.
@router.get("/raw/readings.csv")
async def raw_readings_csv(user: CurrentUser, db: DbSession, day: Annotated[date, Query(alias="date")]) -> Response:
    body = await raw_data.readings_csv(db, user.id, day)
    await db.commit()
    return Response(content=body, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="readings-{day.isoformat()}.csv"'})


# Cảnh báo gốc của một ngày, đủ mọi cột.
@router.get("/raw/alerts", response_model=list[AlertRow])
async def raw_alerts(user: CurrentUser, db: DbSession, day: Annotated[date, Query(alias="date")]) -> list[AlertRow]:
    rows = await raw_data.alerts(db, user.id, day)
    await db.commit()
    return rows


# Danh sách cảnh báo gần đây.
@router.get("/alerts", response_model=list[PostureAlertRead])
async def list_alerts(user: CurrentUser, db: DbSession,
                      limit: Annotated[int, Query(ge=1, le=500)] = 200,
                      day: Annotated[date | None, Query(alias="date")] = None) -> list[PostureAlertRead]:
    if day:
        return await monitoring.alerts_on(db, user.id, day)
    return await monitoring.alerts(db, user.id, limit)


# Số cảnh báo theo ngày trong một khoảng, cho lịch cảnh báo.
@router.get("/alerts/days", response_model=list[AlertDay])
async def alert_days(user: CurrentUser, db: DbSession,
                     start: Annotated[date, Query(alias="from")],
                     end: Annotated[date, Query(alias="to")]) -> list[AlertDay]:
    if (end - start).days > 400:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Khoảng ngày quá dài")
    return [AlertDay(**r) for r in await monitoring.alert_days(db, user.id, start, end)]


# Đánh dấu đã xem mọi cảnh báo.
@router.post("/alerts/ack-all", response_model=MessageOut)
async def ack_all(user: CurrentUser, db: DbSession) -> MessageOut:
    n = await monitoring.ack_alerts(db, user.id, None)
    return MessageOut(message=f"Đã đánh dấu {n} cảnh báo")


# Đánh dấu đã xem một cảnh báo.
@router.post("/alerts/{alert_id}/ack", response_model=MessageOut)
async def ack_one(alert_id: uuid.UUID, user: CurrentUser, db: DbSession) -> MessageOut:
    await monitoring.ack_alerts(db, user.id, str(alert_id))
    return MessageOut(message="Đã đánh dấu đã xem")


# Đọc cài đặt ngưỡng của người dùng.
@router.get("/settings/monitoring", response_model=MonitorSettingsRead)
async def get_settings(user: CurrentUser, db: DbSession) -> MonitorSettingsRead:
    ms = await monitoring.get_settings(db, user.id)
    await db.commit()
    return monitoring.settings_read(ms)


# Lưu cài đặt ngưỡng của người dùng.
@router.put("/settings/monitoring", response_model=MonitorSettingsRead)
async def put_settings(body: MonitorSettingsUpdate, user: CurrentUser, db: DbSession) -> MonitorSettingsRead:
    return await monitoring.update_settings(db, user.id, body)


# Đưa ngưỡng về mặc định.
@router.post("/settings/monitoring/reset", response_model=MonitorSettingsRead)
async def reset_settings(user: CurrentUser, db: DbSession) -> MonitorSettingsRead:
    return await monitoring.reset_settings(db, user.id)


# Bật hoặc tắt chế độ demo tua nhanh thời gian ngồi.
@router.put("/settings/monitoring/demo", response_model=MonitorSettingsRead)
async def set_demo(body: DemoToggle, user: CurrentUser, db: DbSession) -> MonitorSettingsRead:
    return await monitoring.set_demo(db, user.id, body.demo_mode)


# Yêu cầu edge worker hiệu chỉnh tư thế chuẩn.
@router.post("/settings/monitoring/calibrate", response_model=MessageOut, status_code=status.HTTP_202_ACCEPTED)
async def calibrate(user: CurrentUser, db: DbSession) -> MessageOut:
    rt = live_store.for_user(user.id)
    if rt is None or rt.owner_id != user.id or live_store.age(rt) is None or live_store.age(rt) > 5:
        raise HTTPException(status.HTTP_409_CONFLICT, "Thiết bị của bạn chưa trực tuyến, không hiệu chỉnh được")
    live_store.request_calibration(user.id)
    return MessageOut(message="Ngồi thẳng trong 5 giây để hiệu chỉnh")


# Yêu cầu edge worker cho còi kêu thử.
@router.post("/settings/monitoring/buzzer-test", response_model=MessageOut, status_code=status.HTTP_202_ACCEPTED)
async def buzzer_test(user: CurrentUser, db: DbSession) -> MessageOut:
    rt = live_store.for_user(user.id)
    if rt is None or rt.owner_id != user.id or live_store.age(rt) is None or live_store.age(rt) > 5:
        raise HTTPException(status.HTTP_409_CONFLICT, "Thiết bị của bạn chưa trực tuyến, không thử còi được")
    ms = await monitoring.get_settings(db, user.id)
    await db.commit()
    if not ms.buzzer_enabled:
        raise HTTPException(status.HTTP_409_CONFLICT, "Còi chíp đang tắt. Bật còi rồi thử lại")
    live_store.request_buzzer_test(user.id)
    return MessageOut(message="Đã gửi lệnh thử còi, còi sẽ bíp trong 2 giây")


# Gửi tin xác nhận tới các kênh cảnh báo khẩn cấp đã cấu hình.
@router.post("/settings/monitoring/sos-test", response_model=MessageOut)
async def sos_test(user: CurrentUser, db: DbSession) -> MessageOut:
    ms = await monitoring.get_settings(db, user.id)
    await db.commit()
    if not (ms.sos_email or ms.sos_telegram_chat_id or ms.sos_ntfy_topic or mqtt.publisher.enabled):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Chưa đặt người nhận thông báo khẩn cấp")
    sent = await notify.send_sos(user_id=user.id, user_name=user.full_name or user.username, device_name="",
                                 when=datetime.now(timezone.utc), email=ms.sos_email,
                                 telegram_chat_id=ms.sos_telegram_chat_id, ntfy_topic=ms.sos_ntfy_topic, check=True)
    if not sent:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Không gửi được tin kiểm tra qua kênh nào, xem log backend")
    return MessageOut(message=f"Đã gửi tin kiểm tra qua: {', '.join(sent)}")
