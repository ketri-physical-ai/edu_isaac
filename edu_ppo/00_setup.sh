#!/usr/bin/env bash
# 실습 환경 준비 · 확인 (PC 마다 한 번, 약 8 GB 설치 · 인터넷 필요)
#   bash 00_setup.sh              설치 + 확인
#   CHECK_ONLY=1 bash 00_setup.sh 설치 없이 확인만
# 순서: 폴더 · GPU · uv · Git LFS 파일 확인 → uv sync --locked (Isaac Lab 3.0.0 · Newton · MuJoCo-Warp · rsl_rl)
#       → pytest → 빈 행동 100 스텝(zero_agent)
EDU_SETUP=1 source "$(dirname "$(realpath "$0")")/common.sh"
ok=0; bad=0
pass() { echo "  PASS  $1"; ok=$((ok+1)); }
fail() { echo "  FAIL  $1"; bad=$((bad+1)); }
echo "== 실습 환경 확인: $DRUMCUP_DIR"

if nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader >/tmp/edu_ppo_gpu.$$ 2>/dev/null; then
  pass "GPU  $(head -1 /tmp/edu_ppo_gpu.$$)"
else
  fail "GPU  nvidia-smi 실행 불가"
fi
rm -f /tmp/edu_ppo_gpu.$$

if head -c 40 src/isaaclab_drumcup/assets/drumcup/drum.usda 2>/dev/null | grep -q "git-lfs"; then
  fail "자산 파일  Git LFS 포인터만 있음 (git lfs install && git lfs pull 필요)"
  echo "결과: 통과 $ok · 실패 $bad"; exit 1
fi
pass "자산 파일  Git LFS 내용 확인"

if [ -z "${CHECK_ONLY:-}" ]; then
  if ! command -v uv >/dev/null; then
    fail "uv  명령 없음"; echo "결과: 통과 $ok · 실패 $bad"; exit 1
  fi
  echo "== uv sync --locked (처음 한 번은 수 분 ~ 수십 분)"
  if uv sync --locked; then pass "uv sync --locked"; else fail "uv sync --locked"; echo "결과: 통과 $ok · 실패 $bad"; exit 1; fi
fi

if "$PY" -c "import isaaclab, newton, mujoco_warp, rsl_rl, tensorboard, isaaclab_drumcup; print('isaaclab', isaaclab.__version__, '· newton', newton.__version__)" 2>/dev/null; then
  pass "파이썬 패키지 (.venv)"
else
  fail "파이썬 패키지 (.venv): bash 00_setup.sh 로 설치 필요"; echo "결과: 통과 $ok · 실패 $bad"; exit 1
fi

echo "== pytest (학습 없이 규약 확인)"
if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "$PY" -m pytest -q tests 2>&1 | tail -1 | tee /tmp/edu_ppo_pt.$$ | grep -q "passed" && ! grep -q "failed" /tmp/edu_ppo_pt.$$; then
  pass "pytest  $(cat /tmp/edu_ppo_pt.$$)"
else
  fail "pytest  $(cat /tmp/edu_ppo_pt.$$)"
fi
rm -f /tmp/edu_ppo_pt.$$

echo "== 빈 행동 100 스텝 (로봇 · 드럼통 · 컵 생성 확인)"
if "$PY" -m isaaclab zero_agent --task "$TASK" --num_envs 8 --max_steps 100 --visualizer none presets=newton_mjwarp >/tmp/edu_ppo_zero.$$ 2>&1; then
  pass "zero_agent  8대 × 100 스텝"
else
  fail "zero_agent  (로그: /tmp/edu_ppo_zero.$$)"
fi
[ "$bad" = 0 ] && rm -f /tmp/edu_ppo_zero.$$

echo "------------------------------------------"
echo "결과: 통과 $ok · 실패 $bad"
[ "$bad" = 0 ] && echo ">>> 실습 준비 완료. 다음: bash 01_demo_64.sh" || exit 1
