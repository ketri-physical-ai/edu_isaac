# Copyright (C) 2026  조의연
# SPDX-License-Identifier: GPL-3.0-only
# 관절 값을 직접 적어서, 로봇에게 그 자세를 잡게 합니다.
from robot_helper import Robot
# 관절 목록 : shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper
pos_j = {                                 # ← 이 숫자들을 바꿔 보세요 (단위: 도, 그리퍼만 %)
    "shoulder_pan": 20.0,
    "shoulder_lift": -20.0,
    "elbow_flex": 30.0,
    "wrist_flex":30.0,
    "wrist_roll":20.0,
    "gripper": 60.0,
}

robot = Robot('/dev/ttyACM0')            # 1. 로봇에 연결한다  (포트 지정 :'/dev/ttyACM0' or '/dev/ttyACM1')
robot.torque_on()                        # 2. 토크 on : 로봇이 모터로 움직인다.
print("지금 자세:", robot.pose())         # 3. 지금 자세를 보여준다
input("  손을 치우고 Enter를 누르세요...")  # 4. 움직이기 전에 한 번 확인한다
robot.move_to(pos_j)                     # 5. 적어 둔 자세로 움직인다
input("  Enter를 누르면 쉬는 자세로 돌아갑니다...")
robot.home()                             # 6. 쉬는 자세로 돌아간다 (토크 off 되어도 떨어지지 않게)
robot.close()                            # 7. 연결을 끊는다 (토크 off 된다)
