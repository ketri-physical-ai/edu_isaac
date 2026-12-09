#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-only
"""Isaac Sim 에 SO-ARM101 을 띄우고, 예제(examples/robot_helper)의 명령을 받아 움직인다.

Isaac Lab 을 쓰지 않는다. **Isaac Sim 자체(python.sh · SimulationApp)** 만으로 동작하므로
Isaac Sim 화면(Stage · Property · 타임라인 Play/Pause)을 그대로 보며 수업할 수 있다.

하는 일:
    1) URDF(isaac_so_arm101 의 so_arm101.urdf) → USD 변환 (처음 한 번, isaac_sim/assets/ 에 저장)
    2) 스테이지에 로봇을 올리고 관절 드라이브(PD 게인 · 토크 · 속도 상한)를 설정
    3) TCP(127.0.0.1:50101) 로 예제의 명령을 받아 관절 목표를 준다

통신 (JSON 한 줄 = 메시지 하나, 예제 쪽은 ../isaac_backend.py)::

    {"op": "read"}                      → {"ok": true, "q": {관절: rad}, "torque": bool}
    {"op": "target", "q": {관절: rad}}   → 위치 목표 (토크 on 일 때 PD 로 따라간다)
    {"op": "torque", "on": bool}         → 토크 on/off (off = 관절 강성 0, 손으로 움직일 수 있음)
    {"op": "hold"}                       → 지금 자세를 목표로 (그 자리에 멈춤)
    {"op": "limp", "joints": [...]}      → 일부 관절만 토크 off (보호 정지)

실행 (../run_isaac_sim.sh 가 대신 실행)::

    /data/src/isaacsim/_build/linux-x86_64/release/python.sh isaac_sim/so101_isaac_server.py [--gravity] [--headless]

토크 off 일 때 팔을 '손으로' 움직이는 방법 (02 · 05 예제):
    1) 'SO-ARM101 손 조작' 창의 슬라이더를 끈다
    2) 뷰포트에서 Shift + 마우스 왼쪽 드래그로 링크를 잡아 끈다
"""

from __future__ import annotations

import argparse
import queue
import socket
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent  # isaac_sim/
ROOT = HERE.parent  # so101_examples/
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(line_buffering=True)  # 파이프로 받아도 진행 상황이 바로 보이게

# 아래는 표준 라이브러리만 쓴다 (Isaac Sim 을 띄우기 전에 import 해도 된다).
from isaac_backend import (  # noqa: E402
    DEFAULT_HOST,
    DEFAULT_PORT,
    DEFAULT_ROBOT_ID,
    SimJointMap,
    decode,
    encode,
    load_sim_frame,
)
from joint_spec import JOINT_LABELS_KO, JOINT_NAMES  # noqa: E402
from rl_limits import RL_URDF_PATH  # noqa: E402

#: examples/robot_helper.HOME_POSE 와 같은 값 — 서버가 처음 뜰 때의 자세
START_POSE = {
    "shoulder_pan": 0.0,
    "shoulder_lift": -90.0,
    "elbow_flex": 10.0,
    "wrist_flex": 90.0,
    "wrist_roll": 0.0,
    "gripper": 10.0,
}

#: 관절 드라이브 — 강화학습 로봇 설정(isaac_so_arm101 의 SO_ARM101_CFG)과 같은 값.
#: 강성 [N·m/rad], 감쇠 [N·m·s/rad], 토크 상한 [N·m]. 속도 상한은 모든 관절 1.5 rad/s.
RL_STIFFNESS = {"shoulder_pan": 200.0, "shoulder_lift": 170.0, "elbow_flex": 120.0,
                "wrist_flex": 80.0, "wrist_roll": 50.0, "gripper": 60.0}
RL_DAMPING = {"shoulder_pan": 80.0, "shoulder_lift": 65.0, "elbow_flex": 45.0,
              "wrist_flex": 30.0, "wrist_roll": 20.0, "gripper": 20.0}
MAX_EFFORT = {j: 1.9 for j in JOINT_NAMES} | {"gripper": 2.5}
MAX_VELOCITY_RAD_S = 1.5
#: servo 모드의 감쇠 = 강성 / 이 값 → 시상수 0.05 s (실물 STS3215 처럼 목표를 빨리 따라간다)
SERVO_DAMPING_RATIO = 20.0

ROBOT_PATH = "/World/SO101"
ASSET_DIR = HERE / "assets"

