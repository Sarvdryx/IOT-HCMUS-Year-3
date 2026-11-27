"""Analyse features from extract_features.py and choose posture thresholds.

Reads  edge/datasets/features/*__<model>.csv
Writes edge/runs/analysis_<model>/report.md, *.png, thresholds.json

What it answers:
  1. How often does MediaPipe find the person / the key points, per label and session?
  2. Which feature / threshold separates GOOD from NECK_FORWARD + SLOUCH?
     - neck angle (only frames where the ear is inside the image)
     - nose_rel: nose height relative to the shoulder line
     each absolute (no calibration) and minus the user's baseline
     (calibration = first 5 s of sitting straight)
     Threshold chosen on the other sessions, tested on the held-out one
     (leave-one-session-out), so the accuracy is not measured on the training data.
  3. Shoulder tilt for LEAN_LEFT/RIGHT, shoulder width for TOO_CLOSE (descriptive).
  4. Replay every session through AlertEngine (10 s hold) -> red LED time and
     number of alerts per label: real false alarms vs. real detections.

    python scripts/analyze.py            # lite model
    python scripts/analyze.py --model full
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture.alert_engine import AlertEngine, Thresholds  # noqa: E402
from posture.features import FrameResult, PostureParams, PostureStatus, classify  # noqa: E402

EDGE_DIR = Path(__file__).resolve().parents[1]
LABEL_ORDER = ["GOOD", "NECK_FORWARD", "SLOUCH", "LEAN_LEFT", "LEAN_RIGHT", "TOO_CLOSE", "HARD", "NO_PERSON"]
BAD_LABELS = ["NECK_FORWARD", "SLOUCH"]
CALIB_S = 5.0                      # calibration = first 5 s of sitting straight
COLORS = {"GOOD": "#059669", "BAD": "#DC2626"}


# ---------------------------------------------------------------- helpers
def md_table(df: pd.DataFrame, floatfmt: str = "{:.1f}") -> str:
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join([str(df.index.name or "")] + cols) + " |",
             "|" + "---|" * (len(cols) + 1)]
    is_int = [pd.api.types.is_integer_dtype(t) or pd.api.types.is_bool_dtype(t) for t in df.dtypes]
    for idx, *vals in df.itertuples(name=None):     # itertuples keeps each column's dtype
        idx = " / ".join(map(str, idx)) if isinstance(idx, tuple) else str(idx)
        cells = []
        for v, as_int in zip(vals, is_int):
            if as_int:
                cells.append(str(int(v)))
            elif isinstance(v, (float, np.floating)):
                cells.append("—" if np.isnan(v) else floatfmt.format(v))
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join([idx] + cells) + " |")
    return "\n".join(lines)


def fmt(v: float | None, spec: str) -> str:
    return "—" if v is None else spec.format(v)


def best_threshold(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Threshold t (predict positive if x > t) maximising balanced accuracy."""
    cands = np.unique(np.quantile(x, np.linspace(0.01, 0.99, 197)))
    best = (float(cands[0]), -1.0)
    for t in cands:
        ba = balanced_acc(x > t, y)
        if ba > best[1]:
            best = (float(t), ba)
    return best


def balanced_acc(pred: np.ndarray, y: np.ndarray) -> float:
    tpr = (pred & y).sum() / max(y.sum(), 1)
    tnr = (~pred & ~y).sum() / max((~y).sum(), 1)
    return float((tpr + tnr) / 2)


def scores(pred: np.ndarray, y: np.ndarray) -> dict:
    tp, tn = int((pred & y).sum()), int((~pred & ~y).sum())
    fp, fn = int((pred & ~y).sum()), int((~pred & y).sum())
    return {"acc": (tp + tn) / max(len(y), 1), "bal_acc": balanced_acc(pred, y),
            "recall_bad": tp / max(tp + fn, 1), "false_alarm_good": fp / max(fp + tn, 1),
            "tp": tp, "fn": fn, "fp": fp, "tn": tn}


def row_to_result(r) -> FrameResult:
    nan = lambda v: None if pd.isna(v) else float(v)  # noqa: E731
    return FrameResult(PostureStatus(r.status), nan(r.neck_angle_deg), nan(r.shoulder_tilt_deg),
                       nan(r.nose_rel), nan(r.shoulder_width), float(r.brightness),
                       float(r.confidence), None if pd.isna(r.side) else r.side,
                       ear_in_frame=bool(r.ear_in_frame))



