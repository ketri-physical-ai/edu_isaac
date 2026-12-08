# 목표 각도를 주면 드라이브(Stiffness · Damping)가 힘으로 끌고 갑니다. (정책의 행동 방식)
# 게인(Gain Tuner)이 0 이면 목표를 줘도 따라가지 않고 처집니다.
# Isaac Sim ▸ Window ▸ Script Editor 에서 ▶ Play 를 누른 뒤 실행한다.
# 이 폴더가 ~/edu_isaac 이 아닌 곳에 있으면 아래 EDU_ROOT 를 바꾼다.
import os, sys
d = os.environ.get("EDU_ROOT", "~/edu_isaac")
sys.path.append(os.path.expanduser(d + "/isaacsim_examples"))
from so101_sim import Robot

robot = Robot()
robot.move("shoulder_lift", -30)                         # 1. 관절 하나
# robot.move_to({"shoulder_pan": 20, "elbow_flex": 30})  # 2. 여러 관절 함께 (앞의 # 를 지우고 실행)
# 몇 초 뒤 다시 실행해 도달했는지 본다 :  print(robot.pose())
