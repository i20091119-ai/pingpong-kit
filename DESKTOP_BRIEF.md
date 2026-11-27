# 설치형(블루투스 다리) — Claude Code 작업 지시

작성 2026-11-27 16:40. `PENTOMINO_APP_BRIEF.md`의 4절(배포)을 이 문서로 바꾼다. 나머지(수업 맥락, 화면, 관절 설정, 작업 순서)는 그대로 유효하다.

## 왜 바꾸나

- 깃허브 페이지(Web Bluetooth) 시험에서 사용자가 연결에 실패함. 원인은 미확인(기록을 받지 못함. 공식 프로그램이 큐브를 잡고 있었을 가능성 있음).
- 사용자는 공식 프로그램처럼 **[연결] → 대기 → 큐브 노랑 버튼 두 번 → 자동으로 잡힘** 흐름을 원한다. 브라우저의 기기 선택 창은 웹에서 없앨 수 없다.
- 사용자 판단: 노트북 15대 설치는 어렵지 않다.

## 구조

```
desktop/
├── bridge.py          블루투스 다리. bleak으로 큐브를 찾아 연결, aiohttp로 화면 제공 + 웹소켓
├── app.html           조종 화면. 프로토콜 모듈(src/pingpong-protocol.mjs) 내장, 전송만 웹소켓
├── requirements.txt   bleak, aiohttp, pyinstaller
└── build.bat          PentominoRobot.exe 생성 (PyInstaller --onefile)
```

- **패킷은 화면(app.html)만 만든다.** bridge.py는 바이트를 20바이트씩 잘라 그대로 쓴다. 파이썬에 프로토콜을 다시 구현하지 않는다.
- 웹소켓 메시지: 화면→다리 `{op:'connect', group}`, `{op:'write', hex}`, `{op:'disconnect'}` / 다리→화면 `{ev:'scanning'|'found'|'connected'|'rx'|'disconnected'|'error', …}`.
- 큐브 고르기: 그룹 번호가 있으면 이름이 정확히 `PINGPONG.NN.AIR`인 것만, 없으면 `PINGPONG(.NN).AIR` 전부. 처음 발견 후 1초 동안 모아 신호가 가장 센 큐브에 연결.
- 화면을 닫으면(웹소켓이 8초 넘게 없으면) 프로그램이 스스로 끝난다. 큐브를 붙잡은 채 남지 않게 하기 위함.
- 창은 Edge/Chrome `--app` 모드로 연다. 없으면 기본 브라우저.

## 현재 상태 (전부 미검증에 가깝다)

| 항목 | 상태 |
|---|---|
| bridge.py 문법, 화면 제공, 웹소켓 왕복 | 리눅스에서 확인(블루투스 없는 환경) |
| app.html 문법 | 확인 |
| 윈도우에서 bleak 스캔·연결·쓰기·알림 | **미확인** |
| PyInstaller exe 생성·실행 | **미확인** |
| 큐브 실물 동작 | **미확인** (HANDOVER와 동일) |

## 할 일 (순서대로)

1. `cd desktop && pip install -r requirements.txt && python bridge.py` → 화면이 열리는지.
2. 공식 프로그램을 **끄고**(큐브를 잡고 있으면 광고가 안 나옴) 큐브 수 1, 그룹 번호 입력 → [연결] → 큐브 노랑 버튼 두 번. 기록 칸의 `다리:` 줄과 Tx/Rx를 본다.
   - `found`가 안 나옴: 광고 이름 확인. `on_adv`에 임시로 모든 이름을 출력해 실제 이름을 본다. 윈도우는 `adv.local_name`이 비고 `device.name`만 오는 경우가 있다.
   - `connected` 뒤 완료 응답(`ce`, 길이 14)이 없음: Rx 원문을 `docs/ANALYSIS.md`에 기록하고 완료 조건을 맞춘다.
   - 윈도우에 큐브가 이미 "페어링된 장치"로 남아 있으면 연결이 꼬일 수 있다. 블루투스 설정에서 지우고 시도.
3. 큐브 4개: 큐브 수 4 → 큐브 1부터 순서대로 노랑 버튼 두 번. `ad` 진행 응답으로 칸이 하나씩 채워지는지, 4개 색 불이 켜지는지.
4. 그룹 번호 10 이상 세트로 3번 반복(HANDOVER 9절 6번). 안 되면 `multiCubeStart`의 그룹 바이트 계산을 원본 util과 다시 대조.
5. 조립한 로봇에서 큐브별 ±90° → 지시서 2절 C~F 기록.
6. `build.bat` → `dist\PentominoRobot.exe`. 다른 노트북 1대에 복사해 실행(파이썬 없는 PC). 백신·SmartScreen 경고가 뜨면 사용자에게 알린다.
7. 통과하면 app.html을 지시서 3.3절 학생용 화면(관절별 왼쪽/펴기/오른쪽 + 실행)으로 바꾼다. 지금 화면은 시험용(큐브별 ±90°, ±5° 버튼)이다.

## 주의

- exe는 노트북마다 따로 실행한다. 포트는 8765부터 빈 곳을 쓴다.
- 검은 콘솔 창은 일부러 남겼다(오류가 보임). 수업용 최종본에서는 `--noconsole`을 검토하되, 그 경우 종료 방법(화면 닫기)이 확실히 동작하는지 먼저 확인.
- `examples/pentomino-test.html`(Web Bluetooth판)은 지우지 않는다. 비교 시험용.
