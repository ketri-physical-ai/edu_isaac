#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026  조의연
# SPDX-License-Identifier: GPL-3.0-only
"""[M8 / WBS 2.7] 영점 보정 — GUI 관절각(LeRobot degrees)을 URDF 관절각으로 바꾼다.

왜 필요한가:
    GUI 의 0° 는 **캘리브레이션 범위의 중앙**이고, URDF 의 0 rad 는 **URDF 영점 자세**
    (위팔 수직, 아래팔·손목·그리퍼 앞쪽 수평)이다. 둘을 일치시키는 장치는 없다.
    캘리브레이션 중앙은 캘리브레이션할 때 관절을 얼마나 돌렸느냐에 따라 달라지기 때문이다.
    이 차이를 무시하면 정기구학 좌표가 틀린다. 개발 PC 의 팔은 어깨 회전 +18°,
    팔꿈치 −6.5°, 손목 회전 +94° 가 어긋나 있었고, TCP 가 최대 127 mm 틀어졌다.

변환식 (Sim2Real ``so_arm101_sim_to_real/frames.py`` 와 같다):
    q_urdf_rad = sign · radians(GUI 각도) + zero_offset_rad

영점 파일:
    ``zero_offsets/<로봇 ID>.json`` — Sim2Real 의 ``config/zero_offset.json`` 과 같은 형식
    (``so101.urdf_lerobot_zero.v1``). 팔마다, 캘리브레이션마다 측정해야 한다.
    파일에 적힌 ``calibration_sha256`` 이 지금 LeRobot 캘리브레이션 파일과 다르면
    (다시 캘리브레이션했다면) 영점이 더 이상 맞지 않으므로 IK 를 잠근다.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

from joint_spec import BODY_JOINTS, JointLimit

APP_DIR = Path(__file__).resolve().parent

#: 팔별 영점 파일을 두는 곳. SO101_ZERO_OFFSET_DIR 환경변수로 바꿀 수 있다.
ZERO_OFFSET_DIR = Path(os.environ.get("SO101_ZERO_OFFSET_DIR") or (APP_DIR / "zero_offsets"))

SCHEMA_ID = "so101.urdf_lerobot_zero.v1"

#: URDF 관절 범위의 중앙 [rad] — URDF limit 의 (lower + upper) / 2.
#: 영점 파일이 없을 때의 가정(캘리브레이션 중앙 = URDF 범위 중앙)에 쓴다.
#: URDF 가 바뀌면 ``python3 kinematics.py --regenerate`` 로 다시 뽑는다.
URDF_CENTER_RAD: dict[str, float] = {
    "shoulder_pan": 0.0,
    "shoulder_lift": 0.0,
    "elbow_flex": 0.0,
    "wrist_flex": 0.0,
    "wrist_roll": 0.04868,
}

# 영점 상태. GUI 는 이 문자열을 그대로 보여 준다.
VERIFIED = "검증됨"
MISSING = "영점 파일 없음"
MISMATCH = "캘리브레이션 불일치"
INVALID = "영점 파일 오류"
MOCK = "모의"


@dataclass(frozen=True)
class JointFrame:
    """관절별 부호와 영점 오프셋, 그리고 그 값을 믿어도 되는지."""

    sign: dict[str, float]
    offset_rad: dict[str, float]
    status: str
    #: 상태를 설명하는 한 줄 (출처 파일, 불일치 내용 등)
    note: str = ""
    source: Path | None = field(default=None, compare=False)

    @property
    def verified(self) -> bool:
        """좌표가 실물과 맞는다고 볼 수 있는가. 모의 실행은 정의상 맞다."""
        return self.status in (VERIFIED, MOCK)

    def to_urdf_rad(self, pose_deg: dict[str, float]) -> dict[str, float]:
        """GUI 각도 → URDF 관절각 [rad]. 몸통 5축만 다룬다."""
        return {
            j: self.sign[j] * math.radians(float(pose_deg.get(j, 0.0))) + self.offset_rad[j]
            for j in BODY_JOINTS
        }

    def to_gui_deg(self, q_rad: dict[str, float]) -> dict[str, float]:
        """URDF 관절각 [rad] → GUI 각도."""
        return {j: math.degrees((q_rad[j] - self.offset_rad[j]) / self.sign[j]) for j in BODY_JOINTS}

    def urdf_limits(self, limits: dict[str, JointLimit]) -> dict[str, tuple[float, float]]:
        """GUI 관절 한계를 URDF 관절각 [rad] 범위로 옮긴다. 부호가 −1 이면 위아래가 바뀐다."""
        out = {}
        for j in BODY_JOINTS:
            a = self.to_urdf_rad({j: limits[j].lo})[j]
            b = self.to_urdf_rad({j: limits[j].hi})[j]
            out[j] = (min(a, b), max(a, b))
        return out


def assumed_frame(status: str, note: str = "") -> JointFrame:
    """영점 파일이 없을 때의 가정 — GUI 0° 가 URDF 범위 중앙이라고 본다."""
    return JointFrame(
        sign={j: 1.0 for j in BODY_JOINTS},
        offset_rad=dict(URDF_CENTER_RAD),
        status=status,
        note=note,
    )


def calibration_path(robot_id: str) -> Path:
    """LeRobot 이 이 로봇 ID 에 쓰는 캘리브레이션 파일 경로 (``SOFollower`` 와 같은 규칙)."""
    root = os.environ.get("HF_LEROBOT_CALIBRATION")
    if root:
        base = Path(root).expanduser()
    else:
        home = os.environ.get("HF_LEROBOT_HOME")
        if home:
            base = Path(home).expanduser() / "calibration"
        else:
            hf_home = Path(os.environ.get("HF_HOME") or "~/.cache/huggingface").expanduser()
            base = hf_home / "lerobot" / "calibration"
    return base / "robots" / "so_follower" / f"{robot_id}.json"


def zero_offset_path(robot_id: str) -> Path:
    return ZERO_OFFSET_DIR / f"{robot_id}.json"


def load_joint_frame(robot_id: str, mock: bool = False) -> JointFrame:
    """이 로봇 ID 의 영점을 읽고, 지금 캘리브레이션과 맞는지 확인한다.

    어떤 경우에도 예외를 던지지 않는다. 쓸 수 없으면 가정값과 그 이유를 돌려준다.
    """
    if mock:
        return assumed_frame(MOCK, "모의 실행 — 이상적인 팔(GUI 0° = URDF 범위 중앙)로 계산")

    path = zero_offset_path(robot_id)
    if not path.is_file():
        return assumed_frame(MISSING, f"{path} 없음 — 좌표는 참고용, IK 잠김 (./measure_zero.sh 로 측정)")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema_id") != SCHEMA_ID:
            raise ValueError(f"schema_id 가 {SCHEMA_ID} 가 아님")
        if data.get("robot_id") not in (None, robot_id):
            raise ValueError(f"다른 로봇의 파일 (robot_id={data.get('robot_id')})")
        sign, offset = {}, {}
        for j in BODY_JOINTS:
            entry = data["joints"][j]
            s = float(entry["sign"])
            o = float(entry["zero_offset_rad"])
            if s not in (1.0, -1.0) or not math.isfinite(o):
                raise ValueError(f"{j} 의 sign/zero_offset_rad 값이 잘못됨")
            sign[j], offset[j] = s, o
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return assumed_frame(INVALID, f"{path.name}: {exc} — 좌표는 참고용, IK 잠김")

    pinned = str(data.get("calibration_sha256") or "")
    calib = calibration_path(robot_id)
    try:
        digest = hashlib.sha256(calib.read_bytes()).hexdigest()
    except OSError:
        digest = ""
    shift = ", ".join(f"{j} {math.degrees(offset[j]):+.1f}°" for j in BODY_JOINTS)

    if not data.get("verified", False):
        status, note = INVALID, f"{path.name} 이 verified 가 아님 — IK 잠김"
    elif not pinned or not digest or pinned != digest:
        status = MISMATCH
        note = (
            f"{path.name} 은 캘리브레이션 {pinned[:8] or '?'} 기준인데 지금 파일은 "
            f"{digest[:8] or '없음'} — 다시 캘리브레이션했다면 영점을 다시 재야 함 (./measure_zero.sh), IK 잠김"
        )
    else:
        status, note = VERIFIED, f"{path.name} (캘리브레이션 {digest[:8]}) — {shift}"
    return JointFrame(sign=sign, offset_rad=offset, status=status, note=note, source=path)
