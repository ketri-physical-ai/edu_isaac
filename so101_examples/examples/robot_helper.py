#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026  조의연
# SPDX-License-Identifier: GPL-3.0-only
"""초보자용 로봇 도우미 (Isaac Sim 판) — examples 폴더의 예제들이 함께 쓰는 공통 모듈.

edu_legacy/examples/robot_helper.py 와 **같은 사용법(Robot 클래스 · 메서드)** 을 가진다.
그래서 예제 01~05 는 edu_legacy 와 한 글자도 다르지 않다.
다른 점은 하나 — 실물 USB 포트 대신 **Isaac Sim 속 SO-ARM101** 에 연결한다.

    먼저 Isaac Sim 을 띄운다:   ../run_isaac_sim.sh
    그 다음 예제를 실행한다:   python 01_read_one_joint.py

포트 인자('/dev/ttyACM0' 등)는 실물과 코드를 같게 두려고 받기만 하고 쓰지 않는다.
로봇 ID 는 영점 파일(zero_offsets/<ID>.json)을 고르는 데 쓴다.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

# 이 폴더의 부모(프로젝트 루트)에 있는 모듈을 쓰기 위한 준비.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from isaac_backend import DEFAULT_ROBOT_ID, BackendError, IsaacSimBackend  # noqa: E402
from joint_spec import GRIPPER, JOINT_LABELS_KO, JOINT_NAMES  # noqa: E402

#: 한 번에 보낼 수 있는 최대 이동량(도). 이보다 멀면 나눠서 보낸다.
_한걸음 = 5.0
#: 나눠 보낼 때의 간격(초)
_간격 = 0.05

#: 쓸 수 있는 관절 이름 6개
관절목록 = JOINT_NAMES

#: 쉬는 자세 — 끝내기 전에 이 자세로 돌아간다. 연결을 끊으면 토크 off 가 되므로
#: 팔이 떨어지지 않는 자세여야 한다. 로봇마다 다르니 실물에서 재서 넣는다.
HOME_POSE = {
    "shoulder_pan": 0.0,
    "shoulder_lift": -90.0,
    "elbow_flex": 10.0,
    "wrist_flex": 90.0,
    "wrist_roll": 0.0,
    "gripper": 10.0,
}

CALIBRATION_DIR = Path.home() / ".cache/huggingface/lerobot/calibration/robots/so_follower"


def _로봇ID_찾기() -> str:
    """캘리브레이션 파일 이름에서 로봇 ID 를 찾는다. 없으면 기본 ID. (영점 파일 선택용)"""
    파일들 = sorted(CALIBRATION_DIR.glob("*.json"))
    return 파일들[0].stem if 파일들 else DEFAULT_ROBOT_ID


class Robot:
    """로봇 하나를 다루는 도우미.

    사용법::

        robot = Robot()                     # 연결
        angle = robot.read("shoulder_pan")  # 관절 하나 읽기
        robot.close()                       # 해제
    """

    def __init__(self, port: str | None = None, robot_id: str | None = None) -> None:
        # port 는 실물 예제와 코드를 같게 두려고 받기만 한다 (Isaac Sim 에는 USB 포트가 없다).
        robot_id = robot_id or _로봇ID_찾기()
        self._backend = IsaacSimBackend(robot_id=robot_id)
        try:
            self._backend.connect()
        except BackendError as 오류:
            raise SystemExit(f"연결하지 못했습니다.\n{오류}") from 오류
        print(f"로봇에 연결했습니다. ({self._backend.name})")
        print(f"  ({self._backend.connect_note})")
        # Ctrl+C 를 누르면 KeyboardInterrupt 로 예제가 끝나는데, 그때 아래 _멈춤 이 불린다.
        # (신호 처리기 안에서 바로 로봇에 명령하지 않는 이유: Ctrl+C 가 통신 도중에 끼어들면
        #  포트가 '사용 중' 으로 남아 명령이 실패한다. 예외로 빠져나온 뒤에 처리해야 안전하다.)
        self._원래_예외처리 = sys.excepthook
        sys.excepthook = self._예외처리

    def _예외처리(self, 종류, 예외, 추적) -> None:
        if not issubclass(종류, KeyboardInterrupt):
            # 예제 코드의 오류 — 오류 내용을 보여 준 뒤 로봇은 똑같이 멈춰 세운다.
            self._원래_예외처리(종류, 예외, 추적)
        self._멈춤()

    def _멈춤(self) -> None:
        """그 자리에서 멈추고(토크 on 유지), 어떻게 끝낼지 묻는다.

        토크 off 하면 팔이 중력으로 떨어지고, 바로 쉬는 자세로 보내면 멈추라는 순간에
        팔이 크게 움직인다. 그래서 먼저 세운 뒤 사람이 고르게 한다.
        """
        if not self._backend.is_connected():
            return  # 이미 close() 한 뒤
        print("\n멈췄습니다.")
        try:
            if self._backend.torque_enabled():
                self._backend.hold()
                print("  그 자리에서 자세를 유지하고 있습니다 (토크 on).")
                print("  Enter  → 쉬는 자세로 돌아간 뒤 끝냅니다")
                print("  Ctrl+C → 그 자리에서 토크 off 하고 끝냅니다 (팔이 떨어지니 손으로 받치세요)")
                input("  선택: ")
                self.home()
        except KeyboardInterrupt:
            print()
            try:
                self._backend.hold()
            except BackendError:
                pass
        except EOFError:
            print("\n  입력을 받을 수 없어 토크 off 하고 끝냅니다.")
        except BackendError as 오류:
            print(f"\n  멈춰 세우지 못했을 수 있습니다: {오류}")
            print("  위험하면 서보 전원을 끄세요.")
        self.close()

    def read(self, 관절이름: str) -> float:
        """관절 하나의 현재 각도를 읽는다. 그리퍼는 0~100 % 이다."""
        if 관절이름 not in 관절목록:
            raise SystemExit(
                f"'{관절이름}' 은(는) 없는 관절 이름입니다.\n"
                f"  쓸 수 있는 이름: {', '.join(관절목록)}"
            )
        값 = self._backend.read_joints()[관절이름]
        return round(값, 2)

    def unit(self, 관절이름: str) -> str:
        """그 관절의 단위. 그리퍼는 퍼센트, 나머지는 도(°)."""
        return "%" if 관절이름 == GRIPPER else "도"

    def label(self, 관절이름: str) -> str:
        """그 관절의 한글 이름."""
        return JOINT_LABELS_KO.get(관절이름, 관절이름)

    def torque_off(self) -> None:
        """토크 off : 로봇을 직접(손으로) 움직일 수 있게 된다."""
        self._backend.set_torque(False)
        print("토크 off 했습니다. 팔을 손으로 움직일 수 있습니다.")

    def torque_on(self) -> None:
        """토크 on : 로봇이 모터로 움직인다. 자세를 스스로 유지하고 명령을 따르게 된다."""
        self._backend.set_torque(True)
        print("토크 on 했습니다. 이제 명령대로 움직입니다.")

    def move(self, 관절이름: str, 목표각도: float) -> float:
        """관절 하나를 목표 각도로 움직이고, 다 움직일 때까지 기다린다.

        멀리 갈수록 여러 번에 나눠 보내므로 갑자기 튀지 않는다.
        관절 한계를 넘는 값은 한계까지만 움직인다.

        Returns:
            다 움직인 뒤의 실제 각도.
        """
        if 관절이름 not in 관절목록:
            raise SystemExit(
                f"'{관절이름}' 은(는) 없는 관절 이름입니다.\n"
                f"  쓸 수 있는 이름: {', '.join(관절목록)}"
            )
        한계 = self._backend.limits()[관절이름]
        목표 = 한계.clamp(float(목표각도))
        if 목표 != float(목표각도):
            print(f"  (한계를 넘어 {목표} 까지만 움직입니다. 허용 범위 {한계.lo} ~ {한계.hi})")

        try:
            마감 = time.monotonic() + 10.0  # 아무리 멀어도 10초 안에 끝낸다
            while time.monotonic() < 마감:
                자세 = self._backend.read_joints()
                남은거리 = 목표 - 자세[관절이름]
                if abs(남은거리) < 0.2:
                    break
                한걸음만큼 = max(-_한걸음, min(_한걸음, 남은거리))
                자세[관절이름] = 자세[관절이름] + 한걸음만큼
                self._backend.write_joints(자세)
                time.sleep(_간격)
            # 목표값을 잠깐 더 유지해서 끝까지 따라오게 한다.
            자세 = self._backend.read_joints()
            자세[관절이름] = 목표
            for _ in range(6):
                self._backend.write_joints(자세)
                time.sleep(_간격)
        except BackendError as 오류:
            raise SystemExit(
                f"움직이지 못했습니다.\n{오류}\n"
                "  토크 off 상태라면 robot.torque_on() 을 먼저 부르세요."
            ) from 오류
        도착 = self.read(관절이름)
        print(f"이동 완료: {관절이름} = {도착} {self.unit(관절이름)}")
        return 도착

    def pose(self) -> dict[str, float]:
        """지금 자세 전체(관절 6개)를 한꺼번에 읽는다.

        :meth:`read` 는 관절 하나만 읽지만, 이건 6개를 통째로 읽어
        '자세' 하나로 다룬다. 티칭에서 지금 모습을 저장할 때 쓴다.
        """
        return {이름: round(값, 2) for 이름, 값 in self._backend.read_joints().items()}

    def move_to(self, 목표자세: dict[str, float], 조용히: bool = False) -> dict[str, float]:
        """자세 전체로 움직인다. 관절 6개가 **함께** 움직인다.

        :meth:`move` 를 관절마다 따로 부르면 하나씩 차례로 움직여 경로가 꺾이지만,
        이건 모든 관절의 남은 거리를 같은 비율로 나눠 보내므로 부드럽게 간다.
        가르친 자세를 그대로 재현하려면 이렇게 해야 한다.

        Returns:
            다 움직인 뒤의 실제 자세.
        """
        # 이름이 하나라도 틀리면 알려준다. 조용히 넘어가면 "왜 안 움직이지?" 가 된다.
        틀린이름 = [이름 for 이름 in 목표자세 if 이름 not in 관절목록]
        if 틀린이름:
            raise SystemExit(
                f"없는 관절 이름이 있습니다: {', '.join(틀린이름)}\n"
                f"  쓸 수 있는 이름: {', '.join(관절목록)}"
            )
        if not 목표자세:
            raise SystemExit("움직일 관절이 없습니다. 자세에 관절을 하나 이상 적으세요.")

        한계 = self._backend.limits()
        목표 = {이름: 한계[이름].clamp(float(값)) for 이름, 값 in 목표자세.items()}
        넘은것 = [이름 for 이름 in 목표 if 목표[이름] != float(목표자세[이름])]
        for 이름 in 넘은것:
            한 = 한계[이름]
            print(f"  ({이름} 은(는) 한계를 넘어 {목표[이름]} 까지만 갑니다. 허용 {한.lo} ~ {한.hi})")

        try:
            마감 = time.monotonic() + 5.0  # 아무리 멀어도 15초 안에 끝낸다
            while time.monotonic() < 마감:
                자세 = self._backend.read_joints()
                남은거리 = {이름: 목표[이름] - 자세[이름] for 이름 in 목표}
                가장먼거리 = max(abs(값) for 값 in 남은거리.values())
                if 가장먼거리 < 0.2:
                    break
                # 가장 먼 관절이 한 걸음(5도)을 넘지 않도록 전체를 같은 비율로 줄인다.
                비율 = min(1.0, _한걸음 / 가장먼거리)
                self._backend.write_joints(
                    {이름: 자세[이름] + 남은거리[이름] * 비율 for 이름 in 목표}
                )
                time.sleep(_간격)
            # 목표값을 잠깐 더 유지해서 끝까지 따라오게 한다.
            for _ in range(6):
                self._backend.write_joints(목표)
                time.sleep(_간격)
        except BackendError as 오류:
            raise SystemExit(
                f"움직이지 못했습니다.\n{오류}\n"
                "  토크 off 상태라면 robot.torque_on() 을 먼저 부르세요."
            ) from 오류

        도착 = self.pose()
        if not 조용히:
            print("  이동 완료:", " ".join(f"{이름}={도착[이름]}" for 이름 in 관절목록 if 이름 in 도착))
        return 도착

    def home(self) -> dict[str, float]:
        """쉬는 자세(HOME_POSE)로 돌아간다.

        close() 는 토크 off 를 하므로, 그 전에 부르면 팔이 떨어지지 않는다.
        """
        if not self._backend.torque_enabled():
            self.torque_on()
        print("쉬는 자세로 돌아갑니다...")
        return self.move_to(HOME_POSE)

    def close(self) -> None:
        """연결을 끊는다 (토크 off)."""
        문제들 = self._backend.disconnect()
        for 문제 in 문제들:
            print(f"  [주의] {문제}")
        print("연결을 끊었습니다.")
