#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Isaac Sim 에 SO-ARM101 을 띄운다 (Isaac Lab 을 거치지 않고 Isaac Sim 의 python.sh 로 직접 실행).
# 창에 로봇이 보이고 '[ISAAC] 대기 중' 이 나오면 다른 터미널에서 examples/ 의 예제를 실행한다.
#
#   ./run_isaac_sim.sh                 # GUI (기본)
#   ./run_isaac_sim.sh --gravity       # 중력 켬 — 실물처럼 토크 off 하면 팔이 떨어진다
#   ./run_isaac_sim.sh --gains rl      # 강화학습 액추에이터 게인 그대로 (느림)
#   ./run_isaac_sim.sh --headless      # 창 없이 (점검용)
#   ./run_isaac_sim.sh --robot-id my_awesome_follower_arm
#
# Isaac Sim 위치가 다르면 ISAACSIM_PATH 로 지정한다 (python.sh 가 있는 폴더).
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
ISAACSIM_PATH="${ISAACSIM_PATH:-/data/src/isaacsim/_build/linux-x86_64/release}"
if [ ! -x "${ISAACSIM_PATH}/python.sh" ]; then
    echo "Isaac Sim 을 찾지 못했습니다: ${ISAACSIM_PATH}/python.sh" >&2
    echo "  ISAACSIM_PATH=/경로/isaac-sim ./run_isaac_sim.sh 로 지정하세요." >&2
    exit 2
fi
# conda/venv 환경(lerobot, Isaac Lab 등)이 켜져 있으면 Isaac Sim 의 파이썬과 섞이지 않게 끈다.
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV CONDA_PREFIX CONDA_DEFAULT_ENV || true
exec "${ISAACSIM_PATH}/python.sh" "${HERE}/isaac_sim/so101_isaac_server.py" "$@"
