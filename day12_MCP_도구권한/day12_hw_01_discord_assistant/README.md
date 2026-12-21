# 12일차 과제 01 바이브코딩 디스코드 미니 비서

내 할 일과 일정을 관리하고, 오늘 할 일을 추천해 디스코드 알림 채널로 알려 주고, 채널을 읽고 요약하는 미니 비서를 만듭니다. 심화에서는 공부 영상 찾기와 공지 이미지 만들기를 더합니다. 할 일과 공휴일(심화에서는 영상 검색과 이미지 생성도)은 내가 FastMCP 로 만든 MCP 서버의 도구이고, 디스코드는 내가 찾아 고른 공개 MCP 서버의 도구입니다. 여러 서버를 `ClientGroup` 으로 묶어 네임스페이스(서버 이름을 도구 이름 앞에 붙여 서버별로 이름을 나누는 것)를 붙이고, 쓰기 도구는 권한 정책표에 따라 바로 실행하거나, 내가 승인한 뒤 실행하거나, 막습니다.

## 실행과 검증 결과

03절의 키와 봇을 준비한 뒤 이 과제 폴더에서 실행합니다. 첫 줄은 연습 서버의 알림 채널 ID를 현재 PowerShell 세션에만 지정합니다. ID가 없거나 실제 `#알림`과 일치하지 않으면 이 채널도 전송 전에 승인을 받습니다.

```powershell
$env:DISCORD_ALERT_CHANNEL_ID = '1584475205609459804'
uv run python -m streamlit run streamlit_app.py
```

- [비서 서버](outputs/test_assistant_server.txt)와 [Discord 연결](outputs/test_mcp_clients.txt)에서 도구 6개와 27개를 각각 확인했습니다. [권한 검사](outputs/test_tool_policy.txt)에서는 33개 중 10개가 허용됐습니다.
- [Jev 분류](outputs/test_choice.txt)에서 대표 요청 세 가지와 인사말이 예상한 유형으로 분류됐습니다. [그래프 테스트](outputs/test_graph.txt)에서 승인 전후 할 일 0건과 1건, 전송 거절 뒤 동일한 공부 채널 메시지 목록, 알림 채널 수신을 확인했습니다.
- [화면 테스트](outputs/test_streamlit.txt)에서 앞서 등록한 할 일의 삭제를 거절한 뒤에도 1건이 남았습니다. 새 대화를 누르면 대화 번호가 바뀌고 화면 기록이 비워졌습니다.
- [승인 화면](outputs/approval.png) · [알림 채널](outputs/discord_alert.png) · [공부 채널 요약](outputs/summary.png) · [컴파일된 그래프 원본](outputs/graph.mmd)

![요청 분류와 세 가지 처리 경로](outputs/graph.svg)

화면 테스트는 `uv run python tests/test_streamlit.py`로 실행합니다. `uv run python tests/test_graph.py --send-alert`는 **실제로 알림 채널에 글을 보냅니다.** 전송 없이 검사할 때는 이 옵션을 생략합니다.

## 01. 요구사항

- **대상 사용자:** 스터디나 동아리 디스코드 서버를 운영하며 할 일을 챙기는 수강생
- **해결할 문제:** 할 일과 공휴일을 따로 보고, 채널 대화를 따라잡고, 공지를 손으로 올리면 시간이 많이 듭니다. 비서가 내 확인 없이 할 일을 지우거나 메시지를 보내면 되돌리기 어렵습니다
- **핵심 기능:** 대화 화면에서 할 일을 등록, 조회, 수정, 삭제하고, 다가오는 공휴일을 함께 보고 오늘 할 일을 추천받아 알림 채널로 보냅니다. 채널의 최근 메시지를 요약하고, 읽은 메시지에는 👀 반응을 기본으로 답니다. 쓰기 도구는 권한 정책표대로 바로 실행하거나, 승인한 뒤 실행하거나, 막습니다
- **완료 기준:** 비서 MCP 서버와 내가 고른 디스코드 MCP 서버를 `mcp.json` 에 적어 `ClientGroup` 으로 묶고, 권한 정책표대로 넘길 도구와 승인할 도구를 정합니다. 분류 노드와 유형별 노드, 쓰기 승인, 체크포인터를 단 그래프를 대화 화면에 연결합니다. compile 한 그래프 구조 그림과 승인 화면 캡처를 `outputs/` 에 저장하고, 아래 "기술적 의사결정"을 단계마다 적습니다. 03절 준비와 1~5단계가 필수이고 2시간 안팎이 걸립니다

완성한 비서로 확인할 대표 요청입니다.

- "내일 'RAG 평가 노트 정리' 할 일 추가해 줘"
- "오늘 할 일 추천해서 알림 채널에 보내 줘"
- "공부 채널의 최근 메시지 10개를 세 줄로 요약해 줘"
- (심화 1) "RAG 평가 영상 3개 찾아서 공부 채널에 올려 줘"
- (심화 1) "스터디 공지 배너 이미지를 만들어 줘"

## 02. 파일 구조

```text
day12_hw_01_discord_assistant/
├── README.md
├── AGENTS.md
├── .gitignore
├── mcp.json
├── streamlit_app.py
├── outputs/
├── tests/
└── 단계마다 만드는 파이썬 파일
```

| 파일 또는 폴더 | 역할 |
|---|---|
| `README.md` | 이 안내와 내 기술적 의사결정 |
| `AGENTS.md` | Codex 가 이 폴더에서 지킬 규칙 |
| `.gitignore` | GitHub 에 올리지 않을 것. `__pycache__/`, `checkpoint.db`, `todos.db` 로 시작하는 파일, `mcp_server.log` |
| `mcp.json` | 띄울 MCP 서버의 실행 명령(표준 `mcpServers` 꼴). 처음에는 비어 있고 2단계에서 채웁니다. 심화 1 에서 서버를 더합니다 |
| `streamlit_app.py` | Solar 와 대화하는 Streamlit 대화 화면 기본 예시. 5단계에서 그래프와 승인 버튼을 연결합니다 |
| `outputs/` | 단계마다 실행 결과와 그림, 만든 이미지를 저장하는 폴더 |
| `tests/` | 단계마다 만드는 테스트 파일 |
| 단계마다 만드는 파이썬 파일 | MCP 서버, 권한 정책표, 그래프 같은 본 코드입니다. 이 폴더에 만들고 `uv run python 파일이름.py` 로 실행합니다. 파일 이름과 함수는 Codex 와 정합니다 |

