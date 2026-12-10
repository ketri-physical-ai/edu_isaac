#!/usr/bin/env bash
# edu_ppo 공통 설정: 다른 스크립트가 source 로 불러옴
# 학습 코드 본체: /data/src/IsaacLabDrumCup (실습 PC 는 140_update-slot.sh 로 받음)
# 실행 환경: 그 폴더의 .venv (Isaac Lab 3.0.0 + Newton). PC 의 lab 환경(Isaac Lab 3.0 beta)은 쓰지 않음
EDU_PPO_DIR="$(dirname "$(realpath "${BASH_SOURCE[0]}")")"
DRUMCUP_DIR="${DRUMCUP_DIR:-/data/src/IsaacLabDrumCup}"
cd "$DRUMCUP_DIR" 2>/dev/null || {
  echo "IsaacLabDrumCup 폴더 없음: $DRUMCUP_DIR"
  echo "  → bash /data/shell/140_update-slot.sh 로 받은 뒤 bash $EDU_PPO_DIR/00_setup.sh"
  exit 1
}
unset PYTHONPATH VIRTUAL_ENV CONDA_PREFIX HF_LEROBOT_HOME
PY="$DRUMCUP_DIR/.venv/bin/python"
TASK="SO101-DrumCup-State-v0"
EXP="drumcup_state"
PRETRAINED="$EDU_PPO_DIR/pretrained/stage1_model_399.pt"

if [ -z "${EDU_SETUP:-}" ] && ! "$PY" -c "import isaaclab_drumcup" 2>/dev/null; then
  echo "실행 환경(.venv) 준비 안 됨: 먼저 bash $EDU_PPO_DIR/00_setup.sh 실행"
  exit 1
fi

# 가장 최근 실행 폴더의 가장 높은 번호 체크포인트
latest_model() {
  local dir; dir=$(ls -dt "logs/rsl_rl/$EXP"/*/ 2>/dev/null | head -1)
  [ -n "$dir" ] || return 1
  ls "${dir%/}"/model_*.pt 2>/dev/null | sort -V | tail -1
}

# 단계별 프리셋: 1단계 = 기본 물리, 2단계 = sim2real(작업면 · 지연 · 랜덤화)
preset_of() {
  if [ -n "${PRESETS:-}" ]; then echo "presets=$PRESETS"; return; fi
  [ "$1" = 2 ] && echo "presets=newton_mjwarp,sim2real" || echo "presets=newton_mjwarp"
}

# 체크포인트 고르기
#   CKPT=/경로/model_xxx.pt  직접 지정
#   USE_PRETRAINED=1          미리 학습한 1단계 결과(pretrained/stage1_model_399.pt)
#   그 외                      가장 최근 학습 폴더의 마지막 model_*.pt, 학습 기록이 없으면 미리 학습한 결과
pick_ckpt() {
  if [ -n "${CKPT:-}" ]; then realpath "$CKPT"; return; fi
  if [ -n "${USE_PRETRAINED:-}" ]; then echo "$PRETRAINED"; return; fi
  local m; m="$(latest_model)"
  if [ -n "$m" ]; then realpath "$m"; else echo "학습 기록 없음: 미리 학습한 결과 사용" >&2; echo "$PRETRAINED"; fi
}
