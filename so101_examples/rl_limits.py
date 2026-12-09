#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026  조의연
# SPDX-License-Identifier: GPL-3.0-only
"""[M8 / WBS 2.7] 강화학습 로봇 설정의 가동 한계를 가져온다.

출처: ``/data/src/isaac_so_arm101/src/isaac_so_arm101/robots/trs_so101``
    - ``urdf/so_arm101.urdf``  : 관절별 하드 한계 [rad]
    - ``so_arm101.py`` 의 ``SO_ARM101_CFG.soft_joint_pos_limit_factor = 0.9``

Isaac Lab 은 URDF 한계를 그대로 쓰지 않고, 범위 중앙을 기준으로
``soft_joint_pos_limit_factor`` 를 곱한 **소프트 한계** 안에서 학습한다.
레거시 제어도 같은 범위를 쓰면 M9 의 "레거시 vs ACT" 비교에서
두 방식이 동일한 작업 공간을 쓰게 되고, 기구 하드스톱과도 여유가 생긴다.

좌표 변환:
    URDF 는 URDF 원점 기준 라디안이고, 이 프로그램은 LeRobot ``degrees`` 모드
    (0° = 캘리브레이션 범위의 중앙)를 쓴다. 이 저장소의 Sim2Real 규약
    (``so101_ppo/so101_deploy/spec.py``)은 **캘리브레이션 범위 전체를 관절
    한계 범위 전체에 선형 대응**시키므로, 캘리브레이션 중앙 = URDF 범위 중앙이다.
    따라서 GUI 각도 한계는 중앙 기준 ±(soft_factor × 범위/2) 가 된다.
    그리퍼는 0~100 % 로 대응된다.
"""

from __future__ import annotations

import json
import math
import os
import xml.etree.ElementTree as ET
from pathlib import Path

from joint_spec import BODY_JOINTS, GRIPPER, JOINT_NAMES, JointLimit

#: 강화학습 로봇 설정 위치. 개발 PC 에만 있고 교육용 PC 에는 없다.
#: 다른 곳에 있다면 SO101_RL_URDF 환경변수로 지정한다.
RL_ROBOT_DIR = Path("/data/src/isaac_so_arm101/src/isaac_so_arm101/robots/trs_so101")
RL_URDF_PATH = Path(os.environ.get("SO101_RL_URDF") or (RL_ROBOT_DIR / "urdf" / "so_arm101.urdf"))

#: URDF 로부터 뽑아 이 프로젝트에 넣어 둔 한계표. 교육용 PC 의 정상 경로다.
BUNDLED_LIMITS_PATH = Path(__file__).resolve().parent / "rl_joint_limits.json"

#: SO_ARM101_CFG.soft_joint_pos_limit_factor 와 같은 값으로 유지할 것
SOFT_LIMIT_FACTOR = 0.9

# URDF 를 읽지 못하는 PC(복제본 등)를 위한 기본값.
# 위 URDF + soft_factor 0.9 로 계산한 결과를 그대로 적어 둔 것이다.
# URDF 가 바뀌면 이 표도 함께 갱신할 것.
FALLBACK_RL_LIMITS: dict[str, JointLimit] = {
    "shoulder_pan": JointLimit(-99.00, 99.00, "deg"),
    "shoulder_lift": JointLimit(-90.00, 90.00, "deg"),
    "elbow_flex": JointLimit(-87.15, 87.15, "deg"),
    "wrist_flex": JointLimit(-85.50, 85.50, "deg"),
    "wrist_roll": JointLimit(-144.00, 144.00, "deg"),
    GRIPPER: JointLimit(5.00, 95.00, "percent"),
}


def _parse_urdf_limits(path: Path) -> dict[str, tuple[float, float]]:
    """URDF 에서 관절별 (lower, upper) 를 라디안으로 읽는다."""
    root = ET.parse(path).getroot()
    limits: dict[str, tuple[float, float]] = {}
    for joint in root.findall("joint"):
        name = joint.get("name")
        limit = joint.find("limit")
        if name not in JOINT_NAMES or limit is None:
            continue
        lower, upper = limit.get("lower"), limit.get("upper")
        if lower is None or upper is None:
            continue
        limits[name] = (float(lower), float(upper))
    return limits


def _load_bundled_limits() -> tuple[dict[str, JointLimit], str] | None:
    """프로젝트에 내장된 한계표(rl_joint_limits.json)를 읽는다."""
    try:
        data = json.loads(BUNDLED_LIMITS_PATH.read_text(encoding="utf-8"))
        entries = data["joints"]
        limits = {
            joint: JointLimit(float(entries[joint]["lo"]), float(entries[joint]["hi"]), entries[joint]["unit"])
            for joint in JOINT_NAMES
        }
    except (OSError, KeyError, ValueError, TypeError):
        return None
    factor = data.get("soft_limit_factor", "?")
    return limits, f"{BUNDLED_LIMITS_PATH.name} (강화학습 URDF 에서 추출, soft_factor {factor})"