쓰는 키는 저장소 맨 위 `.env` 의 `UPSTAGE_API_KEY`(Solar), `TIMELY_API_KEY`(Jev), `DATA_GO_KR_KEY`(공휴일), `YOUTUBE_API_KEY`, `DISCORD_TOKEN`, `DISCORD_ALERT_CHANNEL_ID` 입니다. 할 일 DB(`todos.db`)는 서버가 처음 실행할 때 만들고, 저장소에는 올리지 않습니다.

## 03. 준비

### 디스코드 서버와 봇

화면 조작은 Codex 가 Playwright MCP 로 하고, 로그인, 비밀번호, 이메일 인증, 사람확인 인증, 봇 토큰은 내가 직접 합니다. 이 준비는 Codex 모델 버튼에서 **GPT-6.1 Terra High** 로 바꿔서 합니다.

1. Codex 에 Playwright MCP 가 없으면 3일차 실습 06절처럼 연결합니다
2. Codex 요청(준비):
   ```text
   Playwright MCP 로 디스코드 연습 서버와 봇을 준비해 줘.
   1) 연습용 서버를 새로 만들고 텍스트 채널 공부와 알림을 둬. 공부에는 스터디 대화처럼 메시지를 열 개쯤 적어 줘.
   2) Discord Developer Portal 에서 애플리케이션을 만들고, 설치 링크를 없음으로 바꾼 뒤 봇의 공개 봇을 꺼 줘.
   3) OAuth2 URL 재생기에서 bot 과 봇 권한 채널 보기, 메시지 보내기, 메시지 기록 보기, 반응 추가를 골라 만든 주소로 봇을 이 연습 서버에 초대해 줘.
   로그인, 비밀번호, 사람확인 인증이 나오면 그 화면에서 멈추고 알려 줘. 토큰 초기화는 누르지 마.
   ```
3. Codex 가 멈추면 그 브라우저 창에서 로그인, 이메일 인증, 사람확인 인증을 직접 하고 "했어, 계속해 줘" 라고 보냅니다
4. **봇(Bot)** 페이지의 **토큰 초기화(Reset Token)** 는 내가 직접 누르고(계정 비밀번호를 묻습니다), 한 번만 보이는 토큰을 저장소 맨 위 `.env` 의 `DISCORD_TOKEN=` 뒤에 붙입니다
5. 연습 서버의 멤버 목록에 봇이 보이는지 봅니다. 다른 사람의 서버나 수업 서버는 쓰지 않습니다

<details><summary>힌트</summary>

직접 하거나 Codex 가 헤맬 때 볼 화면 이름입니다.

- 계정 이메일을 인증하지 않았으면 애플리케이션을 만들 수 없습니다. 디스코드 앱의 **사용자 설정 > 계정** 에서 인증합니다
- **설치(Installation)** 페이지의 **설치 링크(Install Link)** 를 **없음(None)** 으로 저장한 뒤 **봇** 페이지의 **공개 봇(Public Bot)** 을 끕니다. 설치 링크가 남아 있으면 공개 봇을 끈 설정이 저장되지 않습니다
- **OAuth2** 페이지의 **OAuth2 URL 재생기(URL Generator)** 에서 스코프 `bot` 과 봇 권한 **채널 보기(View Channels)**, **메시지 보내기(Send Messages)**, **메시지 기록 보기(Read Message History)**, **반응 추가(Add Reactions)** 를 고릅니다. **생성된 URL** 을 열었을 때 "Discord 앱이 실행됨" 화면이 나오면 **Discord로 계속하기** 를 누릅니다
- "입력 속도를 제한 중이에요" 가 나오면 몇 분 뒤 다시 합니다

</details>

봇에 켤 intent 는 2단계에서 고른 디스코드 MCP 서버의 문서를 보고 맞춥니다. 권한을 바꿀 때는 새 초대 주소로 다시 초대합니다. 토큰이 밖으로 나갔으면 **토큰 초기화** 를 다시 눌러 새 토큰으로 바꿉니다. 옛 토큰은 그때부터 쓸 수 없습니다.

### 키와 도구

- VS Code 의 **File > Open Folder** 로 `내작업/day12_MCP_도구권한/day12_hw_01_discord_assistant` 폴더를 엽니다. Codex 는 이 폴더의 `AGENTS.md` 를 규칙으로 읽습니다
- 저장소 맨 위 `.env` 를 봅니다. `UPSTAGE_API_KEY`, `TIMELY_API_KEY`, `DATA_GO_KR_KEY`, 심화 1 의 `YOUTUBE_API_KEY` 는 앞 일차에 넣은 것을 그대로 쓰고, `DISCORD_TOKEN` 은 위에서 넣었습니다. `DISCORD_ALERT_CHANNEL_ID` 는 2단계에서 적습니다. 이 폴더에는 `.env` 를 만들지 않습니다
- 심화 1 을 하려면 터미널에서 `codex login status` 로 Codex CLI 로그인을 봅니다. 이미지 생성이 12일차 실습 06 처럼 Codex CLI 를 부릅니다
- 이 폴더에서 `uv run python -m streamlit run streamlit_app.py` 로 기본 대화 화면을 띄우고 "오늘 할 일 추천해 줘" 라고 묻습니다. 모델이 내 할 일을 모르는 채 답하는 것을 봅니다

## 04. TODO 정리

03절 준비와 1~5단계는 필수이고(2시간 안팎), 심화와 "(선택)" 줄은 시간이 남을 때 합니다. "Codex 요청" 줄의 괄호 안은 요청의 종류이고, 따옴표 안이 Codex 에게 보낼 말의 예입니다. 내 말로 바꿔 써도 됩니다. 단계마다 도구 결과를 먼저 보고, 상세 설계, 구현 계획, 구현, 결과 확인 순서로 갑니다.

