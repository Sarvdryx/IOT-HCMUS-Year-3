# Model các bảng giám sát: devices, monitor_settings, posture_readings, alerts, focus_sessions.
from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


# Một camera kèm edge worker, có thể có chủ.
class Device(TimestampMixin, Base):
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), unique=True, nullable=False, server_default=text("uuid_generate_v4()")
    )
    edge_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# Ngưỡng, hiệu chỉnh và kênh SOS riêng của mỗi người dùng.
class MonitorSettings(Base):
    __tablename__ = "monitor_settings"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    neck_max_deg: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("30"))
    neck_delta_deg: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("15"))
    nose_rel_max: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("-0.18"))
    nose_delta: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("0.175"))
    bad_hold_s: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("3"))
    too_close_cm: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("50"))
    buzzer_after_s: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("15"))
    slump_sos_s: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("30"))
    dark_brightness: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("40"))
    buzzer_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    demo_mode: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    baseline_neck_deg: Mapped[float | None] = mapped_column(Float)
    baseline_nose_rel: Mapped[float | None] = mapped_column(Float)
    calibrated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sos_email: Mapped[str | None] = mapped_column(String(255))
    sos_telegram_chat_id: Mapped[str | None] = mapped_column(String(64))
    sos_ntfy_topic: Mapped[str | None] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


# Một bản ghi tư thế mỗi 5 giây của thiết bị.
class PostureReading(Base):
    __tablename__ = "posture_readings"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    neck_angle_deg: Mapped[float | None] = mapped_column(Float)
    nose_rel: Mapped[float | None] = mapped_column(Float)
    shoulder_tilt_deg: Mapped[float | None] = mapped_column(Float)
    brightness: Mapped[float | None] = mapped_column(Float)
    confidence: Mapped[float | None] = mapped_column(Float)
    distance_cm: Mapped[float | None] = mapped_column(Float)
    led: Mapped[str] = mapped_column(String(8), nullable=False)

    __table_args__ = (Index("idx_posture_readings_user_ts", "user_id", "ts"),)


# Một cảnh báo, lưu khi bắt đầu và cập nhật khi kết thúc.
class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    uuid: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), unique=True, nullable=False, server_default=text("uuid_generate_v4()")
    )
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    sos_sent: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    duration_s: Mapped[int | None] = mapped_column(Integer)

    __table_args__ = (Index("idx_alerts_user_started", "user_id", "started_at"),)


# Một phiên tập trung Pomodoro, ghi khi phiên kết thúc hoặc bị đặt lại.
class FocusSession(Base):
    __tablename__ = "focus_sessions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    planned_min: Mapped[float] = mapped_column(Float, nullable=False)
    actual_min: Mapped[float] = mapped_column(Float, nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False)

    __table_args__ = (Index("idx_focus_sessions_user_started", "user_id", "started_at"),)
