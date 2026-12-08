# isaacsim_examples — Isaac Sim 에서 SO-ARM101 관절 다루기

Isaac Sim 의 **Script Editor** 에서 돌리는 가장 작은 예제. 실습 2 (로봇 불러오기 · 관절 조작) 에서 쓴다.
실물 로봇용 `edu_legacy/examples` 와 사용법이 같다 (`read` · `move` · `move_to` · `pose`).

| 예제 | 배우는 것 | 로봇이 움직이나 |
|---|---|---|
| `01_read_joints.py` | 관절 각도 **읽기** | 안 움직임 |
| `02_set_pose.py` | 자세를 **직접 적어서** 놓기 (순간이동) | 한순간에 그 자세 |
| `03_move_joint.py` | **목표 각도** 주기 (드라이브가 끌고 감) | 몇 초에 걸쳐 움직임 |

## 실행

1. 로봇을 가져와 두고 (URDF 가져오기 · Base Type Fixed · Gain Tuner 로 게인 입력), **▶ Play**
2. `Window › Script Editor` → `File › Open` 으로 예제를 열어 **Run** (Ctrl+Enter)

저장소를 `~/edu_isaac` 이 아닌 곳에 받았다면 예제의 `~/edu_isaac` 을 바꾸거나,
Isaac Sim 을 켜기 전에 `export EDU_ROOT=<저장소 폴더>` 를 한다.

## 자주 나는 오류

| 메시지 | 이유 / 해결 |
|---|---|
| `먼저 ▶ Play 를 누르세요.` | Play 전에는 각도를 읽을 수 없다 |
| `로봇을 찾지 못했습니다.` | 로봇을 아직 가져오지 않았다 |
| `ModuleNotFoundError: so101_sim` | 저장소 폴더가 다르다 → `EDU_ROOT` 를 확인 |

`move` 는 목표만 주고 기다리지 않는다 (Script Editor 는 한 번에 실행되므로). 몇 초 뒤 `pose()` 로 확인한다.
각도는 모두 도(°) — 시뮬레이션의 그리퍼도 각도다 (실물 `edu_legacy` 의 그리퍼 % 와 다름).