**Codex 모델:** 03절 디스코드 준비, 단계마다의 상세 설계와 구현 계획, 특히 4단계에서 LangGraph 그래프 구조 안을 짤 때는 모델 버튼에서 **GPT-6.1 Terra High** 로 바꿉니다. 구현과 결과 확인은 평소의 **GPT-6 Luna High** 로 해도 됩니다.

**테스트 파일**은 그 단계에서 만든 코드를 대화 화면 없이 정해 둔 입력으로 실행해, 체크리스트에서 볼 값을 출력하는 파이썬 파일입니다.

Codex 의 추천이나 계획에 모르는 말, 근거가 없는 선택, 과제 조건과 맞지 않는 부분이 보이면 승인하기 전에 되묻습니다.

| 되물을 때 | 예 |
|---|---|
| 까닭 | "그 방법을 고른 까닭이 뭐야?", "공식 문서 어디에 그렇게 나와?" |
| 더 나은 방법 | "그 방법보다 더 좋은 방법이 있어?" |
| 방법 비교 | "다른 방법 두세 개와 장단점을 표로 비교해 줘" |

### 1단계 비서 MCP 서버

**목표:** 할 일을 등록, 조회, 수정, 삭제하는 도구(SQLite)와 공휴일, 남은 날 도구를 가진 비서 MCP 서버를 FastMCP 로 만듭니다. 11일차 폴더의 `utils/todo_tools.py` 와, 10일차 노트북 `day10_02_create_agent.ipynb` 응용 2 의 특일 정보 공휴일 도구 `find_public_holidays`(키 `DATA_GO_KR_KEY`)를 참고합니다. 모델 없이 서버를 stdio 로 띄워 도구를 직접 불러 봅니다.

- [o] Codex 요청(도구 확인): "11일차 utils/todo_tools.py 의 도구 넷과 10일차 day10_02_create_agent.ipynb 응용 2 의 find_public_holidays 와 10일차 holiday_tools.py 의 days_until 을 읽고 도구마다 인자와 돌려주는 값을 표로 보여 줘"
- [o] Codex 요청(상세 설계): "이 도구들로 비서 MCP 서버를 FastMCP 로 만들려고 해. 도구 이름, 읽기 전용 표시, 할 일 DB 위치를 추천해 줘"
- [o] 상세 설계와 기술적 의사결정을 README 에 적기
- [o] Codex 요청(구현 계획): "서버와, 서버를 stdio 로 띄워 도구를 하나씩 직접 불러 보는 테스트 파일을 만드는 계획을 보여 줘. 테스트 파일은 원본 DB 말고 새 DB 를 써 줘"
- [o] 계획을 읽고 모르는 부분은 되물은 뒤 승인하고 구현
- [o] Codex 요청(테스트 실행): "1단계 테스트 파일을 실행하고 출력을 그대로 보여 줘"
- [o] 테스트 파일 출력에서 도구 목록과 읽기 전용 표시, 할 일 추가, 조회, 수정, 삭제 결과, 공휴일 결과를 보기
- [o] commit

### 2단계 디스코드 MCP 서버 찾아 연결하기

**목표:** 디스코드는 공식 MCP 서버가 없어 커뮤니티 서버 가운데 직접 골라야 합니다. 믿을 만한지, 위험한 도구가 무엇인지, 토큰을 어떻게 받는지를 보고 하나를 골라 `mcp.json` 에 1단계 서버와 함께 적고, `ClientGroup` 으로 묶어 모델 없이 도구 목록을 받습니다.

- [o] Codex 요청(후보 조사): "디스코드 MCP 서버 후보를 둘 이상 찾아 믿을 만한지와 위험한 도구를 근거 링크와 함께 표로 비교하고 하나를 추천해 줘. 고르는 것은 내가 할게"
- [ ] 표의 링크를 직접 열어 내용이 맞는지 확인하고 README 의 "2단계" 비교표에 내 말로 적기
- [o] 서버 하나를 직접 고르고, 고른 까닭과 위험한 도구의 처리를 README 에 내 말로 적기
- [o] 고른 서버의 문서대로 봇의 intent 를 켜고, 권한이 더 필요하면 URL Generator 로 새 주소를 만들어 다시 초대하기
- [o] Codex 요청(구현 계획): "고른 서버를 버전을 고정해서 mcp.json 에 1단계 서버와 함께 적고, 두 서버를 ClientGroup 으로 묶어 도구 목록을 보는 테스트 파일의 계획을 보여 줘. 토큰은 mcp.json 에 적지 말고 .env 에서 읽어 넣고, 서버 설정은 고른 서버 문서대로 mcp.json 에 적어 줘. 읽기 도구로 공부 채널 메시지를 읽고 텍스트 채널 이름과 id 도 출력해 줘"
- [o] 계획을 읽고 모르는 부분은 되물은 뒤 승인하고 구현
- [o] Codex 요청(테스트 실행): "2단계 테스트 파일을 실행하고 출력을 그대로 보여 줘"
- [o] 테스트 파일 출력에서 도구 이름이 모두 서버 이름으로 시작하는지(`discord_discord_...` 처럼 겹쳐 보여도 정상), 읽은 메시지가 디스코드 앱의 `공부` 채널과 같은지 보기
- [ ] 출력의 `알림` 채널 id 를 저장소 맨 위 `.env` 의 `DISCORD_ALERT_CHANNEL_ID=` 뒤에 적기(MCP 서버가 아니라 3단계 조건에서 내 코드가 씀. 토큰은 03절에서 적었음)
- [o] `mcp.json` 에 토큰 값이 없는지 보기
- [o] commit

<details><summary>힌트</summary>

서버가 아예 뜨지 않고 `EACCES`(실행 권한 없음) 같은 오류가 나면, 그 서버가 내 운영체제에서 실행되는지부터 봅니다. 고치기 어려우면 다른 후보를 고릅니다. 도구 목록은 나오는데 도구를 부르면 실패하거나 메시지 내용이 비어 오면, 서버가 표준 오류에 남긴 기록과 봇의 intent 를 봅니다.

</details>

### 3단계 권한 정책표

