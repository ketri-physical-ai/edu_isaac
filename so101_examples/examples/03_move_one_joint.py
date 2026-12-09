# Copyright (C) 2026  조의연
# SPDX-License-Identifier: GPL-3.0-only
# 관절 하나를 10도 움직입니다.
# 관절 목록 : shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper
from robot_helper import Robot

# 1. 로봇에 연결한다 (포트, 로봇 ID)
robot = Robot("/dev/ttyACM1", "my_awesome_follower_arm")
robot.torque_on()                                  # 2. 토크 on : 로봇이 모터로 움직인다.
now = robot.read("shoulder_pan")                   # 3. 지금 각도를 읽는다
robot.move("shoulder_pan", now + 10)               # 4. 10도 더한 곳으로 움직인다
robot.home()                             	   # 5. 쉬는 자세로 돌아간다 (토크 off 되어도 떨어지지 않게)
robot.close()                                      # 6. 연결을 끊는다