parser = argparse.ArgumentParser(description="SO-ARM101 Isaac Sim 서버 (예제 01~05 용)")
parser.add_argument("--host", default=DEFAULT_HOST)
parser.add_argument("--port", type=int, default=DEFAULT_PORT)
parser.add_argument("--robot-id", default=DEFAULT_ROBOT_ID,
                    help="영점 파일(zero_offsets/<ID>.json)을 고르는 로봇 ID (default: %(default)s)")
parser.add_argument("--gravity", action="store_true",
                    help="로봇에 중력을 건다. 실물처럼 토크 off 하면 팔이 떨어진다 (기본: 중력 없음 — 손 조작이 쉽다)")
parser.add_argument("--gains", choices=("servo", "rl"), default="servo",
                    help="servo = 강성은 강화학습 값, 감쇠는 강성/20 — 실물 서보처럼 빠르게 따라감 (기본) / "
                         "rl = 강화학습 설정 그대로 (감쇠가 커서 느리다 — 예제의 이동 제한 시간 5초를 넘길 수 있다)")
parser.add_argument("--urdf", type=Path, default=RL_URDF_PATH,
                    help="SO-ARM101 URDF (default: %(default)s)")
parser.add_argument("--reconvert", action="store_true", help="URDF → USD 변환을 다시 한다")
parser.add_argument("--headless", action="store_true", help="창 없이 실행 (점검용)")
args_cli = parser.parse_args()

# ---- Isaac Sim(Kit) 을 가장 먼저 띄운다. 이후에야 omni / isaacsim / pxr 모듈을 import 할 수 있다. ----
from isaacsim import SimulationApp  # noqa: E402

simulation_app = SimulationApp({"headless": args_cli.headless})

import numpy as np  # noqa: E402
import omni.kit.app  # noqa: E402

_ext = omni.kit.app.get_app().get_extension_manager()
for _name in ("isaacsim.robot.schema", "isaacsim.asset.importer.urdf"):
    _ext.set_extension_enabled_immediate(_name, True)

import isaacsim.core.experimental.utils.stage as stage_utils  # noqa: E402
import omni.timeline  # noqa: E402
from isaacsim.core.experimental.prims import Articulation  # noqa: E402
from isaacsim.core.simulation_manager import SimulationManager  # noqa: E402


# ---------------------------------------------------------------- 로봇 USD 준비


def robot_usd() -> Path:
    """URDF → USD. 결과는 isaac_sim/assets/ 에 두고 다음부터는 그대로 쓴다."""
    urdf = args_cli.urdf
    out = ASSET_DIR / urdf.stem / f"{urdf.stem}.usda"
    if out.is_file() and not args_cli.reconvert:
        return out
    if not urdf.is_file():
        raise SystemExit(
            f"SO-ARM101 URDF 가 없습니다: {urdf}\n"
            "  isaac_so_arm101 이 다른 곳에 있다면 --urdf 로 so_arm101.urdf 를 지정하세요."
        )
    from isaacsim.asset.importer.urdf.impl import URDFImporter, URDFImporterConfig

    print(f"[ISAAC] URDF → USD 변환 (처음 한 번만): {urdf}")
    cfg = URDFImporterConfig()
    cfg.urdf_path = str(urdf)
    cfg.usd_path = str(ASSET_DIR)
    cfg.fix_base = True  # 받침대가 바닥에 고정된 팔
    cfg.allow_self_collision = False
    made = Path(URDFImporter(cfg).import_urdf())
    print(f"[ISAAC] 저장: {made}  (Isaac Sim 에서 File > Open 으로 직접 열어 볼 수도 있다)")
    return made


# ---------------------------------------------------------------- 통신 (별도 스레드)


