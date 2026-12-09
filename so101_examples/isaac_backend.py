#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-only
"""Isaac Sim 백엔드 — 실물 대신 Isaac Sim 속 SO-ARM101 을 움직인다.

구성 (프로세스 2개)::

    [Isaac Sim 쪽]  isaac_sim/so101_isaac_server.py   ← ./run_isaac_sim.sh 로 실행
                    SO-ARM101 을 불러와 물리 시뮬레이션을 돌리고, TCP(127.0.0.1:50101)로 명령을 받는다.
    [예제 쪽]       examples/robot_helper.Robot → IsaacSimBackend (이 파일)
                    edu_legacy 의 실물 백엔드(LeRobotBackend)와 **같은 메서드** 로 서버와 통신한다.

예제(01~05)는 edu_legacy/examples 와 같은 코드다::

    cd examples && python 01_read_one_joint.py

왜 두 프로세스인가:
    Isaac Sim 은 주 스레드에서 화면과 물리를 계속 돌려야 한다. 예제는 ``input()`` · ``time.sleep()``
    으로 멈춰 서는 코드라 같은 프로세스에 넣으면 그동안 화면이 얼어 버린다.
    실물 로봇이 '별도 장치' 인 것처럼 시뮬레이터도 별도 프로세스로 두면 예제 쪽 동작이 실물과 같아진다.
    이 파일은 표준 라이브러리만 쓰므로 LeRobot 환경이든 시스템 python3 든 상관없다.

단위 (실물과 같다):
    몸통 5축 — LeRobot degrees (0° = 캘리브레이션 중앙),  그리퍼 — 0~100 %
    서버(Isaac)는 URDF 관절각 [rad] 만 다룬다. 변환은 :class:`SimJointMap` 이 맡는다.
"""

from __future__ import annotations

import json
import math
import os
import socket
import threading

from dataclasses import dataclass

from joint_frame import VERIFIED, JointFrame, assumed_frame, load_joint_frame
from joint_spec import BODY_JOINTS, GRIPPER, JOINT_NAMES, MAX_RELATIVE_TARGET, JointLimit, clamp_pose
from rl_limits import load_rl_limits

#: 캘리브레이션 파일 이름의 기본값 (edu_legacy/backends.py 와 같다). 영점 파일을 고를 때 쓴다.
DEFAULT_ROBOT_ID = "my_awesome_follower_arm"


class BackendError(RuntimeError):
    """백엔드에서 발생한 오류 (edu_legacy/backends.py 와 같은 이름)."""


@dataclass(frozen=True)
class MotorHealth:
    """서보 1개의 상태 (edu_legacy/backends.py 와 같은 모양). 시뮬레이션에서는 늘 정상값."""

    temperature_c: float
    load_pct: float
    voltage_v: float
    status: int


#: 서버 주소. 바꾸려면 서버 실행 시 --port, 예제 쪽은 SO101_ISAAC_HOST / SO101_ISAAC_PORT.
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 50101

#: URDF 의 그리퍼 관절 범위 [rad]. 0 % = lower(닫힘), 100 % = upper(열림) 에 선형 대응한다
#: (rl_limits.py 의 규약과 같다).
GRIPPER_URDF_RAD = (-0.174533, 1.74533)

#: URDF 의 몸통 관절 하드 한계 [rad] (so_arm101.urdf). 시뮬레이션 팔이 하드스톱에 붙어
#: '도착 못 함' 상태로 버티지 않도록, 이 범위 밖의 명령은 클라이언트에서 미리 자른다.
URDF_BODY_RAD: dict[str, tuple[float, float]] = {
    "shoulder_pan": (-1.91986, 1.91986),
    "shoulder_lift": (-1.74533, 1.74533),
    "elbow_flex": (-1.69, 1.69),
    "wrist_flex": (-1.65806, 1.65806),
    "wrist_roll": (-2.74385, 2.84121),
}


# ---------------------------------------------------------------- 단위 변환


