"""Isaac Sim 6 의 Script Editor 에서 SO-ARM101 을 읽고 움직이는 초보자용 도우미.

예제(01~03)가 짧게 유지되도록 아래 일을 대신 한다.
    - Stage 에서 로봇(ArticulationRootAPI)을 자동으로 찾기 — 경로를 적지 않는다
    - 단위 변환 — 사용자는 도(°), 내부는 rad
    - Play 를 안 눌렀을 때 알기 쉬운 메시지

사용법은 실물 로봇용 edu_legacy 의 robot_helper.py 와 같다 (read · move · move_to · pose).
"""
import numpy as np
import omni.usd
from pxr import UsdPhysics
from isaacsim.core.experimental.prims import Articulation


class Robot:
    """Stage 에서 로봇을 찾아 관절을 읽고 움직인다. 각도 단위는 도(°)."""

    def __init__(self):
        stage = omni.usd.get_context().get_stage()
        root = next((str(p.GetPath()) for p in stage.Traverse()
                     if p.HasAPI(UsdPhysics.ArticulationRootAPI)), None)
        if root is None:
            raise RuntimeError("로봇을 찾지 못했습니다. 로봇을 가져왔는지 확인하세요.")
        self._arm = Articulation(root)
        self.names = list(self._arm.dof_names)

    def _deg(self):
        try:
            return np.degrees(self._arm.get_dof_positions().numpy()[0])
        except AssertionError:
            raise RuntimeError("먼저 ▶ Play 를 누르세요.") from None

    def read(self, joint):
        """관절 하나의 현재 각도(°)."""
        return float(self._deg()[self.names.index(joint)])

    def pose(self):
        """관절 전체의 현재 각도 {이름: °}."""
        return dict(zip(self.names, self._deg().round(1).tolist()))

    def move(self, joint, deg):
        """관절 하나에 목표 각도(°)를 준다. 드라이브가 천천히 끌고 간다."""
        self._arm.set_dof_position_targets(np.radians(deg), dof_indices=[self.names.index(joint)])

    def move_to(self, target):
        """{이름: °} 로 적은 관절들의 목표를 한꺼번에 준다."""
        q = np.radians(self._deg())
        for joint, deg in target.items():
            q[self.names.index(joint)] = np.radians(deg)
        self._arm.set_dof_position_targets(q)

    def teleport(self, target):
        """물리를 건너뛰고 그 자세로 한순간에 놓는다 (리셋용)."""
        q = np.radians(self._deg())
        for joint, deg in target.items():
            q[self.names.index(joint)] = np.radians(deg)
        self._arm.set_dof_positions(q)
