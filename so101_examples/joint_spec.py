#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026  조의연
# SPDX-License-Identifier: GPL-3.0-only
"""[M8 / WBS 2.7] SO-ARM101 관절 정의 · 단위 · 안전 한계.

LeRobot 의 SOFollower 가 쓰는 관절 이름과 단위를 한 곳에 모아 둔다.
GUI · 백엔드 · 저장 파일이 모두 이 정의를 공유한다.

단위 규칙 (LeRobot ``use_degrees=True`` 기준):
    - 몸통 5축: 캘리브레이션 범위의 **중앙을 0° 로 하는 각도(deg)**
      (값 = (raw - (range_min+range_max)/2) * 360 / 4095)
    - gripper: 0~100 (%) — 0 이 닫힘, 100 이 열림

주의:
    LeRobot 은 ``degrees`` 모드에서 목표값을 **클램프하지 않는다**
    (``range_0_100`` / ``range_m100_100`` 모드와 달리 상하한 처리가 없다).
    따라서 관절 한계를 지키는 책임은 이 프로그램 쪽에 있다.
"""

from __future__ import annotations

from dataclasses import dataclass

# SOFollower 의 모터 순서와 동일하게 유지할 것 (모터 ID 1~6)
JOINT_NAMES: tuple[str, ...] = (
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
)

JOINT_LABELS_KO: dict[str, str] = {
    "shoulder_pan": "어깨 회전",
    "shoulder_lift": "어깨 상하",
    "elbow_flex": "팔꿈치",
    "wrist_flex": "손목 상하",
    "wrist_roll": "손목 회전",
    "gripper": "그리퍼",
}

GRIPPER = "gripper"
BODY_JOINTS: tuple[str, ...] = tuple(j for j in JOINT_NAMES if j != GRIPPER)

# STS3215 분해능 (0~4095). 캘리브레이션 raw 값을 각도로 바꿀 때 쓴다.
STS3215_RESOLUTION = 4096
STS3215_MAX_RES = STS3215_RESOLUTION - 1


@dataclass(frozen=True)
class JointLimit:
    """관절 1개의 입력 허용 범위."""

    lo: float
    hi: float
    unit: str

    def clamp(self, value: float) -> float:
        """값을 허용 범위 안으로 자른다."""
        return max(self.lo, min(self.hi, value))


# 최후의 안전망. 실제 한계는 rl_limits.load_rl_limits() 가 강화학습 로봇 설정
# (isaac_so_arm101 URDF + soft_joint_pos_limit_factor)에서 읽어 오고,
# 캘리브레이션이 있으면 그것과 교집합을 취한다. 아래 값은 두 경로가 모두 실패했을 때만 쓰인다.
DEFAULT_LIMITS: dict[str, JointLimit] = {
    "shoulder_pan": JointLimit(-90.0, 90.0, "deg"),
    "shoulder_lift": JointLimit(-90.0, 90.0, "deg"),
    "elbow_flex": JointLimit(-87.0, 87.0, "deg"),
    "wrist_flex": JointLimit(-85.0, 85.0, "deg"),
    "wrist_roll": JointLimit(-90.0, 90.0, "deg"),
    GRIPPER: JointLimit(5.0, 95.0, "percent"),
}

# 1회 명령으로 허용할 최대 관절 변화량. SOFollower 의 max_relative_target 로 전달된다.
# 학생이 실수로 큰 값을 넣어도 로봇이 급격히 튀지 않게 한다.
# 이 값 때문에 목표까지 한 번에 못 가므로, 큰 이동은 아래 보간 설정으로 나누어 보낸다.
MAX_RELATIVE_TARGET: float = 20.0

# 목표 자세까지 여러 번에 나누어 보낼 때의 전송 주기와 기본 속도.
RAMP_HZ: float = 30.0
DEFAULT_SPEED_DEG_S: float = 40.0  # 속도 오버라이드 100 % 일 때의 관절 속도

# ---------------------------------------------------------------- 속도 상한
#
# 상한은 두 가지를 동시에 건다. 둘 중 더 느린 쪽이 적용된다.
#
#   1) 관절 속도 [deg/s] — 서보와 기구에 대한 보호
#   2) TCP 선속도 [mm/s] — 사람에 대한 보호
#
# 어느 쪽도 사용자가 넘길 수 없다. 속도 오버라이드는 **느리게만** 할 수 있고,
# 플래닝에서 이동 시간을 아무리 짧게 줘도 이 상한 아래로 내려가지 않는다.