class CommandServer:
    """예제의 요청을 받는다. 읽기는 최신 상태로 바로 답하고, 동작 명령은 큐에 넣어 주 루프가 처리한다.

    Isaac Sim 의 물리·화면은 주 스레드에서만 다뤄야 하므로 통신 스레드는 로봇을 직접 만지지 않는다.
    """

    def __init__(self, host: str, port: int) -> None:
        self.commands: queue.Queue = queue.Queue()
        self._state_lock = threading.Lock()
        self._state: dict = {"q": {}, "torque": True}
        try:
            self._listener = socket.create_server((host, port))
        except OSError as exc:
            raise SystemExit(f"{host}:{port} 를 열 수 없습니다 ({exc}). 서버가 이미 떠 있지 않은지 확인하세요.") from exc
        self._listener.settimeout(0.5)
        self._running = True
        threading.Thread(target=self._accept_loop, daemon=True).start()

    def publish(self, q_rad: dict[str, float], torque: bool) -> None:
        with self._state_lock:
            self._state = {"q": q_rad, "torque": torque}

    def close(self) -> None:
        self._running = False
        try:
            self._listener.close()
        except OSError:
            pass

    def _accept_loop(self) -> None:
        while self._running:
            try:
                conn, addr = self._listener.accept()
            except (TimeoutError, socket.timeout):
                continue
            except OSError:
                return
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            threading.Thread(target=self._client_loop, args=(conn, addr), daemon=True).start()

    def _client_loop(self, conn: socket.socket, addr) -> None:
        print(f"[ISAAC] 예제가 연결했습니다 {addr[0]}:{addr[1]}")
        reader = conn.makefile("rb")
        try:
            for line in reader:
                try:
                    reply = self._handle(decode(line))
                except (ValueError, KeyError, TypeError) as exc:
                    reply = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
                conn.sendall(encode(reply))
        except OSError:
            pass
        finally:
            reader.close()
            conn.close()
            print("[ISAAC] 예제 연결이 끊겼습니다 — 다음 연결을 기다립니다")

    def _handle(self, msg: dict) -> dict:
        op = msg["op"]
        if op == "read":
            with self._state_lock:
                return {"ok": True, **self._state}
        if op == "hello":
            return {"ok": True, "server": "so101_isaac_server", "joints": list(JOINT_NAMES)}
        if op == "target":
            q = {j: float(v) for j, v in msg["q"].items() if j in JOINT_NAMES}
            self.commands.put(("target", q))
            return {"ok": True}
        if op == "torque":
            done = threading.Event()
            self.commands.put(("torque", bool(msg["on"]), done))
            # 토크 전환은 다음 명령보다 먼저 반영돼야 하므로 주 루프가 처리할 때까지 기다린다.
            if not done.wait(5.0):
                return {"ok": False, "error": "Isaac Sim 이 응답하지 않습니다 — 타임라인이 Play 상태인지 확인하세요"}
            return {"ok": True}
        if op == "hold":
            self.commands.put(("hold",))
            return {"ok": True}
        if op == "limp":
            self.commands.put(("limp", [j for j in msg["joints"] if j in JOINT_NAMES]))
            return {"ok": True}
        return {"ok": False, "error": f"모르는 명령: {op}"}


# ---------------------------------------------------------------- 손 조작 창 (토크 off 일 때)


class HandPanel:
    """토크 off 일 때 슬라이더로 관절을 직접 돌린다 — 실물에서 손으로 팔을 잡고 옮기는 것에 해당한다.

    토크 on 일 때는 지금 관절값을 보여 주기만 한다 (예제가 움직이는 것을 지켜보는 모니터).
    """

    def __init__(self, limits) -> None:
        import omni.ui as ui

        self.pending: dict[str, float] = {}
        self._updating = False
        self._sliders = {}
        self.window = ui.Window("SO-ARM101 손 조작", width=380, height=300)
        with self.window.frame:
            with ui.VStack(spacing=4, height=0):
                self._status = ui.Label("", height=22)
                for joint in JOINT_NAMES:
                    lim = limits[joint]
                    unit = "%" if lim.unit == "percent" else "°"
                    with ui.HStack(height=24):
                        ui.Label(f"{JOINT_LABELS_KO[joint]} ({unit})", width=110)
                        slider = ui.FloatSlider(min=lim.lo, max=lim.hi, step=0.5)
                        slider.model.add_value_changed_fn(lambda m, j=joint: self._changed(j, m))
                        self._sliders[joint] = slider
                ui.Label("토크 off 일 때만 움직일 수 있습니다. (뷰포트에서 Shift+드래그도 가능)",
                         height=20, word_wrap=True)

    def _changed(self, joint: str, model) -> None:
        if not self._updating:
            self.pending[joint] = model.get_value_as_float()

    def refresh(self, gui_pose: dict[str, float], torque_on: bool, playing: bool) -> None:
        self._updating = True
        try:
            if not playing:
                self._status.text = "일시정지 — 타임라인 ▶(Play) 를 누르세요"
            elif torque_on:
                self._status.text = "토크 ON — 예제가 로봇을 움직입니다 (보기 전용)"
            else:
                self._status.text = "토크 OFF — 슬라이더로 팔을 직접 움직이세요"
            for joint, slider in self._sliders.items():
                slider.enabled = playing and not torque_on
                if joint not in self.pending and joint in gui_pose:
                    slider.model.set_value(round(gui_pose[joint], 1))
        finally:
            self._updating = False