def session_baselines(g: pd.DataFrame, min_conf: float) -> dict[str, float | None]:
    """Calibration: medians over the first CALIB_S seconds of the first usable GOOD segment."""
    good = g[(g.label == "GOOD") & (g.usable == 1)].sort_values("t_s")
    if good.empty:
        return {"neck": None, "nose": None}
    seg = good[good.segment_id == good.segment_id.iloc[0]]
    win = seg[(seg.t_s <= seg.t_s.iloc[0] + CALIB_S) & (seg.confidence >= min_conf)]
    neck = win[win.ear_in_frame.fillna(False).astype(bool)].neck_angle_deg.dropna()
    nose = win.nose_rel.dropna()
    return {"neck": float(neck.median()) if len(neck) >= 5 else None,
            "nose": float(nose.median()) if len(nose) >= 5 else None}


FEATURES = [  # column, description, report default, needs ear in frame
    ("neck_angle_deg", "Góc cổ tuyệt đối (°)", 30.0, True),
    ("neck_delta", "Góc cổ − góc chuẩn (°)", 15.0, True),
    ("nose_rel", "Mũi so với vai, tuyệt đối", -0.18, False),
    ("nose_delta", "Mũi so với vai − chuẩn", 0.15, False),
]


def fit_thresholds(gb: pd.DataFrame) -> dict[str, float]:
    out = {}
    for feat, _, default, needs_ear in FEATURES:
        d = gb[gb.ear_in_frame] if needs_ear else gb
        d = d.dropna(subset=[feat])
        out[feat] = best_threshold(d[feat].to_numpy(), d.y.to_numpy())[0] if d.y.nunique() == 2 else default
    return out


def make_params(th: dict[str, float], base: dict[str, float | None], min_conf: float) -> PostureParams:
    return PostureParams(neck_max_deg=th["neck_angle_deg"], neck_delta_deg=th["neck_delta"],
                         nose_rel_max=th["nose_rel"], nose_delta=th["nose_delta"], min_confidence=min_conf,
                         baseline_neck_deg=base["neck"], baseline_nose_rel=base["nose"])