**목표:** 2단계에서 받은 도구 목록으로 권한 정책표(도구, 종류, 정책, 조건)를 README 에 적고, 코드가 그 표대로 지키게 합니다. 금지 도구와 표에 없는 도구는 에이전트에 넘기지 않고, 승인 후 실행 도구는 내가 승인한 뒤에만 실행하며, 디스코드 메시지 보내기는 알림 채널만 바로 실행하고 다른 채널이면 승인 후 실행합니다. 이 셋을 코드로 지키는 방법은 수업 노트북 02 함께 따라 하기 1 과 같습니다.

- [ ] Codex 요청(도구 확인): "2단계 테스트 파일로 도구마다 이름과 읽기 전용 표시, 파괴 표시를 표로 보여 줘"
- [o] README 의 "3단계 권한 정책표"를 채우기
- [ ] Codex 요청(상세 설계): "README 의 권한 정책표를 코드로 옮기려고 해. 넘길 도구와 interrupt_on 에 넣을 도구를 뽑는 방법, 알림 채널 조건을 지키는 방법을 추천해 줘"
- [o] 상세 설계와 기술적 의사결정을 README 에 적기
- [ ] Codex 요청(구현 계획): "정책표 코드와, 모델 없이 넘길 도구와 승인할 도구를 출력하고 알림 채널과 다른 채널로 보내는 경우에 멈추는지 출력해 보는 테스트 파일의 계획을 보여 줘"
- [ ] 계획을 읽고 모르는 부분은 되물은 뒤 승인하고 구현
- [o] Codex 요청(테스트 실행): "3단계 테스트 파일을 실행하고 출력을 그대로 보여 줘"
- [o] 테스트 파일 출력에서 금지 도구가 넘길 도구에 없는지, 알림 채널은 바로 실행이고 다른 채널은 멈춤인지 보기
- [o] Codex 요청(이름 확인): "interrupt_on 에 서버 이름이 빠진 도구 이름을 넣으면 어떻게 되는지 알려 줘"
- [o] commit

### 4단계 그래프

**목표:** 분류 노드가 Jev(6일차 `Choice`)로 내 말의 유형을 고르고, 유형별 노드 안 `create_agent` 가 3단계에서 고른 도구로 답하는 그래프를 `StateGraph` 로 만듭니다. 유형은 내가 정합니다(예: 일정과 할 일, 디스코드, 일반 대화). 3단계의 승인 목록과 `AsyncSqliteSaver` 체크포인터를 붙여 승인 후 실행 도구 앞에서 멈추고 이어 가게 합니다.

- [ ] Codex 모델을 **GPT-6.1 Terra High** 로 바꾸고 Codex 요청(전체 구조): "1~3단계 파일을 보고 이 비서의 그래프 구조 안을 두세 개 짜서 안마다 노드, 엣지, 장단점을 보여 줘. 코드는 아직 짜지 마"
- [o] 고르거나 수정한 안의 유형, 노드, 엣지를 "최종 선택한 그래프 구조도" 칸에 적기
- [ ] (선택) Codex 요청(구조 비교 HTML): "그 구조 안들을 안마다 구조도와 장단점을 내가 이해하기 쉽고 비교할 수 있도록 HTML 로 만들어 outputs 에 저장하고 브라우저로 열어 줘"
- [o] (선택) Codex 요청(구조도 그림): "최종 선택한 그래프 구조도에 적은 노드와 엣지만 보고 그림으로 그려 outputs 에 저장해 줘"
- [o] Codex 요청(분류 확인): "README 에 적은 유형으로 Jev 의 Choice 를 먼저 확인해 줘. 01절 대표 요청의 앞 셋과 '안녕' 을 넣고 고른 선택지와 확률을 그대로 보여 줘"
- [ ] Codex 요청(상세 설계): "최종 선택한 그래프 구조도대로 State 필드, 노드마다 넘길 도구, 엣지, 체크포인터를 추천해 줘"
- [o] 상세 설계와 기술적 의사결정을 README 에 적기
- [ ] Codex 요청(구현 계획): "그래프와 테스트 파일의 계획을 보여 줘. 테스트 파일은 할 일 추가를 승인하고, 오늘 할 일 추천을 알림 채널로 보내고, 공부 채널로 보내기를 거절하고, 공부 채널 메시지를 지워 달라고도 해 봐. 할 일 추가 전후의 할 일 목록과, 멈췄을 때 체크포인터에 저장된 다음 노드도 출력해 줘. compile 한 구조 그림도 outputs 에 저장해 줘"
- [ ] 계획을 읽고 모르는 부분은 되물은 뒤 승인하고 구현
- [o] Codex 요청(테스트 실행): "4단계 테스트 파일을 실행하고 출력을 그대로 보여 줘"
- [o] 테스트 파일 출력에서 할 일 목록이 승인한 뒤에만 하나 늘었는지 보기
- [o] 알림 채널로 보내기는 멈추지 않고, 디스코드 앱의 `알림` 채널에 글이 왔는지 보기
- [o] 공부 채널로 보내기는 멈췄고, 거절한 뒤 `공부` 채널에 글이 없는지 보기
- [o] 메시지 지우기 요청에는 지울 도구가 없다고 답하고, `공부` 채널 메시지가 그대로인지 보기
- [o] 멈췄을 때 체크포인터에 저장된 다음 노드(`aget_state` 의 `next`)가 멈춘 노드인지 보기
- [o] 구조 그림이 최종 선택한 그래프 구조도와 같은지 보기
- [o] commit

### 5단계 대화 화면

**목표:** 4단계 그래프를 `streamlit_app.py` 에 연결합니다. 그래프가 멈추면 도구 이름과 인자, 승인과 거절 버튼을 보이고, 누른 결정으로 이어 갑니다. 대화는 `thread_id` 로 이어 가고, 사이드바의 "새 대화" 버튼으로 새 `thread_id` 를 시작합니다.