# ---------------------------------------------------------------- 로봇 (관절 드라이브)


class SimArm:
    """Isaac Sim Articulation 을 '서보 6개' 처럼 다룬다. 토크 on/off · 목표 · 정지."""

    def __init__(self, start_rad: dict[str, float]) -> None:
        self.start_rad = start_rad
        self.torque_on = True
        self.limp: set[str] = set()
        self.robot = None
        self.ids: list[int] = []
        self.target = np.zeros(len(JOINT_NAMES))
        damping = (
            {j: RL_STIFFNESS[j] / SERVO_DAMPING_RATIO for j in JOINT_NAMES}
            if args_cli.gains == "servo" else RL_DAMPING
        )
        self.kp = np.array([RL_STIFFNESS[j] for j in JOINT_NAMES])
        self.kd = np.array([damping[j] for j in JOINT_NAMES])

    def attach(self, first: bool) -> None:
        """물리가 (다시) 시작될 때 관절 핸들을 잡고 드라이브를 설정한다. Stop → Play 후에도 부른다."""
        self.robot = Articulation(ROBOT_PATH)
        names = list(self.robot.dof_names)
        missing = [j for j in JOINT_NAMES if j not in names]
        if missing:
            raise SystemExit(f"로봇 USD 에 없는 관절: {missing} (있는 관절: {names})")
        self.ids = [names.index(j) for j in JOINT_NAMES]
        r = self.robot
        r.set_link_enabled_gravities([bool(args_cli.gravity)])
        r.set_dof_max_efforts(np.array([MAX_EFFORT[j] for j in JOINT_NAMES]), dof_indices=self.ids)
        r.set_dof_max_velocities(np.full(len(JOINT_NAMES), MAX_VELOCITY_RAD_S), dof_indices=self.ids)
        if first:
            q0 = np.array([self.start_rad[j] for j in JOINT_NAMES])
            r.set_dof_positions(q0, dof_indices=self.ids)
            r.set_dof_velocities(np.zeros(len(JOINT_NAMES)), dof_indices=self.ids)
            self.target = q0.copy()
            self.torque_on = True
        else:  # Stop 하면 물리가 처음 자세로 돌아간다 — 그 자세를 목표로 잡는다
            self.target = self.positions_array()
        self.apply_gains()
        r.set_dof_position_targets(self.target, dof_indices=self.ids)

    def valid(self) -> bool:
        return self.robot is not None and self.robot.is_physics_tensor_entity_valid()

    def positions_array(self) -> np.ndarray:
        return self.robot.get_dof_positions(dof_indices=self.ids).numpy()[0].astype(float)

    def positions(self) -> dict[str, float]:
        return dict(zip(JOINT_NAMES, self.positions_array().tolist()))

    def apply_gains(self) -> None:
        kp = self.kp.copy() if self.torque_on else np.zeros_like(self.kp)
        for j in self.limp:
            kp[JOINT_NAMES.index(j)] = 0.0
        self.robot.set_dof_gains(kp, self.kd, dof_indices=self.ids, update_default_gains=False)

    def set_torque(self, on: bool) -> None:
        self.torque_on = on
        self.limp.clear()
        # 켤 때: 지금 자세를 목표로 먼저 잡아 예전 목표로 튀지 않게 한다 (실물과 같은 처리)
        self.hold()
        self.apply_gains()

    def hold(self) -> None:
        self.target = self.positions_array()
        self.robot.set_dof_position_targets(self.target, dof_indices=self.ids)

    def set_targets(self, q: dict[str, float]) -> None:
        if not self.torque_on:
            return
        for j, v in q.items():
            if j not in self.limp:
                self.target[JOINT_NAMES.index(j)] = v
        self.robot.set_dof_position_targets(self.target, dof_indices=self.ids)

    def set_limp(self, joints: list[str]) -> None:
        self.limp.update(joints)
        self.apply_gains()

    def place(self, q: dict[str, float]) -> None:
        """관절을 그 각도에 '옮겨 놓는다' (손으로 잡고 옮기는 것). 토크 off 일 때만 쓴다."""
        now = self.positions_array()
        for j, v in q.items():
            now[JOINT_NAMES.index(j)] = v
        self.robot.set_dof_positions(now, dof_indices=self.ids)
        self.robot.set_dof_velocities(np.zeros(len(JOINT_NAMES)), dof_indices=self.ids)
        self.target = now.copy()
        self.robot.set_dof_position_targets(self.target, dof_indices=self.ids)


