#!/usr/bin/env bash
# 1024대 검증 (GUI 없음, 대당 1에피소드): 성공률 등을 두 줄로 출력
#   bash 05_eval_1024.sh 1     1단계 결과
#   bash 05_eval_1024.sh 2     2단계 결과
# 다른 체크포인트: CKPT=/경로/model_399.pt bash 05_eval_1024.sh 1
# 미리 학습한 결과: USE_PRETRAINED=1 bash 05_eval_1024.sh 1
STAGE="${1:-1}"
source "$(dirname "$(realpath "$0")")/common.sh"
CK="$(pick_ckpt)"; echo "체크포인트: $CK"
mkdir -p outputs logs
SO101_RELEASE_OUTPUT="outputs/edu_eval_stage${STAGE}.json" \
$PY -m isaaclab play --rl_library rsl_rl --task $TASK --num_envs 1024 \
  --checkpoint "$CK" --visualizer none \
  --external_callback isaaclab_drumcup.utils.evaluation_release.install_release_height_evaluation \
  "$(preset_of "$STAGE")" 2>&1 | tee "logs/edu_eval_stage${STAGE}.log" | grep -E "SO101_EVAL_RESULT|SO101_RELEASE_RESULT"