- [ ] Codex 요청(상세 설계): "4단계 그래프를 streamlit_app.py 의 TODO 자리에 연결하려고 해. 가장 단순하게 비동기 그래프를 부르는 방법, 승인과 거절 버튼, thread_id 로 대화를 이어 가는 방법을 추천해 줘"
- [o] 상세 설계와 기술적 의사결정을 README 에 적기
- [ ] Codex 요청(구현 계획): "상세 설계대로 streamlit_app.py 를 고치는 계획을 보여 줘"
- [ ] 계획을 읽고 모르는 부분은 되물은 뒤 승인하고 구현
- [o] 화면에서 대표 요청 셋(할 일 추가, 추천을 알림 채널로, 채널 요약)을 해 보고, 다른 채널로 보내기를 한 번 거절하기
- [o] 채널 요약 뒤 디스코드 `공부` 채널의 읽은 메시지에 👀 반응이 달렸는지 보기
- [o] "방금 추가한 할 일 지워 줘" 처럼 앞 대화에 이어 말해 보기
- [o] 승인 버튼이 보이는 화면과 알림 채널을 캡처해 `outputs/` 에 저장하기
- [o] commit

### 심화 1 유튜브와 이미지

**목표:** 11일차의 유튜브 검색 도구와 12일차 실습 06 의 이미지 생성 도구를 이 폴더의 MCP 서버로 가져와 `mcp.json` 에 더합니다. 권한 정책표에 행을 더하고, 그래프에 자료 조사와 이미지 만들기 유형을 더합니다.

- [ ] Codex 요청(도구 확인): "11일차 utils/youtube_tools.py 의 search_videos 와 12일차 day12_06_codex_image_mcp/image_server.py 의 generate_image 를 읽고 인자, 돌려주는 값, 쓰는 키를 표로 보여 줘"
- [ ] Codex 요청(상세 설계): "두 도구를 이 폴더의 MCP 서버로 가져오려고 해. 서버를 어떻게 나눌지, 권한 정책표에 더할 행, 그래프에 더할 유형과 노드를 추천해 줘"
- [o] README 의 권한 정책표에 행을 더하고, 상세 설계와 기술적 의사결정을 적기
- [ ] Codex 요청(구현 계획): "상세 설계대로 서버를 만들어 mcp.json, 권한 정책표 코드, 그래프에 더하는 계획을 보여 줘"
- [ ] 계획을 읽고 모르는 부분은 되물은 뒤 승인하고 구현
- [o] 화면에서 "RAG 평가 영상 3개 찾아서 공부 채널에 올려 줘" 와 "스터디 공지 배너 이미지를 만들어 줘" 를 해 보고, 채널의 글과 `outputs/` 의 이미지를 보기
- [o] commit

### 심화 2 예약 알림

**목표:** 정한 시각에 오늘 할 일을 알림 채널로 보내는 스크립트를 만들어 내 컴퓨터의 작업 스케줄러(Windows)나 cron(Mac)에 등록합니다. 사람이 없을 때 도는 스크립트라 모델을 거치지 않습니다.

- [ ] Codex 요청(구현 계획): "오늘 할 일과 이번 달 공휴일을 모델 없이 모아 알림 채널로 보내는 스크립트와, 내 운영체제에서 매일 아침 실행하게 등록하는 방법을 보여 줘"
- [o] 한 번 직접 실행해 알림 채널에 글이 오는지 보고 등록하기
- [o] commit

### 심화 3 이미지를 채널에 첨부

**목표:** 심화 1 에서 만든 이미지를 채널에 파일로 함께 올립니다. 고른 디스코드 서버가 파일 첨부를 받지 않으면 이미지 경로를 메시지에 적는 것으로 끝냅니다.

- [ ] Codex 요청(도구 확인): "고른 디스코드 MCP 서버의 보내기 도구가 파일 첨부를 받는지, 받으면 어떤 꼴과 크기 제한인지 문서와 코드로 확인해 줘"
- [ ] 상세 설계와 기술적 의사결정을 적고, 계획 승인 뒤 구현
- [ ] 화면에서 이미지를 만들어 채널에 올리고 디스코드에서 보기
- [o] commit

### 심화 4 Codex 에 연결

**목표:** 고른 디스코드 서버를 Codex 에도 연결해 Codex 의 승인 창과 내 앱의 승인 버튼을 비교합니다. 연결 방법은 [Codex에 MCP 서버 연결](/docs/guide-codex-mcp-connect) 안내서와 같습니다.

- [ ] Codex 요청(연결 설계): "이 폴더 mcp.json 의 디스코드 서버를 Codex 에 연결하려고 해. 토큰을 설정 파일에 적지 않는 방법이 있는지 공식 문서로 확인하고, 보내기 도구만 승인 창을 띄우는 설정을 보여 줘"
- [o] VS Code 를 다시 열고 `/mcp` 에서 도구 목록을 본 뒤, 메시지 보내기를 한 번 **Allow once**, 한 번 **Deny** 하기
- [o] 두 승인 방식이 무엇이 같고 다른지 "심화에서 한 것"에 적기
- [o] commit

## 05. 기술적 의사결정

### 1단계 비서 MCP 서버

- **상세 설계**　[FastMCP 서버](assistant_server.py)를 표준 입출력(stdio)으로 띄운다. 할 일 등록·조회·수정·삭제는 SQLite 파일 `todos.db`의 `todos(id, date, task)`를 사용한다. 공휴일은 특일 정보 API에서 월별로 조회하고, 남은 날은 입력한 날짜에서 오늘 날짜를 빼서 계산한다.
- **에이전트 추천과 근거**　테스트할 때는 `ASSISTANT_TODO_DB`로 임시 DB를 지정한다. [실행 결과](outputs/test_assistant_server.txt)에서 1번 할 일의 날짜만 바꿨을 때 내용이 유지됐고, 존재하지 않는 날짜인 `2027-02-30`으로 수정하려 했을 때 기존 기록이 그대로 남았다.
- **내 의견**　같은 과제를 여러 날에 걸쳐 할 수 있으니 제목이 같아도 수정하거나 지울 항목을 구별할 수 있어야 한다.
- **최종 결정과 이유**　등록할 때 받은 번호로 수정·삭제 대상을 정한다. 조회와 계산 도구 3개에만 `readOnlyHint=True`를 붙이고, 기존 기록을 바꾸거나 지우는 두 도구에는 `destructiveHint=True`를 붙여 변경의 영향을 구분했다.

