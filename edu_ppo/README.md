# edu_ppo: 드럼통을 잡아 컵에 넣는 강화학습 (PPO) 교육용 스크립트

SO-ARM101 이 빨간 드럼통을 잡아 종이컵에 넣는 과제(`SO101-DrumCup-State-v0`)를 1단계(400회)까지 학습. 2단계는 실물 전달용이라 수업에서는 생략.
학습 코드 본체는 `/data/src/IsaacLabDrumCup` 이고, 이 폴더는 교육용으로 명령을 짧게 묶은 스크립트 모음.
다른 위치면 `DRUMCUP_DIR=/경로 bash 02_train.sh 1` 처럼 지정.

## 실행 환경

- 이 실습은 PC 의 `lab` 환경(Isaac Lab 3.0.0-beta2)을 쓰지 않음. DrumCup 코드가 Isaac Lab 3.0.0 정식 API 를 사용하기 때문.
- 저장소 전용 `.venv`(Isaac Lab 3.0.0 · Newton 1.6 · MuJoCo-Warp 3.12 · rsl_rl 5.5 · torch 2.11 cu130)를 `uv sync --locked` 로 설치. Newton 을 따로 설치할 필요 없음.
- 화면은 Newton 뷰어(`newton_gl`)라서 Isaac Sim GUI 와 무관.
- 새 터미널에서 실행 권장(`lab` 을 실행한 터미널이어도 스크립트가 `VIRTUAL_ENV` 등을 해제함).

## 수업 첫 단계: 코드 업데이트 · 실습 환경 설치 (학생이 터미널에 직접 입력, sudo 불필요)

```bash
bash /data/shell/130_update-edu_isaac.sh   # edu_isaac 업데이트 (edu_ppo 포함)
bash /data/shell/140_update-slot.sh        # /data/src/IsaacLabDrumCup 받기 (중앙 update.conf 의 SLOT_140)
cd ~/edu_isaac/edu_ppo
bash 00_setup.sh                           # uv sync --locked + pytest + zero_agent, 마지막 줄 "실습 준비 완료"
```

- 수업 전 강사 준비(선택): PC 마다 `bash 00_setup.sh` 를 한 번 실행한 뒤 `rm -rf /data/src/IsaacLabDrumCup/.venv`. 패키지가 uv 캐시(~/.cache/uv)에 남아 수업 중 설치가 수십 초 안에 끝남.
- `자산 파일 FAIL` → `cd /data/src/IsaacLabDrumCup && git lfs install && git lfs pull` 후 다시 실행.
- 설치 중 `warning: build_system.requires … uv-build` 한 줄은 정상.

설치 없이 확인만: `CHECK_ONLY=1 bash 00_setup.sh`.

## 스크립트

| 순서 | 스크립트 | 내용 | 시간 (RTX 5080) |
|---|---|---|---|
| 0 | `bash 00_setup.sh` | 실습 환경 설치 · 확인 (PC 마다 한 번) | 설치 수 분 ~ 수십 분 |
| 1 | `bash 01_demo_64.sh` | 학습 전 데모: 64대 GUI 짧게 학습 | 짧게 |
| 2 | `bash 02_train.sh 1` | 1단계 상태 교사 학습 (400회) | 약 13분 |
| 선택 | `bash 02_train.sh 2` | 2단계 sim2real 교사 (실물 전달용, 수업에서는 생략) | 약 19분 |
| 3 | `bash 03_tensorboard.sh` | 학습 곡선 (http://localhost:6006) | |
| 4 | `bash 04_play_gui.sh 1` | 학습 결과 GUI 확인 | |
| 5 | `bash 05_eval_1024.sh 1` | 1024대 성공률 검증 | 짧게 |

- 반복 횟수 `ITER=200`, 로봇 수 `ENVS=1024`, 설정 덮어쓰기 `bash 02_train.sh 1 agent.seed=7`, 프리셋 `PRESETS=newton_mjwarp,sim2real`. 1단계는 400회 전후에서 수렴(256대 검증: 200회 0 % · 300회 23 % · 350회 77 % · 400회 100 %).
- 체크포인트 직접 지정: `CKPT=/경로/model_399.pt bash 05_eval_1024.sh 1`.
- 미리 학습한 결과: `pretrained/stage1_model_399.pt`(1단계 400회, 256대 검증 성공률 99.2 %). 학습이 끝나지 않은 PC 는 `USE_PRETRAINED=1 bash 04_play_gui.sh 1`. 학습 기록이 하나도 없으면 04 · 05 가 자동으로 이 파일 사용.
- 한 GPU 에서 학습 두 개를 동시에 돌리지 않음. 텐서보드는 학습 중 동시 실행 가능.
- 학습 결과: `/data/src/IsaacLabDrumCup/logs/rsl_rl/drumcup_state/<시각>/model_*.pt`.
- 검증 출력 두 줄: `SO101_EVAL_RESULT`(성공률 `success_rate`, 잡기 `grasp_rate`, 들어올림 `lift_rate`, 컵 삽입 `insertion_rate`)와 `SO101_RELEASE_RESULT`(놓는 높이).