def load_sim_frame(robot_id: str) -> JointFrame:
    """시뮬레이션에 쓸 영점(GUI 각도 ↔ URDF 각도)을 고른다.

    - 이 로봇 ID 의 영점 파일이 **검증됨** 이면 그것을 쓴다 → 같은 숫자를 주면
      Isaac 속 팔이 **그 실물 팔과 같은 자세**를 잡는다.
    - 없거나 맞지 않으면 이상적인 팔(GUI 0° = URDF 범위 중앙)로 계산한다 (모의 실행과 같다).
    - ``SO101_ISAAC_FRAME=ideal`` 이면 영점 파일이 있어도 이상적인 팔로 계산한다.
    """
    if os.environ.get("SO101_ISAAC_FRAME", "").lower() == "ideal":
        return assumed_frame("이상적인 팔", "SO101_ISAAC_FRAME=ideal — GUI 0° = URDF 범위 중앙")
    frame = load_joint_frame(robot_id)
    if frame.status == VERIFIED:
        return frame
    return assumed_frame("이상적인 팔", f"영점 파일을 쓰지 않음 ({frame.status}) — GUI 0° = URDF 범위 중앙")


class SimJointMap:
    """LeRobot 단위(도 · %) ↔ URDF 관절각 [rad]."""

    def __init__(self, frame: JointFrame) -> None:
        self.frame = frame

    def to_rad(self, pose: dict[str, float]) -> dict[str, float]:
        """일부 관절만 있어도 된다. 있는 관절만 바꾼다."""
        out = {
            j: self.frame.sign[j] * math.radians(float(v)) + self.frame.offset_rad[j]
            for j, v in pose.items()
            if j in BODY_JOINTS
        }
        if GRIPPER in pose:
            lo, hi = GRIPPER_URDF_RAD
            out[GRIPPER] = lo + (hi - lo) * float(pose[GRIPPER]) / 100.0
        return out

    def to_gui(self, q_rad: dict[str, float]) -> dict[str, float]:
        out = {
            j: math.degrees((float(v) - self.frame.offset_rad[j]) / self.frame.sign[j])
            for j, v in q_rad.items()
            if j in BODY_JOINTS
        }
        if GRIPPER in q_rad:
            lo, hi = GRIPPER_URDF_RAD
            out[GRIPPER] = (float(q_rad[GRIPPER]) - lo) / (hi - lo) * 100.0
        return out

    def limits(self) -> dict[str, JointLimit]:
        """실물과 같은 강화학습 소프트 한계 ∩ 이 영점으로 옮긴 URDF 하드 한계 (GUI 단위)."""
        rl, _ = load_rl_limits()
        out = dict(rl)
        for j, (lo_rad, hi_rad) in URDF_BODY_RAD.items():
            a = self.to_gui({j: lo_rad})[j]
            b = self.to_gui({j: hi_rad})[j]
            lo, hi = min(a, b), max(a, b)
            # 하드스톱 바로 앞에서 멈추도록 1° 여유
            lo, hi = max(rl[j].lo, lo + 1.0), min(rl[j].hi, hi - 1.0)
            if lo < hi:
                out[j] = JointLimit(round(lo, 2), round(hi, 2), rl[j].unit)
        return out


# ---------------------------------------------------------------- 통신 (JSON 한 줄 = 메시지 하나)


