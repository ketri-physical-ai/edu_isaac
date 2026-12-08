# 관절의 현재 각도를 읽어서 화면에 보여줍니다. (로봇이 움직이지 않음)
# 관절 목록 : shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper
# Isaac Sim ▸ Window ▸ Script Editor 에서 ▶ Play 를 누른 뒤 실행한다.
# 이 폴더가 ~/edu_isaac 이 아닌 곳에 있으면 아래 EDU_ROOT 를 바꾼다.
import os, sys
d = os.environ.get("EDU_ROOT", "~/edu_isaac")
sys.path.append(os.path.expanduser(d + "/isaacsim_examples"))
from so101_sim import Robot

robot = Robot()                          # 1. Stage 에서 로봇을 찾는다
print(robot.pose())                      # 2. 관절 6개의 현재 각도(도)
print(robot.read("shoulder_lift"))       # 3. 관절 하나만