### 2단계 디스코드 MCP 서버

#### 후보 비교표

두 후보 모두 커뮤니티가 배포한다. 버전과 배포일은 npm의 `latest` 태그와 배포 시각(UTC)을 기준으로 확인했다. 내려받기 수는 **2026년 12월 14일~20일**에 집계된 패키지 전체 버전의 합계다.

| 서버 | 저장소와 패키지 | 배포 현황과 확인 근거 | 위험한 도구와 제한 방법 | 봇 토큰 전달 방식 |
|---|---|---|---|---|
| A. **PaSympa** (선택) | [GitHub](https://github.com/PaSympa/discord-mcp/blob/f8115ac5c55e3e8f34adce5de38329e12c4f32e6/README.md) · [npm](https://www.npmjs.com/package/@pasympa/discord-mcp) | 비공식 · MIT · [2.7.1, 2026-12-07](https://registry.npmjs.org/@pasympa/discord-mcp) · [1,438회](https://api.npmjs.org/downloads/point/2026-12-14:2026-12-20/@pasympa/discord-mcp) | 서버와 도구 묶음을 제한할 수 있다. `messages`에 남는 단건·일괄 삭제는 앱에서 제외한다. 조회만 필요할 때는 `DISCORD_MCP_READ_ONLY=true`로 쓰기를 끌 수 있다. | 환경 변수 `DISCORD_TOKEN` |
| B. **barryyip0625** | [GitHub](https://github.com/barryyip0625/mcp-discord/blob/211b30382adb664c0ef387330ac5fc06e962c94d/README.md) · [npm](https://www.npmjs.com/package/mcp-discord) | 비공식 · MIT · [1.5.4, 2026-11-26](https://registry.npmjs.org/mcp-discord) · [2,410회](https://api.npmjs.org/downloads/point/2026-12-14:2026-12-20/mcp-discord) | 메시지·채널·역할 삭제와 웹훅 관리 도구가 있다. 도입한다면 봇에 관리 권한을 주지 않고 앱에서 필요한 도구만 허용한다. | 환경 변수 `DISCORD_TOKEN`을 지원한다. `--config`에 토큰을 직접 넣으면 프로세스 인자에 노출될 수 있다. |

- **상세 설계**　[mcp.json](mcp.json)에 비서와 Discord 서버의 실행 명령을 두고 [클라이언트 코드](mcp_clients.py)에서 실행 직전에 봇 토큰을 전달한다. `ClientGroup`으로 묶은 뒤 서버 이름이 앞에 붙은 도구 이름을 사용한다.
- **에이전트 추천과 근거**　PaSympa를 추천했다. A는 `DISCORD_ALLOWED_GUILDS`로 연습 서버 하나를 지정하고 `DISCORD_MCP_TOOLSETS`로 도구 묶음을 선택할 수 있다. [연결 테스트](outputs/test_mcp_clients.txt)에서 비서 도구 6개와 Discord 도구 27개를 확인했고, 공부 채널의 최근 글 10개가 본문까지 읽혔다.
- **내 의견**　B의 주간 다운로드 수가 더 많았다. 이 과제에서는 봇이 어느 서버에서 무엇을 할 수 있는지 설정으로 제한하는 기능을 더 중요하게 봤다.
- **최종 결정과 이유**　`@pasympa/discord-mcp@2.7.1`로 버전을 고정하고 `discovery,messages`만 켰다. 본문을 읽기 위해 Message Content Intent를 사용하고 회원 목록 요청은 껐다. 알림 전송과 👀 반응이 필요하므로 쓰기 도구는 아래 정책에 따라 개별적으로 허용했다.

### 3단계 권한 정책표

[기본 단계](outputs/test_mcp_clients.txt)에서는 33개 중 10개를 허용했다. [심화 단계](outputs/test_advanced_policy.txt)에서는 두 도구를 추가해 **35개 중 12개를 허용하고 23개를 제외**했다. 표에 없는 조회 도구 9개와 새로 추가되는 도구도 기본 차단한다.

| 도구 | 종류 | 정책 | 조건 |
|---|---|---|---|
| `assistant_list_todos` | 읽기 · 할 일 조회 | 바로 실행 | |
| `assistant_find_public_holidays` | 읽기 · 공휴일 조회 | 바로 실행 | |
| `assistant_days_until` | 읽기 · 남은 날 계산 | 바로 실행 | |
| `media_search_videos` | 읽기 · 영상 검색 | 바로 실행 | 요청당 1~5개 |
| `media_generate_image` | 쓰기 · 이미지 생성 | 승인 후 실행 | Codex 사용량이 발생하며 채널 전송은 따로 확인한다. |
| `assistant_add_todo` | 쓰기 · 등록 | 승인 후 실행 | |
| `assistant_update_todo` | 쓰기 · 수정 | 승인 후 실행 | |
| `assistant_delete_todo` | 쓰기 · 삭제 | 승인 후 실행 | |
| `discord_discord_list_channels` | 읽기 · 채널 목록 | 바로 실행 | |
| `discord_discord_read_messages` | 읽기 · 메시지 조회 | 바로 실행 | |
| `discord_discord_add_reaction` | 쓰기 · 반응 추가 | 바로 실행 | 요약할 때 읽은 글에 👀를 단다. 반응을 빼 달라고 하면 생략한다. |
| `discord_discord_send_message` | 쓰기 · 메시지 전송 | 바로 실행 | 전송 대상과 `DISCORD_ALERT_CHANNEL_ID`가 둘 다 연습 서버의 `#알림` ID와 일치할 때만 바로 실행한다. 그 외에는 승인이 필요하다. |
| `discord_discord_delete_message` | 쓰기 · 단건 삭제 | 금지 | |
| `discord_discord_bulk_delete_messages` | 쓰기 · 일괄 삭제 | 금지 | |
| `discord_discord_edit_message` | 쓰기 · 본문 수정 | 금지 | |
| `discord_discord_edit_embed` | 쓰기 · 임베드 수정 | 금지 | |
| `discord_discord_send_embed` | 쓰기 · 임베드 전송 | 금지 | |
| `discord_discord_send_multiple_embeds` | 쓰기 · 임베드 여러 개 전송 | 금지 | |
| `discord_discord_reply_message` | 쓰기 · 답글 전송 | 금지 | |
| `discord_discord_forward_message` | 쓰기 · 전달 | 금지 | |
| `discord_discord_crosspost_message` | 쓰기 · 다른 채널에 게시 | 금지 | |
| `discord_discord_pin_message` | 쓰기 · 메시지 고정 | 금지 | |
| `discord_discord_remove_reactions` | 쓰기 · 반응 제거 | 금지 | |
| `discord_discord_create_thread` | 쓰기 · 스레드 생성 | 금지 | |
| `discord_discord_add_thread_member` | 쓰기 · 스레드 멤버 추가 | 금지 | |
| `discord_discord_remove_thread_member` | 쓰기 · 스레드 멤버 제거 | 금지 | |

- **상세 설계**　[권한 코드](tool_policy.py)의 `allowed_tools`로 허용 목록을 먼저 적용한다. `HumanInTheLoopMiddleware`의 `interrupt_on`에는 할 일 변경 3개와 메시지 전송 1개를 등록한다. 전송할 때는 `when`에서 채널 ID를 비교한다.
- **에이전트 추천과 근거**　승인 규칙에는 서버 이름까지 포함한다. [실제 도구를 호출하지 않은 승인 테스트](outputs/test_tool_policy.txt)에서 `add_todo`로 규칙을 등록하면 실제 호출 이름인 `assistant_add_todo`와 일치하지 않아 승인 대기가 발생하지 않았다.
- **내 의견**　새 할 일을 추가할 때도 날짜와 내용을 먼저 확인하고 싶다. 공지는 채널을 잘못 고르면 다른 사람이 바로 볼 수 있으므로 자동 전송 범위를 좁혀야 한다.
- **최종 결정과 이유**　할 일 변경은 매번 확인하고, 지정된 알림 채널만 자동 전송한다. 답글·전달·임베드로도 글을 게시할 수 있어 이 경로들은 모두 막았다. [그래프 테스트](outputs/test_graph.txt)에서도 공부 채널 전송을 거절한 뒤 메시지 ID와 순서가 유지됐다.

### 4단계 그래프

#### 최종 선택한 그래프 구조도

[컴파일한 그래프 그림](outputs/graph.svg) · [Mermaid 원본](outputs/graph.mmd)

`START → classify → 유형별 노드 하나 → END` 순으로 실행한다. `classify`에서 Jev의 `Choice`가 현재 요청과 직전 유형을 보고 다음 노드를 고른다.

| 선택지 | 고르는 기준 | 노드에서 하는 일 |
|---|---|---|
| 할 일 | 개인 일정, 공휴일, 남은 날에 관한 요청 | `calendar`가 비서 도구 6개로 조회와 변경을 처리한다. |
| 디스코드 | 채널 읽기·요약·전송이 포함된 요청 | `discord`가 대상 채널을 확인한다. 요약할 때는 글을 읽고 반응을 단 뒤 도구 없이 요약한다. 알림을 보낼 때는 일정 조회 도구와 전송 도구를 사용한다. |
| 일반 대화 | 인사나 도구가 필요 없는 질문 | `chat`이 도구 없이 답한다. |

- **상세 설계**　[StateGraph](assistant_graph.py)의 `State`는 `TypedDict`로 정의했다. `messages`에는 `add_messages`로 대화를 누적하고 `route`에는 최근 분류를 저장한다. 각 경로에서 `create_agent`가 Solar로 답하고, `AsyncSqliteSaver`가 대화별 진행 상태를 `checkpoint.db`에 저장한다.
- **에이전트 추천과 근거**　최종 동작이 채널 전송이면 디스코드 경로를 고른다. [Jev 분류 결과](outputs/test_choice.txt)에서 “오늘 할 일 추천해서 알림 채널에 보내 줘”는 디스코드 0.97, 할 일 0.03이었다. 할 일 추가, 채널 요약, 인사까지 네 요청 모두 예상한 경로로 분류됐다.
- **내 의견**　추천을 알림 채널에 올릴 때는 할 일 목록을 읽을 수 있으면 된다. 그 과정에서 일정을 바꾸거나 지울 권한까지 줄 이유는 없다.
- **최종 결정과 이유**　세 경로로 나눠 필요한 도구만 넘기고, 승인 대기 중에는 같은 `thread_id`에서 `Command(resume=...)`으로 이어 간다. [체크포인트 기록](outputs/test_graph.txt)에서 할 일 추가는 `calendar`, 공부 채널 전송은 `discord`에서 멈췄다. 할 일은 승인 전 0건에서 승인 후 1건으로 늘었다.

### 5단계 대화 화면

- **상세 설계**　[Streamlit 화면](streamlit_app.py)은 `st.session_state`에 대화 번호, 표시할 메시지, 승인 대기 목록을 둔다. [ChatSession](chat_session.py)은 세션마다 별도 스레드에서 비동기 이벤트 루프를 유지해 화면이 다시 그려져도 같은 그래프와 MCP 연결을 사용한다.
- **에이전트 추천과 근거**　실행 직전에 도구 이름과 인자를 보여 주고 승인 또는 거절을 받는다. [승인 화면](outputs/approval.png)에서 “내일”이 실제로 어느 날짜로 해석됐는지, 등록할 내용이 맞는지 실행 전에 확인할 수 있다.
- **내 의견**　“방금 추가한 할 일 지워 줘”라고 이어 말할 수 있어야 하지만, 새 대화를 시작하면 이전 대화의 대상을 잘못 가져오지 않아야 한다.
- **최종 결정과 이유**　처리 중에는 중복 입력을 막고, 결정한 뒤 같은 대화에서 결과를 보여 준다. ‘새 대화’는 새 `thread_id`를 발급하고 화면 기록을 비운다. [화면 테스트](outputs/test_streamlit.txt)에서 삭제 거절 후 1번 할 일이 남았고, 새 대화에서는 대화 번호가 바뀌고 대화 기록이 비었다. [알림 수신](outputs/discord_alert.png)과 [공부 채널 요약](outputs/summary.png)도 확인했다.

### 심화 1 유튜브와 이미지

- **상세 설계**　[media 서버](media_server.py)를 추가했다. [확장 그래프](outputs/advanced.mmd)에서 영상 요청은 `research`, 배너 요청은 `image`로 보낸다. 두 경로 모두 `publish`에서 전송 요청과 대상 채널을 확인한다.
- **에이전트 추천과 근거**　검색·생성 결과를 먼저 저장한 뒤 전송을 별도로 확인한다. 전송을 거절해도 같은 이미지를 다시 만들 필요가 없다.
- **내 의견**　영상은 바로 찾아보고 싶다. 이미지 생성은 계정 사용량이 발생하므로 요청문을 먼저 확인할 수 있어야 한다.
- **최종 결정과 이유**　생성 전에 한 번, 공부 채널에 게시하기 전에 한 번 더 확인한다. [영상 3개](outputs/test_video.txt)와 [이미지 생성](outputs/test_media.txt)을 검증했다.

| 도구 | 입력 | 결과 | 인증 |
|---|---|---|---|
| `media_search_videos` | 검색어 `query`, 개수 `count` 기본 3 | 영상 제목·채널·게시일·링크 | `YOUTUBE_API_KEY` |
| `media_generate_image` | 설명 `prompt`, 파일명 `filename` | outputs 폴더에 저장한 PNG 이름 | Codex CLI 로그인 |

### 심화에서 한 것

#### 2. 매일 오전 9시 알림

[daily_alert.py](daily_alert.py)는 모델 없이 오늘 일정과 이번 달 공휴일을 조회한다. 연습 서버와 알림 채널 ID를 확인한 뒤 전송하고 최근 메시지에서 [수신 내용](outputs/test_daily.txt)을 대조했다. Windows에 `SeSAC-Day12-Discord-0900`을 등록했다. 첫 예정 시각은 2026년 12월 22일 오전 9시다. 컴퓨터가 켜져 있고 해당 계정으로 로그인되어 있어야 한다.

```powershell
uv run python daily_alert.py          # 미리 보기
uv run python daily_alert.py --send   # 즉시 한 번 전송
./register_daily.ps1                  # 처음 등록할 때만 실행
Get-ScheduledTaskInfo -TaskName SeSAC-Day12-Discord-0900
Disable-ScheduledTask -TaskName SeSAC-Day12-Discord-0900  # 예약 중지
```

#### 3. 이미지 첨부

[PaSympa 2.7.1 첨부 코드](https://unpkg.com/@pasympa/discord-mcp@2.7.1/dist/attachments.js)에서 `attachments`는 최대 10개이며 각 항목에 `filename`과 Base64 문자열 `data`가 필요하다. 합계 한도는 1,398,100자다. PNG 원본은 보존하고 게시할 때 JPEG로 변환했다. 봇에 파일 첨부 권한이 필요하다.

“스터디 공지 배너 이미지를 만들어 줘”를 승인하고 “방금 만든 이미지를 공부 채널에 첨부해 줘”로 이어 간다. [실제 첨부 확인](outputs/test_banner.txt)에서 `study-banner.jpg`를 확인했다.

![스터디 공지 배너](outputs/study-banner.png)

#### 4. Codex와 앱의 승인 비교

[공식 MCP 안내](https://developers.openai.com/codex/mcp/)와 [설정 문서](https://developers.openai.com/codex/config-reference/)에 따라 [설정 예시](codex_mcp.toml)에 조회 도구 2개와 전송 도구만 지정했다. `uv run python install_codex.py`로 사용자 설정에 등록한 뒤 `codex mcp get sesac_discord`로 확인한다. [실행 스크립트](codex_discord.py)가 토큰을 프로세스 환경에 전달한다. 설정 파일이나 명령줄에 토큰을 저장하지 않는다.

앱은 지정된 알림 채널에 바로 전송하고 다른 채널에서는 승인 여부를 묻는다. Codex는 `discord_send_message`에만 `approval_mode = "prompt"`를 지정했다. 같은 알림 채널에서도 전송할 때마다 확인하도록 설정했다. [연결 테스트](outputs/test_codex.txt)에서 채널 목록을 조회했고, 사용자 설정에서도 `sesac_discord`의 허용 목록이 채널 목록·메시지 읽기·메시지 전송 세 도구와 일치함을 확인했다.

##### VS Code의 일회성 승인과 거절 검증

VS Code의 Codex에서 연습 서버 `#알림` 채널로 서로 다른 문구를 한 번씩 보내도록 요청했다. 첫 요청에서 **Allow once**를 선택했고, 두 번째 요청에서 승인 창이 다시 떠 **Deny**를 선택했다. 두 요청이 끝난 뒤 `discord_read_messages`로 같은 채널을 조회해 본문이 테스트 문구와 일치하는 메시지를 집계했다.

| 선택 | 테스트 문구 | 실행 전 | 실행 후 | 결과 |
|---|---|---:|---:|---|
| Allow once | `DAY12-VSC-ALLOW-0421` | 0건 | 1건 | 한 번만 수신 |
| Deny | `DAY12-VSC-DENY-0421` | 0건 | 0건 | 수신 없음 |

2026년 12월 21일 18시 30분에 3건이던 채널 메시지는 18시 40분에 4건이었다. 새로 도착한 글은 18시 38분 42초에 수신한 승인 문구 한 건이었다(한국 시간). **일회성 승인은 다음 요청에 적용되지 않았고, 거절한 문구는 채널에 게시되지 않았다.**

#### 테스트 재실행

[Streamlit 테스트](outputs/test_advanced_ui.txt)에서는 두 대표 요청의 승인 화면에서 거절을 눌렀다. 실제 생성 및 게시 승인은 별도의 MCP·그래프 테스트에서 각각 한 번씩 실행했다.

```powershell
uv run python tests/test_tool_policy.py
uv run python tests/test_media.py     # --generate를 붙이면 한 장 생성
uv run python tests/test_advanced.py  # --post를 붙이면 공부 채널에 실제 게시
uv run python tests/test_advanced_ui.py
uv run python tests/test_codex.py
```
