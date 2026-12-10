#!/usr/bin/env bash
# 학습 결과 화면 확인 (GUI, 기본 4대)
#   bash 04_play_gui.sh 1     1단계 결과
#   bash 04_play_gui.sh 2     2단계 결과
# 다른 체크포인트: CKPT=/경로/model_399.pt bash 04_play_gui.sh 1
# 미리 학습한 결과: USE_PRETRAINED=1 bash 04_play_gui.sh 1
STAGE="${1:-1}"
source "$(dirname "$(realpath "$0")")/common.sh"
CK="$(pick_ckpt)"; echo "체크포인트: $CK"
$PY -m isaaclab play --rl_library rsl_rl --task $TASK --num_envs "${NUM:-4}" \
  --checkpoint "$CK" --visualizer newton_gl "$(preset_of "$STAGE")"
