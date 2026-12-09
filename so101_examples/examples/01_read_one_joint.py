# Copyright (C) 2026  조의연
# SPDX-License-Identifier: GPL-3.0-only
# 관절 하나의 현재 각도를 읽어서 화면에 보여줍니다.
# 관절 목록 : shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper
from robot_helper import Robot

# 1. 로봇에 연결한다 (포트, 로봇 ID)
robot = Robot("/dev/ttyACM1", "my_awesome_follower_arm")
angle = robot.read("shoulder_pan")	        # 2. 어깨 회전 관절의 각도를 읽는다
print("shoulder_pan =", angle, "도")    	# 3. 화면에 보여준다
robot.close()                               	# 4. 연결을 끊는다
