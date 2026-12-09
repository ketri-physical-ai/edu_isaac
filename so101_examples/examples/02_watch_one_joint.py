# Copyright (C) 2026  조의연
# SPDX-License-Identifier: GPL-3.0-only
# 관절 하나의 각도를 계속 보여줍니다. 손으로 팔을 움직여 보세요. (멈춤: Ctrl+C)
# 관절 목록 : shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper
import time
from robot_helper import Robot

# 1. 로봇에 연결한다 (포트, 로봇 ID)
robot = Robot("/dev/ttyACM1", "my_awesome_follower_arm")
robot.torque_off()                                       # 2. 토크 off : 로봇을 직접 움직이게 한다
while True:                                              # 3. 계속 반복한다
    print("shoulder_pan =", robot.read("shoulder_pan"), "도")
    time.sleep(0.5)                                      # 4. 0.5초 쉰다
