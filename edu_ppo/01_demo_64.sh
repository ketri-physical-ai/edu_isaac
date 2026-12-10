#!/usr/bin/env bash
# 학습 전 데모: 로봇 64대를 GUI 에서 짧게 학습시키며 관찰 
#   bash 01_demo_64.sh            (기본 10회 반복)
#   ITER=20 bash 01_demo_64.sh
# 기록은 logs/rsl_rl/edu_demo/ 에 따로 저장되어 1단계 · 2단계 학습의 이어받기 대상에 섞이지 않음
source "$(dirname "$(realpath "$0")")/common.sh"
$PY -m isaaclab train --rl_library rsl_rl --task $TASK --num_envs "${ENVS:-64}" \
  --max_iterations "${ITER:-10}" --visualizer newton_gl presets=newton_mjwarp agent.experiment_name=edu_demo
