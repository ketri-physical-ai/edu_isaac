#!/usr/bin/env bash
# 강화학습 실행 (헤드리스, 4096대)
#   bash 02_train.sh 1     1단계: 상태 교사 (기본 400회, 약 13분)
#   bash 02_train.sh 2     2단계: sim2real 교사 (1단계 마지막 체크포인트에서 이어서, 기본 300회, 약 19분)
# 반복 횟수 변경:  ITER=200 bash 02_train.sh 1
# 로봇 수 변경:    ENVS=1024 bash 02_train.sh 1
# 설정 덮어쓰기:   bash 02_train.sh 1 agent.seed=7
# 프리셋 변경:     PRESETS=newton_mjwarp,sim2real bash 02_train.sh 1
STAGE="${1:-1}"; shift || true
source "$(dirname "$(realpath "$0")")/common.sh"
mkdir -p logs
if [ "$STAGE" = 1 ]; then
  $PY -m isaaclab train --rl_library rsl_rl --task $TASK --num_envs "${ENVS:-4096}" \
    --max_iterations "${ITER:-400}" --visualizer none "$(preset_of 1)" "$@" 2>&1 | tee logs/edu_stage1.log
else
  S1="$(pick_ckpt)"; echo "1단계 체크포인트: $S1"
  $PY -m isaaclab train --rl_library rsl_rl --task $TASK --num_envs "${ENVS:-4096}" \
    --max_iterations "${ITER:-300}" --checkpoint "$S1" --visualizer none "$(preset_of 2)" "$@" 2>&1 | tee logs/edu_stage2.log
fi
echo "완료: $(latest_model)"