# ---------------------------------------------------------------- main
def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=("lite", "full"), default="lite")
    ap.add_argument("--features", type=Path, default=EDGE_DIR / "datasets" / "features")
    ap.add_argument("--min-conf", type=float, default=0.5)
    args = ap.parse_args()

    files = sorted(args.features.glob(f"*__{args.model}.csv"))
    if not files:
        sys.exit(f"No features for model '{args.model}' in {args.features}. Run extract_features.py first.")
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    out = EDGE_DIR / "runs" / f"analysis_{args.model}"
    out.mkdir(parents=True, exist_ok=True)
    u = df[df.usable == 1].copy()
    u["detected"] = u.shoulder_width.notna()
    u["ear_in_frame"] = u.ear_in_frame.fillna(False).astype(bool)
    u["reliable"] = u.detected & (u.confidence >= args.min_conf)
    sessions = sorted(u.video.unique())
    rep: list[str] = [f"# Phân tích tư thế — model `{args.model}`", "",
                      f"Phiên: {', '.join(sessions)}. Chỉ dùng khung hình hợp lệ "
                      f"(đoạn `bad=0`, sau `usable_from_s`). Ngưỡng tin cậy: {args.min_conf}.", ""]

    # 1. detection coverage -------------------------------------------------
    cov = (u.groupby(["label"]).agg(frames=("frame_idx", "size"),
                                    detected_pct=("detected", "mean"),
                                    reliable_pct=("reliable", "mean"),
                                    conf_median=("confidence", "median"),
                                    ear_in_frame_pct=("ear_in_frame", "mean"),
                                    brightness=("brightness", "median"),
                                    infer_ms=("inference_ms", "median"))
           .reindex([l for l in LABEL_ORDER if l in u.label.unique()]))
    cov[["detected_pct", "reliable_pct", "ear_in_frame_pct"]] *= 100
    cov.index.name = "Nhãn"
    by_sess = (u.groupby(["video", "label"]).reliable.mean().unstack().reindex(columns=cov.index) * 100)
    by_sess.index.name = "Phiên"
    rep += ["## 1. MediaPipe có thấy người không", "",
            "`detected_pct`: % khung hình có tìm thấy người; `reliable_pct`: % đủ tin cậy để kết luận tư thế "
            f"(mũi và hai vai nằm trong ảnh, độ tin cậy ≥ {args.min_conf}); `ear_in_frame_pct`: % khung hình thấy "
            "được tai (cần để tính góc cổ).", "",
            md_table(cov), "", "% khung hình đủ tin cậy, theo phiên:", "", md_table(by_sess), ""]

    # 2. features per label -------------------------------------------------
    r = u[u.reliable]
    desc = (r.groupby("label").agg(neck_med=("neck_angle_deg", "median"),
                                   neck_p25=("neck_angle_deg", lambda s: s.quantile(.25)),
                                   neck_p75=("neck_angle_deg", lambda s: s.quantile(.75)),
                                   tilt_med=("shoulder_tilt_deg", "median"),
                                   nose_rel_med=("nose_rel", "median"),
                                   sh_width_med=("shoulder_width", "median"))
            .reindex([l for l in LABEL_ORDER if l in r.label.unique()]))
    desc.index.name = "Nhãn"
    rep += ["## 2. Đặc trưng theo nhãn (khung hình đủ tin cậy)", "",
            "Góc cổ (°): 0 = tai thẳng trên vai. `nose_rel` > 0: mũi thấp hơn vai. "
            "`sh_width`: bề rộng vai / bề rộng ảnh (lớn = ngồi gần).", "",
            md_table(desc, "{:.2f}"), ""]

    fig, axes = plt.subplots(2, len(sessions), figsize=(5 * len(sessions), 7.5), sharey="row", squeeze=False)
    for col, s in enumerate(sessions):
        g = r[r.video == s]
        labs = [l for l in LABEL_ORDER if l in g.label.unique() and l != "NO_PERSON"]
        for row, (feat, ylab, data) in enumerate((
                ("neck_angle_deg", "Góc cổ (°), chỉ khi thấy tai", g[g.ear_in_frame]),
                ("nose_rel", "Mũi so với vai (nose_rel)", g))):
            ax = axes[row][col]
            ax.boxplot([data[data.label == l][feat].dropna() for l in labs], showfliers=False)
            ax.set_xticks(range(1, len(labs) + 1), labs, rotation=45, ha="right", fontsize=8)
            ax.grid(axis="y", color="#E5E7EB")
            if row == 0:
                ax.set_title(s, fontsize=10)
            if col == 0:
                ax.set_ylabel(ylab)
    fig.tight_layout()
    fig.savefig(out / "features_by_label.png", dpi=120)
    plt.close(fig)
    rep += ["![Đặc trưng theo nhãn](features_by_label.png)", ""]


    # 3. GOOD vs BAD: which feature, leave-one-session-out --------------------
    base = {s: session_baselines(df[df.video == s], args.min_conf) for s in sessions}
    gb = r[r.label.isin(["GOOD"] + BAD_LABELS)].copy()
    gb["y"] = gb.label.isin(BAD_LABELS)
    gb["neck_delta"] = gb.neck_angle_deg - gb.video.map(lambda s: base[s]["neck"])
    gb["nose_delta"] = gb.nose_rel - gb.video.map(lambda s: base[s]["nose"])
    rep += ["## 3. Ngồi đúng (GOOD) và ngồi sai (NECK_FORWARD + SLOUCH)", "",
            "Hiệu chỉnh = trung vị trong 5 giây ngồi thẳng đầu tiên của mỗi phiên: " +
            "; ".join(f"{s}: cổ {fmt(b['neck'], '{:.1f}°')}, mũi {fmt(b['nose'], '{:.2f}')}"
                      for s, b in base.items()), ""]
    results = []
    for feat, name, default, needs_ear in FEATURES:
        d_all = (gb[gb.ear_in_frame] if needs_ear else gb).dropna(subset=[feat])
        for test in sessions:
            tr, te = d_all[d_all.video != test], d_all[d_all.video == test]
            if tr.empty or te.empty or tr.y.nunique() < 2 or te.y.nunique() < 2:
                continue
            t, _ = best_threshold(tr[feat].to_numpy(), tr.y.to_numpy())
            cover = len(te) / max((gb.video == test).sum(), 1)
            for kind, thr in (("chọn từ dữ liệu", t), ("mặc định", default)):
                sc = scores(te[feat].to_numpy() > thr, te.y.to_numpy())
                results.append({"Đặc trưng": name, "Ngưỡng": kind, "Phiên kiểm tra": test,
                                "Giá trị": thr, "dùng được %": cover * 100, **sc})
    res = pd.DataFrame(results)
    if not res.empty:
        show = res.set_index(["Đặc trưng", "Ngưỡng", "Phiên kiểm tra"])[
            ["Giá trị", "dùng được %", "bal_acc", "recall_bad", "false_alarm_good"]].copy()
        show[["bal_acc", "recall_bad", "false_alarm_good"]] *= 100
        show.index.name = "Đặc trưng / Ngưỡng / Phiên kiểm tra"
        summary = (res[res["Ngưỡng"] == "chọn từ dữ liệu"].groupby("Đặc trưng")
                   [["bal_acc", "recall_bad", "false_alarm_good"]].mean() * 100)
        summary.index.name = "Đặc trưng (trung bình 3 phiên)"
        rep += ["Ngưỡng *chọn từ dữ liệu* được tìm trên các phiên còn lại rồi kiểm tra trên phiên này "
                "(leave-one-session-out). `dùng được %`: tỉ lệ khung hình tính được đặc trưng (góc cổ cần thấy tai). "
                "`recall_bad`: % khung hình ngồi sai bắt được; `false_alarm_good`: % khung hình ngồi đúng bị báo sai. "
                "Kết quả **từng khung hình**, chưa có 10 giây chống báo động giả.", "",
                md_table(summary), "", md_table(show, "{:.2f}"), ""]

    final = fit_thresholds(gb)
    fig, axes = plt.subplots(1, len(FEATURES), figsize=(4.2 * len(FEATURES), 3.4))
    for ax, (feat, title, _, needs_ear) in zip(axes, FEATURES):
        d = (gb[gb.ear_in_frame] if needs_ear else gb).dropna(subset=[feat])
        if d.empty:
            continue
        bins = np.linspace(d[feat].quantile(.01), d[feat].quantile(.99), 45)
        ax.hist(d[~d.y][feat], bins=bins, alpha=.6, color=COLORS["GOOD"], label="GOOD")
        ax.hist(d[d.y][feat], bins=bins, alpha=.6, color=COLORS["BAD"], label="ngồi sai")
        ax.axvline(final[feat], color="#111827", lw=1.5, ls="--", label=f"ngưỡng {final[feat]:.2f}")
        ax.set_title(title, fontsize=9)
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "good_vs_bad.png", dpi=120)
    plt.close(fig)
    rep += ["![GOOD và ngồi sai](good_vs_bad.png)", ""]

    # 4. lean / too close / no person ---------------------------------------
    rep += ["## 4. Các nhãn khác", ""]
    lean = r[r.label.isin(["GOOD", "LEAN_LEFT", "LEAN_RIGHT"])]
    t_lean = None
    if lean.label.nunique() > 1:
        t_lean, ba = best_threshold(lean.shoulder_tilt_deg.to_numpy(), lean.label.ne("GOOD").to_numpy())
        rep.append(f"- **Nghiêng người:** độ lệch vai > {t_lean:.1f}° tách GOOD với LEAN_LEFT/RIGHT, "
                   f"balanced accuracy {ba * 100:.0f}% (trên toàn bộ dữ liệu, chỉ tham khảo).")
    close = r[r.label.isin(["GOOD", "TOO_CLOSE"])]
    if close.label.nunique() > 1:
        t_close, ba = best_threshold(close.shoulder_width.to_numpy(), close.label.eq("TOO_CLOSE").to_numpy())
        rep.append(f"- **Ngồi quá gần:** bề rộng vai > {t_close:.2f} × bề rộng ảnh, balanced accuracy "
                   f"{ba * 100:.0f}%. Thiết bị thật đo bằng HC-SR04; con số này chỉ để tham khảo.")
    npers = u[u.label == "NO_PERSON"]
    if len(npers):
        rep.append(f"- **Không có người:** {(~npers.detected).mean() * 100:.0f}% khung hình NO_PERSON được "
                   f"nhận đúng là không có người; {u[u.label != 'NO_PERSON'].detected.mean() * 100:.0f}% "
                   "khung hình có người được tìm thấy.")
    rep += ["", ""]

    # 5. replay through AlertEngine, thresholds fitted on the OTHER sessions ---
    sim_rows = []
    for s in sessions:
        params = make_params(fit_thresholds(gb[gb.video != s]), base[s], args.min_conf)
        g = df[df.video == s].sort_values("frame_idx")
        eng = AlertEngine(Thresholds())
        for row in g.itertuples():
            fr = row_to_result(row)
            fr.status = classify(fr, params)
            d = eng.update(row.t_s, fr, None)
            if row.usable:
                sim_rows.append({"video": s, "label": row.label, "seg": f"{s}#{row.segment_id}",
                                 "status": fr.status.value, "red": d.led == "red",
                                 "bad_alert": "bad_posture" in d.new_alerts,
                                 "slump_alert": "slumped" in d.new_alerts,
                                 "yellow": d.led == "yellow"})
    sim = pd.DataFrame(sim_rows)
    if not sim.empty:
        conf = pd.crosstab(sim.label, sim.status, normalize="index").reindex(
            [l for l in LABEL_ORDER if l in sim.label.unique()]) * 100
        conf.index.name = "Nhãn \\ kết luận (%)"
        seg = sim.groupby(["label", "seg"]).agg(red=("red", "mean"), alerted=("bad_alert", "max"))
        led = (sim.groupby("label").agg(red_pct=("red", "mean"), yellow_pct=("yellow", "mean"),
                                        bad_alerts=("bad_alert", "sum"), slump_alerts=("slump_alert", "sum"))
               .reindex(conf.index))
        led["segments"] = seg.groupby("label").size().reindex(conf.index)
        led["segments_red_gt_50pct"] = (seg.red > .5).groupby("label").sum().reindex(conf.index)
        led[["red_pct", "yellow_pct"]] *= 100
        led.index.name = "Nhãn"
        rep += ["## 5. Chạy lại qua AlertEngine (có hiệu chỉnh, giữ 10 giây)", "",
                "Mỗi phiên dùng ngưỡng tìm trên **hai phiên còn lại**, kết hợp góc cổ (khi thấy tai) và mũi so với vai.", "",
                "Bảng nhầm lẫn từng khung hình (hàng = nhãn thật, cột = kết luận của hệ thống, %):", "",
                md_table(conf), "",
                "Đèn đỏ theo nhãn. `segments_red_gt_50pct`: số đoạn mà đèn đỏ hơn nửa thời gian. "
                "Đoạn GOOD/HARD đỏ là báo nhầm; đoạn NECK_FORWARD/SLOUCH không đỏ là bỏ sót. "
                "Một cảnh báo kéo dài sang đoạn kế tiếp chỉ được đếm ở đoạn bắt đầu.", "",
                md_table(led), ""]

    thresholds = {
        "model": args.model,
        "min_confidence": args.min_conf,
        "neck_max_deg_uncalibrated": round(final["neck_angle_deg"], 1),
        "neck_delta_deg_calibrated": round(final["neck_delta"], 1),
        "nose_rel_max_uncalibrated": round(final["nose_rel"], 3),
        "nose_delta_calibrated": round(final["nose_delta"], 3),
        "shoulder_tilt_max_deg": None if t_lean is None else round(t_lean, 1),
        "baselines": {s: {k: None if v is None else round(v, 3) for k, v in b.items()} for s, b in base.items()},
    }
    (out / "thresholds.json").write_text(json.dumps(thresholds, indent=2, ensure_ascii=False), encoding="utf-8")
    rep += ["## Ngưỡng đề xuất (tìm trên cả 3 phiên)", "", "```json",
            json.dumps(thresholds, indent=2, ensure_ascii=False), "```", ""]
    (out / "report.md").write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep))
    print(f"\n==> {out / 'report.md'}")


if __name__ == "__main__":
    main()
