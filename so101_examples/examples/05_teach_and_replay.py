# Copyright (C) 2026  조의연
# SPDX-License-Identifier: GPL-3.0-only
# 손으로 자세를 가르친 뒤, 가르친 순서대로 로봇이 다시 실행합니다.
from robot_helper import Robot

자세개수 = 5                                            # ← 숫자를 바꿔 보세요

robot = Robot('/dev/ttyACM0')                            # 1. 로봇에 연결한다  (포트 지정 :'/dev/ttyACM0' or '/dev/ttyACM1')
robot.torque_off()                                      # 2. 토크 off : 로봇을 직접 움직이게 한다

poses = []                                              # 3. 가르친 자세를 담을 상자
for i in range(자세개수):
    input(f"  {i + 1}번째 자세를 잡고 Enter를 누르세요...")
    poses.append(robot.pose())                          #    지금 자세 전체를 저장한다
    
    
robot.torque_on()                                       # 4. 토크 on : 로봇이 모터로 움직인다
input("  재생합니다. 손을 치우고 Enter를 누르세요...")
robot.home()   

for i, pose in enumerate(poses, start=1):               # 5. 순서대로 재생한다
    print(f"  {i}번째 자세로 이동")
    robot.move_to(pose)

robot.home()                                            # 6. 쉬는 자세로 돌아간다 (토크 off 되어도 떨어지지 않게)
robot.close()                                           # 7. 연결을 끊는다 (토크 off 된다)