#: 관절 속도 상한. 어느 관절도 이보다 빠르게 움직이지 않는다.
MAX_SPEED_DEG_S: float = 90.0

#: TCP(공구 끝점) 선속도 상한 [mm/s].
#:
#: ISO 10218-1 의 수동 감속 모드(T1)가 정한 250 mm/s 를 그대로 쓴다.
#: 사람이 로봇 가까이에서 티칭할 때 허용되는 속도이며, 이 프로그램의
#: 사용 상황(학생이 팔 옆에서 조작)과 같은 조건이다.
#:
#: 주의: 이 값을 지킨다고 해서 본 프로그램이 ISO 10218 을 만족하는 것은 아니다.
#: 안전 정격 감시(safety-rated monitored speed)가 아니라 소프트웨어 계산일 뿐이다.
#: 근거 있는 수치를 쓰기 위해 표준값을 빌려 온 것이다.
MAX_TCP_SPEED_MM_S: float = 250.0

#: TCP 상한 계산에 두는 여유. 상한의 이 비율까지만 쓴다.
#:
#: TCP 속도는 경로를 잘게 나누어 어림하므로 이산화 오차가 남고, 전송 주기에도
#: 지터가 있다. 여유 없이 상한에 딱 맞추면 계산 오차만큼 상한을 넘게 된다.
#: 관절 속도는 선형 보간이라 정확히 계산되므로 여유를 두지 않는다.
TCP_SPEED_MARGIN: float = 0.95

#: 속도 오버라이드 [%] — 산업용 컨트롤러의 speed override 와 같은 개념.
#: 100 % 가 위 기본 속도이고, 상한을 넘길 수는 없다.
MIN_SPEED_OVERRIDE: int = 5
DEFAULT_SPEED_OVERRIDE: int = 50
MAX_SPEED_OVERRIDE: int = 100

# 1회 전송으로 보낼 수 있는 안전한 변화량 (여유 20%)
SAFE_STEP: float = MAX_RELATIVE_TARGET * 0.8

# 슬라이더/스핀박스 1클릭 이동량
STEP_DEG = 1.0
STEP_PERCENT = 1.0


def limits_from_calibration(calibration: dict) -> dict[str, JointLimit]:
    """LeRobot 캘리브레이션 정보에서 관절별 각도 한계를 계산한다.

    ``degrees`` 모드의 0° 는 ``(range_min + range_max) / 2`` 이므로,
    허용 범위는 중앙 기준 ±(range_max - range_min)/2 를 각도로 환산한 값이다.

    Args:
        calibration: ``{모터이름: MotorCalibration}`` 형태. ``range_min`` /
            ``range_max`` 속성(또는 동일 키)을 가지고 있으면 된다.

    Returns:
        관절 이름 → :class:`JointLimit`. 계산에 실패한 관절은 기본값을 쓴다.
    """
    limits: dict[str, JointLimit] = dict(DEFAULT_LIMITS)
    for joint in BODY_JOINTS:
        entry = calibration.get(joint)
        if entry is None:
            continue
        try:
            range_min = float(getattr(entry, "range_min", None) or entry["range_min"])
            range_max = float(getattr(entry, "range_max", None) or entry["range_max"])
        except (TypeError, KeyError, ValueError):
            continue
        if range_max <= range_min:
            continue
        half_span_deg = (range_max - range_min) / 2.0 * 360.0 / STS3215_MAX_RES
        # 물리 한계 바로 앞에서 멈추도록 2% 여유를 둔다.
        half_span_deg *= 0.98
        limits[joint] = JointLimit(-half_span_deg, half_span_deg, "deg")
    return limits


def clamp_pose(pose: dict[str, float], limits: dict[str, JointLimit]) -> dict[str, float]:
    """자세 전체를 관절 한계 안으로 자른다."""
    return {name: limits[name].clamp(float(value)) for name, value in pose.items() if name in limits}


def zero_pose() -> dict[str, float]:
    """모든 몸통 관절 0°, 그리퍼는 열림 상태인 기준 자세."""
    pose = {joint: 0.0 for joint in BODY_JOINTS}
    pose[GRIPPER] = 50.0
    return pose


def format_pose(pose: dict[str, float]) -> str:
    """로그 한 줄용 문자열."""
    return " ".join(f"{name}={pose[name]:.1f}" for name in JOINT_NAMES if name in pose)