# ---------------------------------------------------------------- 주 루프


def build_stage(usd: Path) -> None:
    stage_utils.create_new_stage(template="default stage")  # 회색 바닥 격자 · 조명 · /World
    simulation_app.update()
    stage_utils.add_reference_to_stage(usd_path=str(usd), path=ROBOT_PATH)
    try:
        from isaacsim.core.rendering_manager import ViewportManager

        ViewportManager.set_camera_view("/OmniverseKit_Persp", eye=[0.55, 0.45, 0.40], target=[0.10, 0.0, 0.15])
    except Exception as exc:  # noqa: BLE001 - 카메라 위치는 보조 기능
        print(f"[ISAAC] 카메라 위치를 못 바꿨습니다: {exc}")


def main() -> None:
    joint_map = SimJointMap(load_sim_frame(args_cli.robot_id))
    usd = robot_usd()
    build_stage(usd)
    SimulationManager.set_physics_dt(1.0 / 60.0)

    timeline = omni.timeline.get_timeline_interface()
    timeline.play()
    simulation_app.update()

    arm = SimArm(joint_map.to_rad(START_POSE))
    arm.attach(first=True)
    simulation_app.update()

    server = CommandServer(args_cli.host, args_cli.port)
    server.publish(arm.positions(), arm.torque_on)
    panel = None if args_cli.headless else HandPanel(joint_map.limits())

    print("[ISAAC] ─────────────────────────────────────────────────────────────")
    print(f"[ISAAC] SO-ARM101 준비 완료 ({ROBOT_PATH}) · 영점: {joint_map.frame.status} — {joint_map.frame.note}")
    print(f"[ISAAC] 관절 게인: {args_cli.gains} · 중력: "
          f"{'켬 (토크 off 하면 팔이 떨어짐)' if args_cli.gravity else '끔 (토크 off 해도 그 자리에 머묾)'}")
    print(f"[ISAAC] 대기 중 {args_cli.host}:{args_cli.port} — 다른 터미널에서 예제를 실행하세요:")
    print(f"[ISAAC]     cd {ROOT / 'examples'} && python 01_read_one_joint.py")
    print("[ISAAC] ─────────────────────────────────────────────────────────────")

    dt = 1.0 / 60.0
    next_tick = time.perf_counter()
    was_playing = True
    try:
        while simulation_app.is_running():
            playing = timeline.is_playing()
            if playing and not was_playing and not arm.valid():
                # Stop → Play: 물리가 새로 시작되어 핸들과 드라이브 설정을 다시 잡는다
                simulation_app.update()
                arm.attach(first=False)
                print("[ISAAC] 시뮬레이션 다시 시작 — 드라이브를 다시 설정했습니다")
            was_playing = playing

            if playing and arm.valid():
                # 1) 예제가 보낸 명령 처리
                while True:
                    try:
                        cmd = server.commands.get_nowait()
                    except queue.Empty:
                        break
                    if cmd[0] == "target":
                        arm.set_targets(cmd[1])
                    elif cmd[0] == "torque":
                        arm.set_torque(cmd[1])
                        print(f"[ISAAC] 토크 {'ON' if cmd[1] else 'OFF'}")
                        cmd[2].set()
                    elif cmd[0] == "hold":
                        arm.hold()
                    elif cmd[0] == "limp":
                        arm.set_limp(cmd[1])
                # 2) 손 조작 창 (토크 off 일 때만)
                if panel is not None and panel.pending:
                    if not arm.torque_on:
                        arm.place(joint_map.to_rad(panel.pending))
                    panel.pending.clear()

            # 3) 한 프레임 (물리 1 스텝 + 화면). 실시간 속도에 맞춘다 — 예제의 time.sleep 이 실물과 같은 의미가 되도록
            simulation_app.update()
            if playing and arm.valid():
                q_now = arm.positions()
                server.publish(q_now, arm.torque_on)
                if panel is not None:
                    panel.refresh(joint_map.to_gui(q_now), arm.torque_on, True)
            elif panel is not None:
                panel.refresh({}, arm.torque_on, False)

            next_tick += dt
            delay = next_tick - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            elif delay < -0.5:  # 많이 밀렸으면 따라잡으려 하지 않는다
                next_tick = time.perf_counter()
    except KeyboardInterrupt:
        pass
    finally:
        server.close()
        print("[ISAAC] 종료합니다.")


if __name__ == "__main__":
    main()
    simulation_app.close()
