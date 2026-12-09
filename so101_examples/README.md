# SO-ARM101 예제 — Isaac Sim 판

`edu_legacy/examples` 의 예제 01~05 를 **코드 그대로** Isaac Sim 속 SO-ARM101 로 실행한다.
Isaac Lab 을 거치지 않고 **Isaac Sim(python.sh)** 으로 직접 띄우므로, Isaac Sim 화면
(Stage · Property 창, 타임라인 ▶ Play / ❚❚ Pause)을 그대로 보며 수업할 수 있다.

> `edu_legacy` 는 실물 로봇용으로 그대로 둔다. 이 폴더는 그것과 독립이다 (필요한 모듈을 복사해 둠).

## 실행 — 터미널 두 개

```bash
# 터미널 1 — Isaac Sim 에 로봇을 띄운다. 처음 한 번은 URDF → USD 변환 때문에 조금 더 걸린다
~/edu_isaac/so101_examples/run_isaac_sim.sh
#   창에 로봇이 보이고 '[ISAAC] 대기 중 127.0.0.1:50101' 이 나오면 준비 완료

# 터미널 2 — 예제 실행 (어떤 python 이든 된다. LeRobot · Isaac 환경이 필요 없다)
cd ~/edu_isaac/so101_examples/examples
python 01_read_one_joint.py
```

| 예제 | Isaac Sim 에서 보이는 것 |
|---|---|
| `01_read_one_joint.py` | 관절값 읽기 — 로봇은 움직이지 않음 |
| `02_watch_one_joint.py` | 토크 off → **손 조작 창 슬라이더**(또는 Shift+드래그)로 어깨를 돌리면 값이 바뀜. Ctrl+C 로 끝 |
| `03_move_one_joint.py` | 어깨 회전 10° 이동 → 쉬는 자세 |
| `04_set_pose.py` | 적어 둔 자세로 6축이 함께 이동 → 쉬는 자세 |
| `05_teach_and_replay.py` | 토크 off 상태에서 손 조작 창으로 자세를 잡고 Enter × 5 → 재생 |

## 토크 off 일 때 '손으로' 움직이기

실물은 손으로 팔을 잡고 옮긴다. Isaac Sim 에서는 두 가지 방법이 있다.

1. **`SO-ARM101 손 조작` 창** — 관절마다 슬라이더. 토크 off 일 때만 움직인다 (토크 on 일 때는 지금 값을 보여 주는 모니터)
2. **뷰포트에서 Shift + 마우스 왼쪽 드래그** — 링크를 잡아 끈다 (물리 끌기)

## run_isaac_sim.sh 옵션

| 옵션 | 뜻 |
|---|---|
| (없음) | GUI, 중력 없음, `servo` 게인 |
| `--gravity` | 로봇에 중력 — 실물처럼 토크 off 하면 팔이 떨어진다 |
| `--gains rl` | 강화학습 설정(SO_ARM101_CFG)의 감쇠 그대로 — 느려서 예제의 이동 제한 시간(5초)을 넘길 수 있다 |
| `--robot-id <ID>` | 영점 파일(`zero_offsets/<ID>.json`) 선택 |
| `--reconvert` | URDF → USD 변환을 다시 한다 |
| `--urdf <파일>` | 다른 위치의 so_arm101.urdf |
| `--headless` | 창 없이 (점검용) |

환경변수: `ISAACSIM_PATH` (Isaac Sim 위치, 기본 `/data/src/isaacsim/_build/linux-x86_64/release`),
예제 쪽 `SO101_ISAAC_HOST` / `SO101_ISAAC_PORT`, `SO101_ISAAC_FRAME=ideal`.

## 실물과 같은 점 · 다른 점

같은 점 — 예제 코드, 단위(관절 °, 그리퍼 %), 관절 한계(강화학습 소프트 한계), 1회 20° 제한,
토크 off 중 명령 거부, 연결하면 토크 on · 끊으면 토크 off, 쉬는 자세(HOME_POSE).

다른 점
- **관절 게인**: 강성 · 토크 상한 · 속도 상한(1.5 rad/s)은 강화학습 설정과 같고, 감쇠만 강성/20 으로 줄였다 (`servo`).
  강화학습 값(감쇠/강성 ≈ 0.4 s)은 실물 서보보다 훨씬 느려 예제의 `move_to` 가 제 시간에 도착하지 못한다.
- **영점**: `zero_offsets/<ID>.json` 이 지금 캘리브레이션과 맞으면(검증됨) 같은 숫자에 **그 실물 팔과 같은 자세**를 잡는다.
  아니면 이상적인 팔(0° = URDF 범위 중앙)로 계산한다. 시작 메시지에 어느 쪽인지 나온다.
- **중력**: 기본은 꺼 둔다 (토크 off 해도 팔이 그 자리에 머물러 손 조작이 쉽다).
- 서보 온도 · 전압은 없다 (늘 정상값).
- 타임라인을 Pause 하면 로봇이 멈추고, 토크 전환 명령은 5초 뒤 오류가 난다. Stop → Play 하면 시작 자세로 돌아간다.

## 구성

```
so101_examples/
├── run_isaac_sim.sh            Isaac Sim 실행 (python.sh)
├── isaac_sim/
│   ├── so101_isaac_server.py   URDF→USD, 로봇 · 드라이브 설정, TCP 명령 수신, 손 조작 창
│   └── assets/                 변환된 USD (자동 생성, git 제외)
├── isaac_backend.py            예제 쪽 백엔드 — 단위 변환 · 안전 제한 · 서버 통신 (표준 라이브러리만)
├── joint_spec.py  joint_frame.py  rl_limits.py  rl_joint_limits.json  zero_offsets/   ← edu_legacy 에서 복사
└── examples/
    ├── robot_helper.py         Robot 클래스 — edu_legacy 와 같은 메서드, 연결 대상만 Isaac Sim
    └── 01 ~ 05 *.py            edu_legacy/examples 와 동일
```

왜 프로세스가 둘인가: Isaac Sim 은 주 스레드에서 화면과 물리를 계속 돌려야 한다. 예제는 `input()` ·
`time.sleep()` 으로 멈춰 서는 코드라 같은 프로세스에 넣으면 그동안 화면이 언다. 실물 로봇이 별도 장치인
것처럼 Isaac Sim 도 별도 프로세스로 두면 예제가 실물과 똑같이 동작한다.

로봇 모델: `isaac_so_arm101` 의 `so_arm101.urdf` (Apache-2.0, 강화학습과 같은 URDF).