def load_rl_limits(urdf_path: Path | None = None) -> tuple[dict[str, JointLimit], str]:
    """강화학습 설정의 소프트 한계를 GUI 각도 공간으로 변환해 돌려준다.

    출처 우선순위:
        1. 강화학습 저장소의 URDF — 개발 PC 에서 최신 값을 그대로 반영한다
        2. 이 프로젝트에 내장된 ``rl_joint_limits.json`` — 교육용 PC 의 정상 경로
        3. 코드에 적힌 :data:`FALLBACK_RL_LIMITS` — 위 둘이 모두 없을 때

    Returns:
        (관절 한계, 출처 설명)
    """
    path = urdf_path or RL_URDF_PATH
    try:
        raw = _parse_urdf_limits(path)
        missing = [j for j in JOINT_NAMES if j not in raw]
        if missing:
            raise ValueError(f"URDF 에 관절 누락: {', '.join(missing)}")
    except (OSError, ET.ParseError, ValueError):
        bundled = _load_bundled_limits()
        if bundled is not None:
            return bundled
        return dict(FALLBACK_RL_LIMITS), "코드 내장 기본값 (URDF · rl_joint_limits.json 모두 없음)"

    limits: dict[str, JointLimit] = {}
    for joint, (lower, upper) in raw.items():
        half_deg = math.degrees(upper - lower) / 2.0
        # 소수점 둘째 자리에서 정리한다. 그대로 두면 0.9 곱셈의 부동소수점 오차로
        # 85.5 가 85.49999… 처럼 남아 슬라이더 눈금이 어긋난다.
        soft_half = round(half_deg * SOFT_LIMIT_FACTOR, 2)
        if joint == GRIPPER:
            # 그리퍼는 0~100 % 로 대응. 중앙(50%) 기준으로 같은 비율을 적용한다.
            margin = round(50.0 - 50.0 * SOFT_LIMIT_FACTOR, 2)
            limits[joint] = JointLimit(margin, 100.0 - margin, "percent")
        else:
            # degrees 모드의 0° 는 캘리브레이션 중앙 = URDF 범위 중앙이므로 대칭이 된다.
            limits[joint] = JointLimit(-soft_half, soft_half, "deg")
    return limits, f"{path} (soft_factor {SOFT_LIMIT_FACTOR})"


def regenerate_bundled(urdf_path: Path | None = None) -> Path:
    """URDF 에서 한계를 다시 뽑아 rl_joint_limits.json 을 갱신한다.

    강화학습 쪽 URDF 나 soft_limit_factor 가 바뀌면 개발 PC 에서 이걸 실행해
    교육용 PC 로 배포되는 표를 최신화한다.
    """
    path = urdf_path or RL_URDF_PATH
    raw = _parse_urdf_limits(path)
    limits, _ = load_rl_limits(path)
    payload = {
        "format": "so101-rl-joint-limits",
        "version": 1,
        "source_urdf": str(path),
        "soft_limit_factor": SOFT_LIMIT_FACTOR,
        "joints": {
            joint: {
                "lo": round(limits[joint].lo, 2),
                "hi": round(limits[joint].hi, 2),
                "unit": limits[joint].unit,
                "urdf_rad": [round(raw[joint][0], 6), round(raw[joint][1], 6)],
            }
            for joint in JOINT_NAMES
        },
    }
    BUNDLED_LIMITS_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return BUNDLED_LIMITS_PATH


def intersect(a: dict[str, JointLimit], b: dict[str, JointLimit]) -> dict[str, JointLimit]:
    """두 한계 중 더 좁은 쪽을 관절별로 취한다.

    캘리브레이션 한계(이 팔의 실제 가동 범위)와 강화학습 소프트 한계(정책이
    유효하다고 보는 범위)는 둘 다 지켜야 하므로 교집합을 쓴다.
    """
    merged: dict[str, JointLimit] = {}
    for joint in set(a) | set(b):
        if joint not in a:
            merged[joint] = b[joint]
        elif joint not in b:
            merged[joint] = a[joint]
        else:
            merged[joint] = JointLimit(max(a[joint].lo, b[joint].lo), min(a[joint].hi, b[joint].hi), a[joint].unit)
    return merged


def describe(limits: dict[str, JointLimit]) -> str:
    """로그 한 줄용 요약."""
    parts = []
    for joint in JOINT_NAMES:
        if joint not in limits:
            continue
        limit = limits[joint]
        if joint in BODY_JOINTS and abs(limit.lo + limit.hi) < 0.01:
            parts.append(f"{joint} ±{limit.hi:.1f}°")
        else:
            unit = "%" if limit.unit == "percent" else "°"
            parts.append(f"{joint} {limit.lo:.1f}~{limit.hi:.1f}{unit}")
    return ", ".join(parts)


if __name__ == "__main__":
    import sys

    if "--regenerate" in sys.argv:
        out = regenerate_bundled()
        print(f"갱신 완료: {out}")
    limits, source = load_rl_limits()
    print(f"출처: {source}")
    print(describe(limits))