def encode(message: dict) -> bytes:
    return (json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8")


def decode(line: bytes) -> dict:
    return json.loads(line.decode("utf-8"))


class IsaacSimBackend:
    """Isaac Sim 서버에 붙는 백엔드. edu_legacy ``backends.RobotBackend`` 와 같은 메서드를 가진다.

    실물(LeRobotBackend)·모의(MockBackend)와 같은 규칙을 지킨다:
        - 관절 한계 밖의 값은 자른다
        - 1회 명령의 변화량은 ``MAX_RELATIVE_TARGET`` (20°) 까지만
        - 토크 off 상태에서는 관절값을 보낼 수 없다
        - 연결하면 토크 on (지금 자세 유지), 연결을 끊으면 토크 off
    """

    name = "Isaac Sim"

    def __init__(self, robot_id: str = DEFAULT_ROBOT_ID, host: str | None = None, port: int | None = None) -> None:
        self._lock = threading.RLock()
        self._host = host or os.environ.get("SO101_ISAAC_HOST") or DEFAULT_HOST
        self._port = int(port or os.environ.get("SO101_ISAAC_PORT") or DEFAULT_PORT)
        self._robot_id = robot_id or DEFAULT_ROBOT_ID
        self._sock: socket.socket | None = None
        self._reader = None
        self._torque = True
        self.map = SimJointMap(load_sim_frame(self._robot_id))
        self._limits = self.map.limits()
        self.limit_source = "강화학습 소프트 한계 ∩ URDF (Isaac Sim)"
        self.connect_note = f"영점: {self.map.frame.status} — {self.map.frame.note}"
        self.health = {j: MotorHealth(30.0, 0.0, 12.0, 0) for j in JOINT_NAMES}

    # -- 통신

    def _call(self, op: str, **fields) -> dict:
        with self._lock:
            if self._sock is None:
                raise BackendError("Isaac Sim 에 연결되어 있지 않습니다.")
            try:
                self._sock.sendall(encode({"op": op, **fields}))
                line = self._reader.readline()
            except OSError as exc:
                self._close_socket()
                raise BackendError(f"Isaac Sim 과 통신하지 못했습니다: {exc}") from exc
            if not line:
                self._close_socket()
                raise BackendError("Isaac Sim 이 연결을 끊었습니다. (Isaac Sim 창을 닫았나요?)")
            reply = decode(line)
            if not reply.get("ok"):
                raise BackendError(f"Isaac Sim 오류: {reply.get('error')}")
            return reply

    def _close_socket(self) -> None:
        for closable in (self._reader, self._sock):
            try:
                if closable is not None:
                    closable.close()
            except OSError:
                pass
        self._sock = None
        self._reader = None

    # -- RobotBackend

    def connect(self) -> None:
        with self._lock:
            try:
                sock = socket.create_connection((self._host, self._port), timeout=5.0)
            except OSError as exc:
                raise BackendError(
                    f"Isaac Sim 서버({self._host}:{self._port})에 연결할 수 없습니다: {exc}\n"
                    "  다른 터미널에서 Isaac Sim 을 먼저 띄우세요:\n"
                    "    ~/edu_isaac/so101_examples/run_isaac_sim.sh\n"
                    "  창에 로봇이 보이고 '[ISAAC] 대기 중' 이 나온 뒤 예제를 실행합니다."
                ) from exc
            sock.settimeout(10.0)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self._sock = sock
            self._reader = sock.makefile("rb")
            self._call("hello", robot_id=self._robot_id)
            # 실물(LeRobot)은 연결하면 토크가 켜지고 지금 자세를 유지한다.
            self._call("torque", on=True)
            self._torque = True

    def disconnect(self) -> list[str]:
        with self._lock:
            if self._sock is None:
                return []
            problems = []
            try:
                # 실물과 같다: disable_torque_on_disconnect=True
                self._call("torque", on=False)
            except BackendError as exc:
                problems.append(str(exc))
            self._close_socket()
            return problems

    def is_connected(self) -> bool:
        with self._lock:
            return self._sock is not None

    def _read_rad(self) -> dict[str, float]:
        return self._call("read")["q"]

    def read_joints(self) -> dict[str, float]:
        with self._lock:
            gui = self.map.to_gui(self._read_rad())
            return {j: gui[j] for j in JOINT_NAMES if j in gui}

    def write_joints(self, targets: dict[str, float]) -> dict[str, float]:
        with self._lock:
            if self._sock is None:
                raise BackendError("Isaac Sim 에 연결되어 있지 않습니다.")
            if not self._torque:
                raise BackendError("토크가 해제된 상태에서는 관절값을 보낼 수 없습니다.")
            safe = clamp_pose(targets, self._limits)
            current = self.read_joints()
            # 실물의 max_relative_target 과 같은 제한
            for joint, value in safe.items():
                delta = value - current[joint]
                if abs(delta) > MAX_RELATIVE_TARGET:
                    safe[joint] = current[joint] + math.copysign(MAX_RELATIVE_TARGET, delta)
            self._call("target", q=self.map.to_rad(safe))
            return safe

    def set_torque(self, enabled: bool) -> None:
        with self._lock:
            self._call("torque", on=bool(enabled))
            self._torque = bool(enabled)

    def hold(self) -> None:
        with self._lock:
            if self._torque:
                self._call("hold")

    def torque_enabled(self) -> bool:
        with self._lock:
            return self._torque

    def limits(self) -> dict[str, JointLimit]:
        with self._lock:
            return dict(self._limits)

    def read_health(self) -> dict[str, MotorHealth]:
        """시뮬레이션에는 서보 온도·전압이 없다. 정상값을 돌려준다."""
        with self._lock:
            if self._sock is None:
                raise BackendError("Isaac Sim 에 연결되어 있지 않습니다.")
            return dict(self.health)

    def disable_torque_for(self, motors: list[str]) -> list[str]:
        with self._lock:
            try:
                self._call("limp", joints=list(motors))
            except BackendError as exc:
                return [str(exc)]
            return []
