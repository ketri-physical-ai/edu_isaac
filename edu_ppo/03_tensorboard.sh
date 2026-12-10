#!/usr/bin/env bash
# 텐서보드: 학습 중 다른 터미널에서 실행, 브라우저에서 http://localhost:6006 열기
source "$(dirname "$(realpath "$0")")/common.sh"
$PY -m tensorboard.main --logdir logs/rsl_rl/$EXP --port "${PORT:-6006}"
