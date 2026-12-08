# 관절 값을 직접 적어서, 로봇을 그 자세로 한순간에 놓습니다. (학습 리셋 방식 · 물리를 건너뜀)
# Isaac Sim ▸ Window ▸ Script Editor 에서 ▶ Play 를 누른 뒤 실행한다.
# 이 폴더가 ~/edu_isaac 이 아닌 곳에 있으면 아래 EDU_ROOT 를 바꾼다.
import os, sys
d = os.environ.get("EDU_ROOT", "~/edu_isaac")
sys.path.append(os.path.expanduser(d + "/isaacsim_examples"))
from so101_sim import Robot

robot = Robot()
robot.teleport({                         # ← 이 숫자들을 바꿔 보세요 (단위: 도)
    "shoulder_lift": -60,
    "elbow_flex": 45,
    "wrist_flex": 30,
})
print(robot.pose())
