/* ============================================================
   내용 파일 — 이 사이트의 글은 전부 여기에 쓴다. (index.html은 엔진이라 손대지 않는다)
   페이지 추가: 맨 아래에 PAGES.push({ ... }) 블록을 하나 더 붙인다.
   형식: notes-dashboard-html 스킬의 references/components.md
   체크리스트는 번호로 저장되므로 항목 순서를 바꾸지 말고 끝에 추가한다.
   ============================================================ */

window.SITE = {
  title: "자율 도킹 로봇",
  subtitle: "ROS 2 기반 모방학습 데이터 루프를 이용한 자율 도킹 로봇",
  key: "notes-zmuix1",          // 브라우저 저장소 이름 (체크·테마). 사이트마다 달라야 한다
  crumb: "임베디드컴퓨팅 · 2026-2",
  intro: "Isaac Sim에서 배운 라이다 도킹 정책을 실제 로봇으로 옮기고 사람 개입 데이터로 다시 학습시켜, 손으로 만든 도킹 방식과 비교해 <b>어지러운 환경에서 누가 더 정확히 충전대에 붙는지</b> 검증한다.",
  kpis: [
    { v: "약 5주", label: "마감 12월 중순까지 (11/11 기준)" },
    { v: "312,881원", label: "예상 전체 비용 (A+B+C)", hl: true },
    { v: "35종", label: "디바이스마트 장바구니 (결제 전)" },
    { v: "52개", label: "주차별 작업 (일정 초안)" },
  ],
  home: `<div class="rule"><span class="label">지금 정할 것</span>
<b>1.</b> Pi를 빌려준 분께 <b>저장장치 종류</b>(microSD 또는 NVMe)와 <b>쿨러를 달아도 되는지</b> 묻기. 답에 따라 microSD 21,340원, 쿨러 7,700원을 뺄 수 있다.<br>
<b>2.</b> 디바이스마트 장바구니를 <b>A 묶음만 남기기</b>. 지금은 35종 303,061원 그대로 두었다.<br>
<b>3.</b> 장바구니는 처음 담은 날(11/9)에서 일주일 뒤 <b>11/16 전후에 자동 삭제</b>된다. 그 전에 주문.<br>
<b>4.</b> <a href="#p/plan">주차별 일정</a>은 초안이다. 맞는지 보고 고칠 곳을 정한다.</div>`,
};

window.PAGES = window.PAGES || [];

/* ============================================================ 프로젝트 */
PAGES.push({
  id: "overview",
  group: "프로젝트",
  icon: "🎯",
  title: "ROS 2 기반 모방학습 데이터 루프를 이용한 자율 도킹 로봇",
  tagline: "목표는 속도가 아니라 <b>어지러운 환경에서도 정확히 붙는가</b>, 그리고 그렇게 만드는 데 <b>사람 시간이 얼마나 드는가</b>다.",
  meta: "확정 2026-11 · 진로 목표: 로보틱스 내부 소프트웨어",
  updated: "2026-11-11",
  intro: `<div class="rule"><span class="label">한 문장</span>
Isaac Sim에서 배운 라이다 도킹 정책을 실제 로봇으로 옮기고 사람 개입 데이터로 다시 학습시켜, 손으로 만든 도킹 방식과 비교해 어지러운 환경에서 누가 더 정확히 충전대에 붙는지 검증하는 프로젝트.<br>
<span class="sm">짧게: "시뮬레이션에서 배우고 현실에서 고쳐 쓰는 라이다 도킹 로봇"</span></div>`,
  sections: [
    { h: "1. 핵심 질문", html: `
<p>규칙으로 다 적기 어려운 상황(어지러운 충전대 주변)을 데이터로 배워서 더 잘 붙게 만들 수 있는가, 그리고 그 데이터를 얼마나 적게 들여 만들 수 있는가?</p>
<div class="scroller"><table>
<thead><tr><th>방식</th><th>주차에 비유하면</th><th>잘하는 것</th><th>약한 것</th></tr></thead>
<tbody>
<tr><td><b>하드코딩</b></td><td>눈 감고 "후진 3초, 핸들 두 바퀴"</td><td>출발 위치가 매번 같을 때</td><td>위치가 조금만 달라도, 바퀴가 미끄러져도 빗나감</td></tr>
<tr><td><b>고전 방식</b> (V자 인식 + 퍼지)</td><td>주차선을 보고 규칙대로 맞추기</td><td>환경이 깔끔할 때. 정확하고 빠름</td><td>옆 상자를 V자로 착각, 일부가 가려지면 헷갈림</td></tr>
<tr><td><b>학습 방식</b></td><td>여러 주차장을 겪어 본 운전자</td><td>규칙으로 다 못 적는 상황</td><td>처음 보는 상황에서 틀릴 수 있어 사람의 교정 데이터가 필요</td></tr>
</tbody></table></div>
<p class="tip">👉 학습이 이기는지 겨루는 실험이 아니다. 어떤 환경에서 무엇이 강한지를 묻기 때문에 학습이 져도 결과가 남는다.</p>` },
    { h: "2. 키워드마다 맡는 일", html: `
<div class="scroller"><table>
<thead><tr><th>키워드</th><th>하는 일</th><th>빠지면</th></tr></thead>
<tbody>
<tr><td><b>ROS 2</b></td><td>Pi의 SLAM, Nav2, 정책 노드와 ESP32(micro-ROS)를 토픽으로 묶는 전체 구조</td><td>시스템이 묶이지 않음</td></tr>
<tr><td><b>SLAM</b></td><td>방 지도와 충전대 위치. 방 어디서든 충전대 앞까지 이동, 자동 반복 실험, 최종 오차 측정</td><td>출발 위치가 고정되고 오차를 잴 기준이 없음</td></tr>
<tr><td><b>Isaac Sim / Lab</b></td><td>장애물·마찰·지연·잡음을 무작위로 바꾼 환경 수백 개를 동시에 돌려 사전학습</td><td>사람이 수백 번 직접 시연해야 함</td></tr>
<tr><td><b>학습 기반 제어</b></td><td>마지막 1m 도킹 정책. 라이다 거리값 → 속도 명령</td><td>프로젝트의 핵심이 사라짐</td></tr>
</tbody></table></div>
<div class="why"><b>라이다를 쓰는 이유:</b> 충전대를 보는 눈(V자 모양), 지도와 맞춰 엔코더 오차 바로잡기, 자동 반복과 오차 측정, 도킹 중 장애물 정지. 2D 라이다는 시뮬레이터에서 거의 그대로 재현돼 옮기기 쉽다. 카메라는 그 차이가 커서 뺐다(시연 영상은 휴대폰).</div>` },
    { h: "3. 범위", html: `
<div class="cards">
<div class="card"><h5>반드시 (12월 중순 시연까지)</h5><p class="ex">과목 범위</p><p>로봇 조립, ESP32 펌웨어(FreeRTOS·PID·워치독·micro-ROS), 조이스틱 조종, SLAM 지도, Nav2 접근, V자 인식 + 퍼지 도킹 기준선, Isaac 사전학습 정책의 실제 측정, 개입 1회차, 깨끗함·어지러움 비교</p></div>
<div class="card"><h5>여유되면</h5><p class="ex">과목 안에서 추가</p><p>실제 시연만 학습한 정책(B), Nav2 도킹 기능 기준선, 가려짐 조건, 자동 반복 실험 완전 자동화</p></div>
<div class="card"><h5>방학</h5><p class="ex">포트폴리오 완성</p><p>개입 2회차 이상, 구석 배치, 충전대 모양 변경 적응, 실제 충전 회로, 로봇팔(SO-ARM101) 추가</p></div>
</div>` },
    { h: "4. 면접에서 쓸 말", html: `
<div class="ok"><span class="label">결과 문장 (숫자는 실제로 재서 채움)</span>
"손으로 만든 도킹 파이프라인은 깨끗한 환경에서 X%, 어지러운 환경에서 Y%였습니다. Isaac에서 배운 정책은 실제로 옮기자 Z%였고, 실제 개입 데이터 N분으로 W%까지 올렸습니다."</div>
<h4>"본인이 직접 만든 건?"</h4>
<p>1. ESP32 펌웨어: FreeRTOS 태스크, 엔코더, 모터 PID, 워치독, micro-ROS<br>
2. 아두이노 조이스틱 조종기와 개입 전환<br>
3. 라이다 V자 인식과 퍼지 도킹 제어기 (고전 기준선)<br>
4. 도킹 정책 모델과 학습 코드 (teacher-student, 무작위화)<br>
5. 데이터 파이프라인: 기록, 변환, 개입 구간 표시<br>
6. 자동 평가 도구: 접점 성공 판정, SLAM 오차 측정, 자동 반복, 결과 집계</p>` },
    { h: "5. 주제가 정해진 과정", html: `
<div class="scroller"><table>
<thead><tr><th>순서</th><th>주제</th><th>바꾼 이유</th></tr></thead>
<tbody>
<tr><td>1</td><td>감귤 하우스 자율 순찰 로봇 (스마트팜)</td><td>"또 스마트팜이야?" 하고 넘길 것 같음</td></tr>
<tr><td>2</td><td>고장에도 안전한 서빙 로봇</td><td>서빙 로봇도 식상함</td></tr>
<tr><td>3</td><td>자율 도킹 + 모방학습 (1차, 카메라·ArUco)</td><td>자체 점검에서 논리 문제 발견 (아래)</td></tr>
<tr><td>4</td><td>좁은 통로 통과 로봇</td><td>"그냥 되지 않을까?" 싶어 와닿지 않음. 제목은 3번이 더 좋음</td></tr>
<tr><td>5</td><td><b>자율 도킹 + 모방학습 (2차, 확정)</b></td><td>3번 제목을 살리고 문제를 고친 버전</td></tr>
</tbody></table></div>
<details class="told"><summary>3번(1차 도킹안)에서 찾은 문제 6가지</summary><div class="tbody">
<p>1. <b>결론이 뻔한 비교:</b> 인쇄한 ArUco 표식 + PID는 거의 만점이라 "학습은 왜 써요?"에 답이 없음<br>
2. <b>라이다가 따로 놂:</b> 도킹은 카메라, 라이다는 접근에만. 넣은 이유가 채용 키워드뿐<br>
3. <b>허술한 평가:</b> 같은 위치로 학습·시험, 회차당 20회는 부족(50% 근처 오차 약 ±20%p)<br>
4. <b>시간 부족:</b> 처음 해 보는 일이 너무 많음<br>
5. <b>도구 근거 약함:</b> ACT는 양팔 조작용이라 도킹엔 과함, 키보드 조종은 데이터 품질이 나쁨<br>
6. <b>설계 실수:</b> 카메라는 앞을 보는데 접점은 뒤</p></div></details>` },
    { h: "6. 확정 전에 고친 것", type: "steps", items: [
      { t: "teacher-student 구조", d: "<p>정답 위치를 아는 선생을 <b>라이다 거리값만 보는 학생</b>이 따라 배운다. 비교가 \"손으로 만든 인식 대 데이터로 배운 인식\"이 되어 고전 방식 흉내로 보이지 않는다.</p>" },
      { t: "Isaac의 역할을 분명히", d: "<p>2D 도킹만이면 간단한 시뮬레이터로도 된다. 그래서 Isaac은 <b>조건을 무작위로 바꾼 환경을 대량으로 돌리는 데</b> 쓴다.</p>" },
      { t: "SLAM으로 자동 반복 실험", d: "<p>도킹 후 스스로 빠져나와 Nav2로 시험 출발점까지 가서 다시 시도한다.</p>" },
      { t: "범위 3가지 결정", d: "<p>개입은 1회차까지 필수, 기준선은 직접 짠 V자 인식 + 퍼지 제어, 시험 조건은 깨끗함·어지러움 2개만 필수.</p>" },
    ]},
  ],
});

/* ============================================================ 진행 */
PAGES.push({
  id: "plan",
  group: "진행",
  icon: "📅",
  title: "주차별 일정",
  tagline: "부품을 기다리는 동안 <b>시뮬레이션을 먼저</b> 끝내고, 부품이 오면 조립 → 지도와 고전 도킹 → 학습 정책 순서로 간다.",
  meta: "초안 · 11/11 작성 · 사용자 확인 전",
  updated: "2026-11-11",
  intro: `<div class="warn"><span class="label">⚠️ 초안</span>
마감 주를 12/14~12/20로, 부품 입고를 약 1주로 가정했다. 주문이나 입고가 늦어지면 2주차부터 같이 밀린다. 그동안은 시뮬레이션과 학습 쪽 일을 앞당긴다.<br>
<b>Isaac 결정:</b> 1주차 안에 데스크탑에서 기본 장면이 원활히 돌지 않으면 Gazebo로 바꾼다. 학습 코드는 시뮬레이터와 분리해 둔다.</div>`,
  sections: [
    { h: "0주차 · 11/11–11/15 · 주문과 준비", html: `<p class="sm">완료 기준: 모든 부품 주문</p>`, type: "checklist", items: [
      "Pi를 빌려준 분께 저장장치 종류(microSD 또는 NVMe)와 쿨러를 달아도 되는지 묻기",
      { t: "디바이스마트 장바구니를 A 묶음만 남기기", n: "Claude에게 맡길 수 있음" },
      { t: "A 묶음 주문 (지원금)", n: "장바구니가 11/16 전후 자동 삭제되기 전에" },
      { t: "배터리팩과 충전기 주문 (C, 사비)", n: "입고가 약 1주라 가장 먼저" },
      "B 묶음 주문: 공구, 23A 건전지, 납흡입기, microSD, 리더기, 쿨러, 동테이프",
      "데스크탑에서 nvidia-smi로 그래픽 메모리 16GB 확인, Ubuntu 설치용 USB와 디스크 공간 준비",
      "교수님께 주제 변경 알리기 (10주차 과제부터 새 주제)",
    ]},
    { h: "1주차 · 11/16–11/22 · 부품 기다리며 시뮬레이션", html: `<p class="sm">완료 기준: 시뮬레이션에서 선생 정책이 도킹하고 자동 시연 데이터가 쌓인다</p>`, type: "checklist", items: [
      "데스크탑에 Ubuntu 24.04 듀얼부팅, ROS 2 Jazzy 설치",
      { t: "Isaac Sim 설치와 호환성 검사", n: "버벅이면 이번 주 안에 Gazebo로 전환 결정" },
      { t: "로봇 모델 파일(URDF) 작성", n: "치수는 프레임 사양으로 먼저, 조립 후 실측으로 고침" },
      { t: "시뮬레이션에 V자 충전대와 2D 라이다 배치", n: "실제 라이다 높이와 같게" },
      "선생 정책 작성: 정답 위치를 보고 도킹하는 자동 시연자",
      { t: "무작위 출발점에서 자동 시연 데이터 생성", n: "시뮬레이터와 분리된 공통 형식으로 저장" },
      { t: "아두이노 우노와 조이스틱으로 조종기 만들기", n: "12/12 변경: 발표가 12/14(월)로 정정되어 키보드(teleop_twist_keyboard)로 대신함" },
      { t: "microSD에 Ubuntu Server 24.04 굽기", n: "Pi Imager에서 Wi-Fi, 사용자, SSH 미리 설정. 12/10 굽기 완료(데스크탑). 12/11 결정: 첫 접속은 랜선으로 Pi를 집 공유기에 연결해 데스크탑에서 SSH(데스크탑은 Wi-Fi 없음). 12/12 변경: 랜선 대신 집 Wi-Fi로 다시 구워 접속, 04:33 SSH 성공" },
      { t: "공구가 오면 납땜 연습", n: "남는 점퍼선 → TB6612와 GY-521 핀헤더" },
    ]},
    { h: "2주차 · 11/23–11/29 · 조립과 ESP32 펌웨어", html: `<p class="sm">완료 기준: 조이스틱으로 부드럽게 주행하고, cmd_vel이 끊기면 멈춘다(초안 코드 기준 0.25초 안 정지 시작·0.5초 안 멈춤). USB를 뽑는 건 ESP32 전원이 꺼지는 것이라 워치독 시험이 아니다(12/9 수정)</p>`, type: "checklist", items: [
      { t: "충전기 플러그 극성 확인 후 DC 암잭 연결, 첫 충전", n: "멀티미터로 확인, 스위치 끈 상태. 12/10: 가운데 +(12.59V), 암잭 연결 완료, 첫 충전은 아직(배터리 10.8V). 전원 배선 0~7단계 측정 통과(README 4-4)" },
      "전원 배선: 스위치, 퓨즈, 레버 커넥터로 두 갈래 분배",
      "XL4016 출력을 멀티미터로 6.0V에 맞춘 뒤 TB6612 VM에 연결",
      "DFR0884 출력이 5.1V 근처인지 확인한 뒤 Pi에 연결",
      "모터 케이블 한쪽을 잘라 점퍼선 납땜 12곳, 열수축 튜브로 마감",
      { t: "차체 2층 조립, 라이다와 Pi 배치", n: "라이다 시야를 가리는 게 없는지 확인" },
      "쉴드 V 점퍼를 3.3V로, 엔코더 신호가 3.3V를 넘지 않는지 확인 후 배선",
      "ESP32 엔코더 인터럽트, 바퀴 10바퀴 돌려 분해능 측정",
      "ESP32 100Hz 모터 PID (FreeRTOS 태스크)",
      "통신 워치독 0.2초와 하드웨어 워치독",
      "micro-ROS: /cmd_vel 구독, /odom과 /imu 발행, Pi 에이전트 연결",
      "조이스틱으로 실제 로봇 주행",
      { t: "병행: 시뮬레이션에서 학생 정책 학습", n: "장애물, 마찰, 지연, 라이다 잡음 무작위화" },
    ]},
    { h: "3주차 · 11/30–12/6 · 지도, 접근, 고전 도킹", html: `<p class="sm">완료 기준: 고전 방식이 깨끗한 조건에서 도킹하고, 접점이 성공을 자동 기록한다</p>`, type: "checklist", items: [
      { t: "Pi: ROS 2 Jazzy, rplidar_ros C1 실행, /scan 확인", n: "Jazzy 배포판에 C1 실행 파일이 없으면 소스 빌드" },
      { t: "config.txt에 usb_max_current_enable=1", n: "모터가 도는 상태에서 Pi 입력 4.9V 이상 확인" },
      { t: "하드웨어 반복 정밀도 측정", n: "같은 명령 10번 반복 시 도착 위치 차이" },
      "SLAM 지도 작성과 저장, 충전대 위치 등록",
      "Nav2로 충전대 앞 1m까지 접근",
      { t: "충전대 만들기", n: "12/12 확정: 잘린 V자(접점판 0.08m, 날개 0.20m, 전체 120°, 높이 0.20m), 접점판에 동테이프 한 줄을 약 8바퀴 감음(12/13 밤 바꿈). 로봇 접점은 범퍼 가운데 약 4cm 튀어나온 폼 조각" },
      "로봇 앞쪽 동테이프 접점을 ESP32 입력에 연결, 성공 신호 발행",
      { t: "V자 인식 노드", n: "등록한 충전대 근처에서만 탐색" },
      "퍼지 도킹 제어기, 깨끗한 조건에서 시험",
      { t: "병행: 학생 정책 시뮬레이션 성능 확인, Pi 5 추론 속도 측정", n: "1초 10회 이상 목표" },
    ]},
    { h: "4주차 · 12/7–12/13 · 학습 정책과 개입 1회차", html: `<p class="sm">완료 기준: 고전, 시뮬레이션만, 개입 1회차 세 방식의 두 조건 결과표</p>`, type: "checklist", items: [
      { t: "시험용 배치 5개 고정", n: "바닥에 테이프 표시, 사진 기록, 학습용 배치와 분리" },
      "고전 방식 측정: 깨끗함, 어지러움 각 30회 이상",
      "정책 A(시뮬레이션만)를 Pi에 올려 같은 조건 각 30회 이상 측정",
      { t: "학습용 배치에서 개입 데이터 수집", n: "조종한 시간을 초 단위로 기록" },
      "개입 데이터를 더해 미세조정, 정책 C 1회차",
      "정책 C 측정: 각 조건 30회 이상",
      { t: "여유되면: 도킹 후 Nav2로 시험 출발점까지 자동 복귀", n: "여유" },
    ]},
    { h: "5주차 · 12/14– · 정리와 시연 (마감 주)", html: `<p class="sm">완료 기준: 시연 영상과 결과 자료 제출</p>`, type: "checklist", items: [
      "결과표: 성공률(오차 범위), 최종 오차, 도킹 시간",
      "사람 시간 대비 성공률 그래프, 실패 원인 분류",
      "시연 영상 촬영 (휴대폰)",
      "발표 자료와 보고서",
      "포트폴리오 문장의 X, Y, Z, W 숫자 채우기",
      { t: "여유되면: 실제 시연만 학습(B), 가려짐 조건", n: "여유" },
    ]},
  ],
});

PAGES.push({
  id: "buy",
  group: "진행",
  icon: "🛒",
  title: "구매 체크리스트",
  tagline: "지원금 20만 원은 <b>디바이스마트 장바구니(A)</b>, 공구·소모품은 <b>다른 곳(B)</b>, 배터리는 <b>사비(C)</b>로 나눈다.",
  meta: "가격은 디바이스마트 VAT 포함 기준 · 2026-11-11",
  updated: "2026-11-11",
  intro: `<div class="warn"><span class="label">⚠️ 최신 배분 (11/12 서류, 11/15 장바구니)</span>
배분이 아래 체크리스트(11/11 초안)에서 바뀌었다. 최신 기준은 README 5장 "최종 배분"이다.<br>
<b>내 서류(지원금)</b>는 25종 196,031원(+제주 3,000)이다.<br>
<b>친구 서류 추가본</b>은 19종 92,455원이다(공구, microSD, 쿨러, 동테이프, 레벨 컨버터 포함, 친구 계정으로 주문).<br>
<b>사비</b>는 배터리팩, 충전기 옵션, 폼 양면테이프다.<br>
11/15 디바이스마트 장바구니: 지원금 25종 + 사비 3종 = <b>28행, 결제 예정 248,721원</b>. <b>"선택상품 주문하기"로 나눠 결제.</b></div>`,
  sections: [
    { h: "1. 예산 배치 (11/12 최종)", type: "kpis", items: [
      { v: "199,031원", label: "내 서류 · 지원금 20만 원 (25종)", hl: true },
      { v: "98,455원", label: "친구 서류 추가본 · 한도 10만 원 (19종)" },
      { v: "55,990원", label: "사비 (배터리, 충전기, 배송, 양면테이프)" },
      { v: "353,476원", label: "전체 (친구 원래 품목 포함)" },
    ]},
    { h: "11/12 바뀐 점", html: `<p class="sm">아래 A·B·C 체크리스트는 11/11 계획이다(체크 순서가 밀리지 않도록 그대로 둠). 최종으로는 <b>폼 양면테이프</b>를 내 서류에서 빼서 사비로, <b>23A 건전지·SD 리더기·리드 커터</b>를 내 서류로 옮겼고, 나머지 B는 친구 서류에 넣었다. <b>레벨 컨버터</b>(YwRobot 4ch, 1,760원)를 친구 서류에 새로 추가했다. 동테이프는 5,060원으로 올랐다. 서류는 <code>submit/</code> 폴더.</p>` },
    { h: "2. A · 디바이스마트 장바구니", html: `<p class="sm">로봇 본체와 디바이스마트에서 구하기 쉬운 배선 부품. 소계 195,371원 + 제주 추가 운임 3,000원 = <b>198,371원</b>. 66,000원 이상이라 기본 배송비 무료. 여유가 1,629원뿐이라 가격이 오르면 양면테이프를 B로 옮긴다.</p>`, type: "checklist", items: [
      { t: "RPLIDAR C1 라이다 ×1", n: "99,000원 · 지도, 위치, 충전대 인식" },
      { t: "홀 엔코더 TT 모터 SFB-049 ×2", n: "19,800원 · 해외, 반품 불가" },
      { t: "2WD 주행로봇 프레임 세트 SZH-EK055 ×2", n: "13,200원 · 2층 차체" },
      { t: "XL4016E1 강압 모듈 ×1", n: "2,640원 · 모터용 6.0V" },
      { t: "TB6612FNG 모터 드라이버 ×1", n: "4,620원 · 핀헤더 납땜" },
      { t: "ESP32 DevKitC WROOM-32D V4 (CP2102) ×1", n: "9,900원 · 핀헤더 납땜 출고" },
      { t: "ESP32 터미널 쉴드 CMODULE-47 ×1", n: "4,400원 · V 점퍼는 3.3V로" },
      { t: "MPU-6050 6축 센서 GY-521 ×1", n: "4,950원" },
      { t: "USB-A to 마이크로 5핀 0.3m (NX15) ×1", n: "660원 · Pi와 ESP32, 데이터 지원" },
      { t: "DFRobot 5V 3A USB 강압 모듈 DFR0884 ×1", n: "15,290원 · Pi 전원, 해외, 반품 불가" },
      { t: "USB-A to C 케이블 0.5m 3A ×1", n: "1,210원 · DFR0884에서 Pi로" },
      { t: "터미널블럭 to DC 암잭 ×1", n: "550원 · 충전구" },
      { t: "로커 스위치 KCD1-101A ×1", n: "330원" },
      { t: "퓨즈 홀더 FH-201 ×1", n: "726원 · 전선 인출형" },
      { t: "퓨즈 5x20 5A ×2", n: "242원 · 1개 예비" },
      { t: "레버 커넥터 PCT-414 ×6", n: "1,518원 · 전원 분배" },
      { t: "187 리드와이어 전선 적색 ×10", n: "2,750원 · 최소 주문 10개" },
      { t: "187 리드와이어 전선 흑색 ×10", n: "2,750원 · 최소 주문 10개" },
      { t: "M3×30 스탠드오프 키트 FIT0184 ×1", n: "5,720원 · 반품 불가" },
      { t: "F-F 점퍼 40P 20cm (CH254) ×1", n: "935원" },
      { t: "열수축튜브 3파이 50cm ×1", n: "220원" },
      { t: "나일론 케이블타이 세트 FIT0343 ×1", n: "1,430원 · 해외, 반품 불가" },
      { t: "폼 양면테이프 DF181D ×1", n: "2,530원 · 예산 넘으면 B로" },
    ]},
    { h: "3. B · 다른 곳", html: `<p class="sm">어느 쇼핑몰에서나 사기 쉬운 공구와 소모품. 가격은 디바이스마트 기준이라 다른 곳에서는 다를 수 있고 배송비가 붙을 수 있다. 합계 <b>61,050원</b>. microSD와 쿨러가 둘 다 빠지면 약 3만 2천 원.</p>`, type: "checklist", items: [
      { t: "인두기 ZD-70RA", n: "5,500원" },
      { t: "인두기 거치대 (스펀지 포함)", n: "1,980원" },
      { t: "실납 0.8mm", n: "2,420원" },
      { t: "납흡입기 T-DP185-G", n: "2,750원 · 새로 추가 (솔더윅 HAKKO 4,200원도 가능)" },
      { t: "디지털 멀티미터 SMG M300", n: "8,800원 · 전압 확인, 빌린 Pi 보호" },
      { t: "23A 12V 건전지", n: "770원 · 새로 추가, 필수 (M300에 미포함)" },
      { t: "와이어 스트리퍼 IWISS 보급형", n: "2,750원 · 굵은 전원선용" },
      { t: "리드 커터", n: "1,650원" },
      { t: "microSD 64GB PATRIOT EP A1", n: "21,340원 · 보류 가능 (저장장치 답 듣고)" },
      { t: "microSD 카드 리더기", n: "770원" },
      { t: "Pi 5 정품 액티브 쿨러", n: "7,700원 · 보류 가능 (쿨러 답 듣고)" },
      { t: "전도성 동테이프 5mm×30m", n: "4,620원 · 도킹 접점" },
    ]},
    { h: "4. C · 사비", html: `<p class="sm">배터리는 판매처가 따로 발송해서 따로 주문해도 손해가 없다. 디바이스마트에서 배터리팩 상품만 따로 주문하고 충전기 옵션을 같이 고른다. 합계 <b>53,460원</b>. 지원금 규정상 공구 구매가 안 되면 B와 C를 통째로 바꿀 수 있다.</p>`, type: "checklist", items: [
      { t: "리튬이온 배터리팩 3S 10.8V 2500mAh (DMBP-LP25-3S1P-B8, 기본형)", n: "33,660원 · BMS 연속 8A, 주문제작, 반품 불가" },
      { t: "충전기 옵션 12.6V 1.5A", n: "13,200원 · 극성은 받은 뒤 멀티미터로 확인" },
      { t: "배송비 확인 (배터리 3,300원 + 제주 3,300원)", n: "6,600원" },
    ]},
    { h: "5. 주문 전에 알아둘 것", html: `
<div class="scroller"><table>
<thead><tr><th>항목</th><th>내용</th></tr></thead>
<tbody>
<tr><td><b>반품 불가</b></td><td>엔코더 모터, DFR0884, 스탠드오프 FIT0184, 케이블타이 FIT0343(해외), 배터리팩(주문제작)</td></tr>
<tr><td><b>입고</b></td><td>배터리 약 1주, 해외 상품 약 1주, 국내 재고 1~2일. 전부 모이는 데 1~2주</td></tr>
<tr><td><b>배송비</b></td><td>디바이스마트 VAT 포함 66,000원 이상 무료, 제주 추가 3,000원. 배터리는 별도 3,300원 + 제주 3,300원</td></tr>
<tr><td><b>자동 삭제</b></td><td>장바구니는 담은 지 일주일 뒤 삭제 (첫 담은 날 11/9)</td></tr>
<tr><td><b>빌려준 분께</b></td><td>저장장치가 microSD인지 NVMe인지, 쿨러를 달아도 되는지 (정품 쿨러는 열전도 패드 자국이 남을 수 있음)</td></tr>
</tbody></table></div>` },
    { h: "6. 상품 페이지", html: `
<details class="told"><summary>디바이스마트 상품 링크 (번호를 확인한 것만)</summary><div class="tbody">
<p><a href="https://www.devicemart.co.kr/goods/view?no=15274068" target="_blank" rel="noopener">RPLIDAR C1</a> ·
<a href="https://www.devicemart.co.kr/goods/view?no=15475247" target="_blank" rel="noopener">엔코더 모터 SFB-049</a> ·
<a href="https://www.devicemart.co.kr/goods/view?no=1280227" target="_blank" rel="noopener">2WD 프레임</a> ·
<a href="https://www.devicemart.co.kr/goods/view?no=1327604" target="_blank" rel="noopener">TB6612</a> ·
<a href="https://www.devicemart.co.kr/goods/view?no=15313999" target="_blank" rel="noopener">ESP32</a> ·
<a href="https://www.devicemart.co.kr/goods/view?no=15315957" target="_blank" rel="noopener">터미널 쉴드</a> ·
<a href="https://www.devicemart.co.kr/goods/view?no=14053780" target="_blank" rel="noopener">DFR0884</a> ·
<a href="https://www.devicemart.co.kr/goods/view?no=1356020" target="_blank" rel="noopener">USB-A to C 0.5m</a> ·
<a href="https://www.devicemart.co.kr/goods/view?no=14617512" target="_blank" rel="noopener">스탠드오프 FIT0184</a> ·
<a href="https://www.devicemart.co.kr/goods/view?no=14612912" target="_blank" rel="noopener">동테이프</a> ·
<a href="https://www.devicemart.co.kr/goods/view?no=15680830" target="_blank" rel="noopener">microSD 64GB</a> ·
<a href="https://www.devicemart.co.kr/goods/view?no=10827089" target="_blank" rel="noopener">배터리팩</a></p>
<p class="sm">나머지는 디바이스마트에서 모델명(예: PCT-414, KCD1-101A, FH-201)으로 검색한다.</p></div></details>` },
  ],
});

PAGES.push({
  id: "tools",
  group: "진행",
  icon: "🔧",
  title: "공구와 안전 순서",
  tagline: "빌린 Pi를 지키는 핵심은 <b>꽂기 전에 멀티미터로 전압부터 재는 것</b>이다.",
  updated: "2026-11-11",
  sections: [
    { h: "1. 조립 전후 안전 순서", type: "steps", items: [
      { t: "충전기 극성 확인", d: "<p>판매처가 극성을 답하지 않았다. 플러그 가운데 핀 극성을 멀티미터로 재고 DC 암잭에 맞춰 연결한다.</p>" },
      { t: "XL4016을 6.0V로", d: "<p>트리머 나사로 출력을 6.0V에 맞춘 뒤 TB6612에 연결한다.</p>" },
      { t: "DFR0884 출력 확인", d: "<p>5.1V 고정이지만 Pi에 꽂기 전에 한 번 잰다.</p>" },
      { t: "쉴드 V 점퍼 3.3V", d: "<p>5V면 센서 신호가 5V로 들어가 ESP32가 손상될 수 있다.</p>" },
      { t: "엔코더 신호 3.3V 이하 확인", d: "<p>엔코더 전원을 ESP32 3.3V에서 받으면 신호도 3.3V를 넘지 않는다.</p>" },
      { t: "부하 상태에서 Pi 전압", d: "<p>모터가 도는 상태에서 Pi 입력이 4.9V 이상인지 확인한다. 12/13 배터리로 재니 4.81~4.85V로 조금 모자랐지만, 새 전압 경고가 없어 그대로 쓰기로 했다.</p>" },
      { t: "스위치 끄고 작업", d: "<p>배선을 바꿀 때와 충전할 때는 스위치를 끈다.</p>" },
    ]},
    { h: "2. 공구 점검", html: `
<div class="scroller"><table>
<thead><tr><th>상태</th><th>공구</th></tr></thead>
<tbody>
<tr><td><span class="pill green">있음</span></td><td>인두기, 스탠드(스펀지 포함), 실납, 멀티미터, 와이어 스트리퍼, 커터, SD 카드 리더기 (구매 목록), 샤오미 미지아 정밀 드라이버 (보유)</td></tr>
<tr><td><span class="pill red">필수 추가</span></td><td>23A 12V 건전지: 멀티미터 상품 페이지에 "건전지 미포함". 편의점에서 잘 안 판다</td></tr>
<tr><td><span class="pill orange">권장 추가</span></td><td>납흡입기: 잘못 붙인 납을 빨아들여 다시 할 수 있게 한다</td></tr>
<tr><td><span class="pill blue">집에 있는 것</span></td><td>라이터(열수축 튜브), 커터칼, 자, 마스킹테이프, 상자나 폼보드(충전대, 장애물)</td></tr>
<tr><td><span class="pill">선택</span></td><td>플럭스, 헬핑핸드</td></tr>
</tbody></table></div>` },
    { h: "3. 알아둘 점", html: `
<div class="why">멀티미터 M300은 전류를 <b>200mA까지만</b> 잰다. 이 프로젝트에 필요한 전압과 연결 확인에는 충분하다.</div>
<div class="why">와이어 스트리퍼는 굵은 전원선용이다. 상품 페이지에 AWG 범위 표기가 없다. 점퍼선이나 모터 케이블(26~28AWG)은 커터로 살살 벗기는 연습이 필요하다.</div>
<div class="why">샤오미 드라이버 세트에 <b>PH1 또는 PH2 십자 비트</b>(M3 나사)와 작은 일자 비트(트리머, 단자)가 있는지 확인한다. 정밀 비트는 세게 돌리면 망가진다.</div>` },
    { h: "4. 납땜할 곳", html: `
<div class="scroller"><table>
<thead><tr><th>연결 방법</th><th>어디에</th></tr></thead>
<tbody>
<tr><td><b>납땜</b></td><td>TB6612·GY-521 핀헤더, 모터 케이블 12곳, TB6612 전원선(VM, GND에 굵은 전선), 도킹 접점 동테이프</td></tr>
<tr><td><b>레버 커넥터</b></td><td>배터리, 퓨즈(전선 인출형), 강압 모듈 입력 사이 전원선</td></tr>
<tr><td><b>나사 단자</b></td><td>XL4016 입력과 출력</td></tr>
<tr><td><b>끼우는 단자</b></td><td>로커 스위치 (187 전선 끝 단자)</td></tr>
<tr><td><b>점퍼선</b></td><td>ESP32 쉴드와 각 모듈 사이 신호선</td></tr>
<tr><td><b>USB</b></td><td>Pi와 라이다, Pi와 ESP32, DFR0884와 Pi</td></tr>
</tbody></table></div>
<div class="warn"><span class="label">⚠️ 빌린 Pi</span>Pi에는 납땜하지 않고 GPIO도 쓰지 않는다. USB 3개만 꽂고, 테이프 대신 고정 구멍에 케이블타이를 건다.</div>
<p class="tip">👉 처음이면 남는 점퍼선으로 연습하고, 모듈 핀헤더부터 시작한다.</p>` },
  ],
});

/* ============================================================ 설계 */
PAGES.push({
  id: "hardware",
  group: "설계",
  icon: "🔌",
  title: "하드웨어",
  tagline: "<b>Pi는 라이다로 판단</b>하고, <b>ESP32는 엔코더와 IMU를 보며 모터를 정확히 돌리고</b>, 배터리는 강압 모듈을 거쳐 둘 다에 전기를 준다.",
  updated: "2026-11-11",
  sections: [
    { h: "1. 역할 분담", html: `
<div class="scroller"><table>
<thead><tr><th>묶음</th><th>부품</th><th>하는 일</th></tr></thead>
<tbody>
<tr><td><b>두뇌 (Pi 5)</b></td><td>Pi 5(빌림, 8GB), 쿨러, 라이다</td><td>지도·위치, Nav2 주행, V자 인식과 도킹 제어, 정책 실행, 데이터 기록. 목표 속도를 1초 10~20번 정함</td></tr>
<tr><td><b>실행 (ESP32)</b></td><td>ESP32, 터미널 쉴드, TB6612, 엔코더 모터 2, IMU, 도킹 접점</td><td>그 속도를 내도록 모터 출력을 1초 100번 조절, 회전 측정, 도킹 감지, 워치독</td></tr>
<tr><td><b>전원</b></td><td>3S 배터리, 스위치, 퓨즈, 5V·6V 강압 모듈, 레버 커넥터</td><td>알맞은 전압 공급</td></tr>
<tr><td><b>차체</b></td><td>2WD 프레임 2장, M3 30mm 스탠드오프 2개 이어 약 60mm</td><td>2층 몸통</td></tr>
<tr><td><b>로봇 밖</b></td><td>노트북, 데스크탑(RTX 4070 SUPER 12GB, 12/10 실물 확인으로 정정), 아두이노 조이스틱</td><td>화면 보기, 조종과 개입, 학습</td></tr>
</tbody></table></div>
<div class="why">Pi와 ESP32를 나누는 이유: Pi의 리눅스는 실시간 운영체제가 아니라 수십 ms씩 멈칫할 수 있다. 정확한 타이밍이 필요한 모터는 ESP32가 맡고, Pi가 멈춰도 ESP32가 모터를 세운다.</div>` },
    { h: "2. 연결 구조", html: `
<pre><code>┌──────────── 로봇 위 ────────────┐
│ 라이다 ─USB─┐                    │
│           Pi 5 ─USB(micro-ROS)─ ESP32 ─┬─ TB6612 ─ 모터 2
│             ┆                     ├─ 엔코더 2
│             ┆                     ├─ IMU (I2C)
│             ┆                     └─ 도킹 접점
└─────────────┆────────────────────┘
              ┆ Wi-Fi
       노트북 · 데스크탑   ←USB─ 아두이노 조이스틱</code></pre>
<div class="scroller"><table>
<thead><tr><th>부품</th><th>연결 대상</th><th>방법</th></tr></thead>
<tbody>
<tr><td>라이다 C1</td><td>Pi 5</td><td>USB (어댑터·케이블 동봉)</td></tr>
<tr><td>ESP32</td><td>Pi 5</td><td>USB-A to 마이크로 5핀 (데이터 + 전원)</td></tr>
<tr><td>Pi 5 전원</td><td>DFR0884</td><td>USB-A to C 3A</td></tr>
<tr><td>TB6612</td><td>ESP32</td><td>점퍼 7가닥 (PWMA, AIN1, AIN2, PWMB, BIN1, BIN2, STBY)</td></tr>
<tr><td>엔코더 2</td><td>ESP32</td><td>모터당 A·B 신호 + 전원·접지</td></tr>
<tr><td>IMU</td><td>ESP32</td><td>I2C (SDA 21, SCL 22)</td></tr>
<tr><td>도킹 접점</td><td>ESP32</td><td>점퍼 2가닥</td></tr>
</tbody></table></div>
<p class="tip">👉 ESP32는 1개면 충분하다. 필요한 핀 약 14개, 쓸 수 있는 핀 약 25개.</p>` },
    { h: "3. 전원 흐름 (12/9 확정)", html: `
<pre><code>배터리 + ─ 퓨즈 5A ─┬─ DC 암잭 + (충전구)
                    └─ 스위치 ─┬─ DFR0884 5.1V ─ USB-A→C ─ Pi 5 ─┬─ 라이다
                               │                                 └─ ESP32
                               ├─ XL4016 6.0V ─ TB6612 VM ─ 모터 2
                               └─ 10kΩ×3 + 1kΩ×4 분압 → ESP32 GPIO34 (배터리 전압, 12/12 변경)
배터리 − ─ DC 암잭 −, DFR0884 −, XL4016 IN−
XL4016 OUT− ─ 굵은 선 ─ TB6612 GND,  TB6612 GND ─ 점퍼 ─ ESP32 GND
ESP32 3.3V → TB6612 VCC, 엔코더, IMU, 도킹 접점</code></pre>
<p class="tip">👉 12/9 바뀐 점: 퓨즈를 배터리 바로 뒤로, 배터리 전압 측정 추가(10.2V에서 Pi 정상 종료), 모터 귀환선과 신호 GND 분리. 순서와 재야 할 값은 <code>project/전원배선_순서.md</code>.</p>
<div class="scroller"><table>
<thead><tr><th>항목</th><th>값</th></tr></thead>
<tbody>
<tr><td>배터리</td><td>3S 리튬이온 9~12.6V(공칭 10.8V), 2500mAh, BMS 연속 8A, 단락 차단 약 15A</td></tr>
<tr><td>Pi 5</td><td>유휴 약 3W, 풀로드 약 9~10W(약 2A). PD 없는 전원은 5V 3A로 간주</td></tr>
<tr><td>5V 쪽 합계</td><td>Pi + 라이다(약 230mA) + ESP32(약 100mA) 예상 최대 약 2.6A → DFR0884 포트당 3A 안</td></tr>
<tr><td>모터 SFB-049</td><td>6V 정격 390mA, 실속 1.2A (각각)</td></tr>
<tr><td>TB6612</td><td>VCC 2.7~5.5V, VM 2.5~13.5V(절대 최대 15V), 채널당 1.2A, 피크 3.2A</td></tr>
<tr><td>퓨즈</td><td>5A. 합선 때 BMS보다 먼저 끊어 전선 보호</td></tr>
</tbody></table></div>
<div class="rule"><b>규칙:</b> Pi 설정 <code>/boot/firmware/config.txt</code>에 <code>usb_max_current_enable=1</code>.<br>
<b>적용 조건:</b> PD가 아닌 5V 전원(DFR0884)으로 Pi를 켤 때.<br>
<b>충전:</b> 배터리팩은 충전선과 출력선이 같은 선이다. 스위치를 끄고 DC 암잭으로 충전한다.</div>` },
    { h: "4. ESP32 핀맵 (예정)", html: `
<div class="scroller"><table>
<thead><tr><th>기능</th><th>GPIO</th></tr></thead>
<tbody>
<tr><td>PWMA, AIN1, AIN2</td><td>27, 26, 25</td></tr>
<tr><td>PWMB, BIN1, BIN2</td><td>14, 13, 33</td></tr>
<tr><td>STBY</td><td>32</td></tr>
<tr><td>엔코더 왼쪽 A/B</td><td>16, 17</td></tr>
<tr><td>엔코더 오른쪽 A/B</td><td>18, 19</td></tr>
<tr><td>I2C SDA/SCL</td><td>21, 22</td></tr>
<tr><td>도킹 접점 입력</td><td>23 <span class="pill orange">추천, 결정 대기</span> (직렬 1kΩ + 외부 10kΩ 풀다운)</td></tr>
<tr><td>배터리 전압 (12/9 확정, 12/12 저항 변경)</td><td>34 (ADC1, 10kΩ×3 + 1kΩ×4 분압, 1/8.5. 키트 10kΩ이 5개뿐)</td></tr>
</tbody></table></div>
<p class="sm">조립할 때 최종 확인. 예전 설계의 토양 센서(36), 서보(23)는 뺐다.</p>` },
    { h: "5. 도킹 접점과 충전대", html: `
<pre><code>로봇 앞:  [접점 A] [접점 B]     A: ESP32 3.3V → 저항(1K 또는 10K) → 동테이프
                                B: ESP32 입력 핀 (풀다운: 내부 또는 10K로 GND)
충전대:   동테이프 한 줄을 뒤 판에 약 8바퀴 감음 (전자부품·전선 없음, 12/13 밤 바꿈)</code></pre>
<p>도킹에 성공하면 충전대 동테이프가 A와 B를 이어 입력이 HIGH가 되고, 성공이 자동으로 기록된다.</p>
<div class="why">충전대는 상자나 폼보드로 만들고 <b>V자 홈이 라이다 높이(바닥에서 약 12~15cm)</b>에 오게 한다. 2D 라이다는 그 높이의 수평면 한 장만 본다. 접점은 로봇 <b>앞쪽</b>.</div>
<div class="ok"><span class="label">12/14 실물</span>폼보드로 만들어 거실에서 9번 시험했다(퍼지 7번, 모방학습 2번). 9번 모두 혼자 판까지 갔지만 접점은 퍼지 2번만, 모두 마무리 동작(살살 밀었다 빼기) 중에 닿았다. 모방학습 2번은 접점이 안 닿아 실패. 비스듬히 닿아 한 줄이 뜬 것이 원인 중 하나로 보여, 말랑한 접점과 닿기 직전 자세 바로잡기를 추후 과제로 남겼다. 바퀴축에서 접점 앞면까지는 119mm.</div>
<div class="warn"><span class="label">⚠️ 실제 충전은 안 함</span>드러난 접점에 12.6V를 걸면 합선 위험이 있어 닿았는지만 감지한다. "실제 충전으로 확장 가능한 구조"로 소개할 수 있다.</div>` },
    { h: "6. 차체 배치 주의", html: `
<div class="warn"><span class="label">⚠️ 라이다 가림</span>라이다 스캔 높이가 위층 바닥에서 약 3cm라 Pi, 쿨러, USB 케이블이 시야를 가릴 수 있다. 라이다를 받침대로 올리거나 Pi를 아래층에 둔다.</div>
<div class="why">라이다는 폼 양면테이프로 붙인다. 나사로 고정하려면 M2.5, 구멍 간격 43mm이고 <b>4mm 넘게 넣으면 내부 기판이 깨진다</b>(판매처 답변).</div>` },
    { h: "7. 부품 사양", html: `
<details class="told"><summary>엔코더 모터 SFB-049</summary><div class="tbody">
<p>1:90 감속, 6V(권장 5~13V), 무부하 80mA, 정격 390mA, 실속 1.2A, 2.4kg·cm, 175rpm, 엔코더 전원 3.3~5V.<br>
PH2.0 6핀: 1 모터−, 2 엔코더 VCC, 3 A상, 4 B상, 5 엔코더 GND, 6 모터+.<br>
축 5.40mm, D컷 3.70mm, 고정 구멍 간격 17.54mm. 케이블은 양쪽 PH2.0이라 한쪽을 잘라 F 점퍼 반쪽에 납땜.</p>
<div class="ok"><span class="label">12/13 확인</span>엔코더 분해능은 손으로 10바퀴를 돌려 한 바퀴 4729카운트로 쟀다. 바퀴 반지름과 간격은 자로 32.5mm·125mm였고, 바닥 주행에 맞춰 펌웨어에는 33.1mm·130.7mm를 넣었다(보정 뒤에는 아직 다시 안 쟀다). 판매처가 확인하지 못했던 바퀴 장착도 12/12에 실물로 끝났다.</div></div></details>
<details class="told"><summary>ESP32 · 터미널 쉴드</summary><div class="tbody">
<p>ESP32 DevKitC WROOM-32D V4, CP2102, 마이크로 5핀, 핀헤더 납땜 출고. 쉴드 CMODULE-47은 38핀(19×2)으로 바로 결합, 핀마다 G·V·S, V 전압은 점퍼로 3.3V/5V 선택.</p></div></details>
<details class="told"><summary>RPLIDAR C1</summary><div class="tbody">
<p>360도, 최대 12m, USB 어댑터와 USB-A 케이블 동봉. ROS 2 드라이버는 Slamtec <code>rplidar_ros</code>의 <code>rplidar_c1_launch.py</code>(460800bps). Jazzy 배포판에 C1 실행 파일이 없으면 소스 빌드.</p></div></details>
<details class="told"><summary>배터리팩 · DFR0884</summary><div class="tbody">
<p>배터리팩: 충전·출력 공통선, 지름 3mm 실리콘선, 300mm 인출. 일반 18650 조합(약 9천 원)은 최대 방전 2A이거나 "모터 장착 제품 사용 불가"라 전류 정격이 명시된 팩을 골랐다.<br>
DFR0884: 입력 8~32V, 출력 5.1V 고정, 포트당 3A, 역접속·과부하 보호.</p></div></details>` },
  ],
});

PAGES.push({
  id: "software",
  group: "설계",
  icon: "💻",
  title: "소프트웨어와 학습",
  tagline: "고전 방식과 학습 방식이 갈리는 곳은 <b>마지막 1m 도킹 구간뿐</b>이다. 바퀴 속도는 어느 쪽이든 ESP32 PID가 맞춘다.",
  updated: "2026-11-11",
  sections: [
    { h: "1. 기기별 소프트웨어", html: `
<div class="scroller"><table>
<thead><tr><th>기기</th><th>운영체제</th><th>소프트웨어</th></tr></thead>
<tbody>
<tr><td><b>ESP32</b></td><td>FreeRTOS</td><td>엔코더 인터럽트, 100Hz 모터 PID, IMU, 워치독, micro-ROS(시리얼)</td></tr>
<tr><td><b>Pi 5</b></td><td>Ubuntu Server 24.04 LTS 64비트</td><td>ROS 2 Jazzy, micro-ROS 에이전트, rplidar_ros, SLAM, Nav2, V자 인식, 퍼지 도킹, 정책 실행, rosbag</td></tr>
<tr><td><b>데스크탑</b></td><td>Ubuntu 24.04 (12/10 결정: 지금 WSL2, 컴퓨터 앞에서 듀얼부팅도)</td><td>ROS 2 Jazzy, Isaac Sim / Lab, PyTorch 학습. Gazebo는 대체용</td></tr>
<tr><td><b>노트북</b></td><td>Windows</td><td>12/9부터 거의 안 씀(USB-A 포트 문제). Pi Imager·SSH·화면 보기·조이스틱 조종기 연결은 <b>데스크탑</b>에서 한다</td></tr>
</tbody></table></div>
<div class="why"><b>Pi에 Ubuntu Server:</b> ROS 2 Jazzy가 공식 지원하고, 데스크탑과 버전이 같아 Wi-Fi 통신 문제가 적다. Raspberry Pi OS는 ROS 2 공식 패키지가 없다. 우리 microSD에 설치해 빌린 Pi의 원래 저장장치를 건드리지 않는다(Pi 5는 기본 설정에서 microSD로 먼저 부팅).</div>` },
    { h: "2. ESP32 펌웨어", html: `
<div class="scroller"><table>
<thead><tr><th>태스크</th><th>주기</th><th>우선순위</th></tr></thead>
<tbody>
<tr><td>엔코더 펄스 세기</td><td>펄스마다 (인터럽트)</td><td>최우선</td></tr>
<tr><td>모터 PID</td><td>0.01초 (100Hz)</td><td>가장 높음</td></tr>
<tr><td>IMU 읽기</td><td>0.01~0.02초</td><td>높음</td></tr>
<tr><td>워치독 감시</td><td>0.05초</td><td>높음</td></tr>
<tr><td>micro-ROS 통신</td><td>수시로</td><td>보통</td></tr>
</tbody></table></div>
<div class="rule"><b>통신 워치독:</b> Pi 명령(0.05~0.1초마다)이 <b>0.2초</b> 넘게 없으면 모터 정지.<br>
<b>하드웨어 워치독:</b> ESP32 코드(초안에서는 모터 태스크)가 1초 멈추면 칩이 재시작하고 모터 신호가 꺼진다.<br>
<b>주의(12/10):</b> 통신 워치독의 정지는 "목표 속도 0"이라 엔코더 방향이 맞고 바퀴가 실제로 돌 수 있어야 멈춘다. 바퀴가 못 돌면(충전대 밀착, 엔코더 빠짐, 모터 없는 시험) 출력이 남는다(계산: 43~85%). 바퀴를 들고 고정 출력으로 엔코더 부호부터 확인한다.<br>
<b>12/10 결정:</b> 상태 토픽 <code>/esp32_status</code>를 넣는다. 정지 방식·폭주 감지·감시 위치는 F-5·H단계에서 정하기로 했다가 <b>12/12 모터 연결 전에 펌웨어에 반영</b>했다(<code>project/sw/esp32_pio/CHANGES_1212.md</code>): 명령이 0.2초 끊기거나 0 명령이 오면 PI를 건너뛰고 적분을 비운 뒤 출력을 0까지 내리고 STBY LOW, 폭주·엔코더 빠짐 감지(출력 60% 넘는데 그 방향으로 거의 안 돎 0.5초 → ESP32 리셋 전까지 정지), 통신 감시는 motor 태스크 안(10ms마다), H-2용 <code>/motor_test</code>, 바퀴별 방향·부호 상수, <code>/esp32_status</code> 17칸. 호스트 시험(모형)은 통과, 실물 시험은 아직. 펌웨어는 PlatformIO판 <code>project/sw/esp32_pio/</code>로 옮겼다. micro-ROS가 들어간 빌드는 12/10 WSL2 Ubuntu에서 성공했다(Jazzy, 경고 0). 실물 연결 시험은 아직.</div>` },
    { h: "3. 통신: MQTT 대신 micro-ROS", html: `
<p>토픽: <code>/scan</code>(라이다), <code>/cmd_vel</code>(속도 명령), <code>/odom</code>(오도메트리), <code>/imu</code>. ESP32가 <code>/cmd_vel</code>(시험용 <code>/motor_test</code>도, 12/12)을 구독하고 <code>/odom</code>, <code>/imu</code>, 접점 상태, <code>/battery_voltage</code>, <code>/esp32_status</code>(12/10 추가)를 발행한다.</p>
<div class="scroller"><table>
<thead><tr><th></th><th>MQTT (스마트팜 시절)</th><th>micro-ROS (지금)</th></tr></thead>
<tbody>
<tr><td>연결</td><td>Wi-Fi</td><td>USB 케이블</td></tr>
<tr><td>지연</td><td>가끔 수백 ms 멈칫</td><td>수 ms, 일정함</td></tr>
<tr><td>ROS 2 연결</td><td>변환 프로그램 필요</td><td>ESP32가 바로 ROS 2 노드</td></tr>
<tr><td>비용</td><td>무료</td><td>무료 (USB 케이블은 업로드에도 필요)</td></tr>
</tbody></table></div>
<div class="why">시연 때 학교 와이파이는 기기끼리 통신을 막는 경우가 많다. 휴대폰 핫스팟이나 작은 공유기를 쓴다.</div>` },
    { h: "4. 도킹 순서", type: "steps", items: [
      { t: "지도 만들기 (처음 한 번)", d: "<p>조이스틱으로 방을 5분쯤 돌며 SLAM 지도를 그리고 저장한다.</p>" },
      { t: "충전대 위치 등록 (한 번)", d: "<p>지도에서 찍거나 로봇을 붙여 놓고 저장한다. 충전대를 옮길 때만 다시 한다.</p>" },
      { t: "위치 찾기 (매번)", d: "<p>라이다로 보이는 벽을 지도와 맞춰 엔코더 오차를 계속 고친다.</p>" },
      { t: "충전대 앞 1m까지 (Nav2)", d: "<p>지도 위치는 수 cm 틀리고 지도 칸도 5cm라 여기서 바로 도킹하지 않는다.</p>" },
      { t: "마지막 1m", d: "<p>고전 방식이나 학습 정책이 라이다로 충전대를 보며 붙는다. 접점이 닿으면 성공.</p>" },
    ]},
    { h: "5. 고전 방식과 학습 방식", html: `
<div class="scroller"><table>
<thead><tr><th>구간</th><th>고전 방식 (기준선)</th><th>학습 방식</th></tr></thead>
<tbody>
<tr><td>충전대 앞 1m까지</td><td>라이다 + 지도 + Nav2</td><td>똑같음</td></tr>
<tr><td>충전대 인식</td><td>직접 짠 V자 인식이 "왼쪽 3cm, 5도"를 계산. 등록 위치 근처에서만 찾아 방 모서리 오인식 방지</td><td>따로 계산 안 함. 거리값 전체를 정책에 넣음</td></tr>
<tr><td>도킹 제어</td><td>퍼지 도킹 제어기, 규칙 15개 (Pi, 11/15 결정. 그 전에는 PID였음)</td><td>정책이 속도 명령을 바로 냄</td></tr>
<tr><td>바퀴 속도</td><td>ESP32 모터 PID</td><td>똑같음</td></tr>
</tbody></table></div>
<p class="tip">👉 모터 PID(ESP32)는 어느 방식이든 항상 돈다. 도킹 단계의 고전 제어는 퍼지 제어기(Pi)가 맡는다.</p>` },
    { h: "6. 학습 파이프라인", type: "steps", items: [
      { t: "Isaac에서 사전학습 (teacher-student)", d: "<p>정답 위치를 아는 선생이 무작위 출발점에서 도킹하고, 학생은 라이다 거리값만 보고 따라 배운다.</p>" },
      { t: "도메인 무작위화", d: "<p>장애물 종류(상자, 의자 다리, 벽, 방 모서리)와 개수 0~4개, 크기, 거리, 라이다 잡음, 바닥 마찰, 모터 지연을 매번 바꾼다. 시뮬레이션 라이다 높이는 실제와 같게.</p>" },
      { t: "실제 로봇에 배포", d: "<p>작은 신경망을 직접 짠다. 입력 360도 거리값, 출력 직진·회전 속도. 학습은 데스크탑, 모델 파일만 Pi로. 목표 Pi 5에서 1초 10회 이상.</p>" },
      { t: "사람 개입 (DAgger 방식)", d: "<p>정책이 틀어지는 순간 조이스틱으로 넘겨받아 바로잡는다. \"틀어진 장면과 되돌아오는 명령\"이 쌓여 회복하는 법을 배운다.</p>" },
    ]},
    { h: "7. 퍼지 도킹 제어기 (고전 방식 기준선)", html: `
<div class="rule"><span class="label">2026-11-15 결정</span>
도킹 단계의 고전 방식을 PID 대신 <b>퍼지 제어</b>로 한다. 교수님이 퍼지 로직을 중요하게 다루고, 비교가 <b>"사람이 쓴 규칙(퍼지) 대 데이터로 배운 규칙(모방학습)"</b>으로 선명해진다.</div>
<h4>입력 (V자 인식 결과)</h4>
<div class="scroller"><table>
<thead><tr><th>입력</th><th>언어 값과 범위 (초안)</th></tr></thead>
<tbody>
<tr><td><b>거리 d</b> (m)</td><td>가까움 0~0.3 / 보통 0.2~0.6 / 멂 0.5~1.0</td></tr>
<tr><td><b>방향 오차 α</b> (도, +는 왼쪽)</td><td>왼쪽 큼 15 이상 / 왼쪽 0~20 / 정면 −5~5 / 오른쪽 −20~0 / 오른쪽 큼 −15 이하</td></tr>
</tbody></table></div>
<h4>출력 (0차 스게노, 싱글턴 가중 평균)</h4>
<p>직진 v: 후진 −0.05 / 정지 0 / 느림 0.05 / 보통 0.12 m/s · 회전 ω: 좌크게 +0.6 / 좌 +0.25 / 0 / 우 −0.25 / 우크게 −0.6 rad/s</p>
<h4>규칙 15개</h4>
<div class="scroller"><table>
<thead><tr><th>d \\ α</th><th>왼쪽 큼</th><th>왼쪽</th><th>정면</th><th>오른쪽</th><th>오른쪽 큼</th></tr></thead>
<tbody>
<tr><td><b>멂</b></td><td>느림, 좌크게</td><td>보통, 좌</td><td>보통, 0</td><td>보통, 우</td><td>느림, 우크게</td></tr>
<tr><td><b>보통</b></td><td>정지, 좌크게</td><td>느림, 좌</td><td>느림, 0</td><td>느림, 우</td><td>정지, 우크게</td></tr>
<tr><td><b>가까움</b></td><td>후진, 좌</td><td>정지, 좌</td><td>느림, 0</td><td>정지, 우</td><td>후진, 우</td></tr>
</tbody></table></div>
<p>규칙 강도 = min(μ거리, μ방향), 출력 = Σ(강도 × 싱글턴) ÷ Σ강도. Pi에서 1초 10~20번 계산해 <code>/cmd_vel</code>로 보낸다. 라이브러리 없이 파이썬 약 50줄로 직접 구현한다.</p>
<div class="warn"><span class="label">⚠️ 초안</span>소속 함수 경계값과 출력값은 시뮬레이션에서 먼저 맞춘 뒤 실제 로봇에서 조정한다.</div>
<div class="why"><b>여유되면:</b> 세 번째 입력(충전대 축과 로봇 자세 차이 φ), 장애물 가까우면 감속하는 규칙, PID 도킹과 비교. <b>과제:</b> 14주차 1·2차시(퍼지 이론·시스템)를 이 설계로 쓴다. 3차시 실습은 온습도 구동체 제어로 주제가 정해져 있다.</div>` },
  ],
});

PAGES.push({
  id: "experiment",
  group: "설계",
  icon: "🧪",
  title: "실험 설계",
  tagline: "학습용과 시험용 배치를 나누고 <b>조건당 30회 이상</b> 시도해야 결과를 믿을 수 있다.",
  updated: "2026-11-11",
  sections: [
    { h: "1. 비교 대상", html: `
<div class="scroller"><table>
<thead><tr><th>방식</th><th>설명</th><th>범위</th></tr></thead>
<tbody>
<tr><td><b>고전 방식</b></td><td>직접 짠 V자 인식 + 퍼지 도킹</td><td><span class="pill red">필수</span></td></tr>
<tr><td><b>A. 시뮬레이션만</b></td><td>Isaac 데이터로만 학습. 실제에서 얼마나 떨어지는지</td><td><span class="pill red">필수</span></td></tr>
<tr><td><b>C. 시뮬레이션 + 개입 1회차</b></td><td>A에 실제 개입 데이터로 미세조정</td><td><span class="pill red">필수</span></td></tr>
<tr><td>B. 실제 시연만</td><td>조이스틱 시연 데이터로만 학습</td><td><span class="pill orange">여유</span></td></tr>
<tr><td>Nav2 도킹 기능</td><td>추가 고전 기준선</td><td><span class="pill orange">여유</span></td></tr>
<tr><td>C. 개입 2회차 이상</td><td>개입 반복</td><td><span class="pill">방학</span></td></tr>
</tbody></table></div>` },
    { h: "2. 시험 조건", html: `
<div class="scroller"><table>
<thead><tr><th>조건</th><th>내용</th><th>범위</th></tr></thead>
<tbody>
<tr><td><b>깨끗함</b></td><td>충전대 주변에 아무것도 없음</td><td><span class="pill red">필수</span></td></tr>
<tr><td><b>어지러움</b></td><td>충전대 옆 10~40cm에 물건 2~3개, 접근 길은 열림</td><td><span class="pill red">필수</span></td></tr>
<tr><td>가려짐</td><td>물건이 V자 일부를 가림</td><td><span class="pill orange">여유</span></td></tr>
<tr><td>구석 배치</td><td>정면 1m 접근이 어려운 위치</td><td><span class="pill">방학</span></td></tr>
</tbody></table></div>
<div class="warn"><span class="label">⚠️ 라이다 높이</span>장애물(상자, 의자 다리, 책 더미)은 반드시 라이다 높이를 지나가야 한다. 더 낮으면 라이다에 안 보여 실험이 의미 없고 부딪힐 수 있다.</div>` },
    { h: "3. 공정성 규칙", type: "checklist", items: [
      "출발 지점과 장애물 배치를 학습용과 시험용으로 나눈다. 시험용은 학습에 절대 쓰지 않는다",
      "시험용 배치 약 5개를 정해 바닥에 테이프로 표시하고 사진으로 남긴다",
      { t: "조건당 30회 이상 시도, 성공률에 오차 범위 표기", n: "20회는 50% 근처에서 약 ±20%p라 부족" },
      "사람 시간은 실제로 조종한 초로 통일해서 센다",
      "먼저 하드웨어 반복 정밀도를 재서 알고리즘 탓과 하드웨어 탓을 나눈다",
    ]},
    { h: "4. 측정과 자동화", html: `
<div class="scroller"><table>
<thead><tr><th>측정값</th><th>어떻게</th></tr></thead>
<tbody>
<tr><td>도킹 성공</td><td>앞쪽 접점이 닿았는지로 자동 판정</td></tr>
<tr><td>최종 위치·각도 오차</td><td>SLAM 지도 위 라이다 위치로 자동 측정</td></tr>
<tr><td>도킹 시간</td><td>마지막 1m 시작부터 접점 신호까지</td></tr>
<tr><td>개입 횟수, 사람 조종 시간</td><td>조이스틱 전환 기록</td></tr>
<tr><td>실패 원인</td><td>방향 틀어짐, 너무 빨리 접근, 충전대 놓침, V자 오인식</td></tr>
</tbody></table></div>
<p class="tip">👉 도킹이 끝나면 로봇이 빠져나와 Nav2로 무작위 시험 출발점까지 가서 다시 시도한다. 사람은 위험할 때만 개입.</p>` },
    { h: "5. 결과물", html: `
<p>방식별·조건별 성공률과 최종 오차 비교표, 사람 시간 대비 성공률 그래프, 실패 원인 분류, 시연 영상(휴대폰).</p>` },
    { h: "6. 위험과 대비", html: `
<div class="scroller"><table>
<thead><tr><th>위험</th><th>대비</th></tr></thead>
<tbody>
<tr><td>데스크탑 그래픽카드가 Isaac 공식 최소 사양(RTX 4080, VRAM 16GB) 아래</td><td>12/10 정정: 실제는 RTX 4070 SUPER 12GB라 VRAM도 최소보다 적음. 장면이 단순해서 돌 수도 있음(미확인). 하루 시험해 보고, 안 되면 대체</td></tr>
<tr><td>Windows에서 Isaac·ROS 2 연동</td><td>Ubuntu 24.04 듀얼부팅</td></tr>
<tr><td>일정</td><td>필수와 여유를 나눔. 부품 대기 기간에 시뮬레이션 완료</td></tr>
<tr><td>시뮬레이션 정책이 너무 잘되거나 크게 무너짐</td><td>어느 쪽이든 "어디서 무엇이 강한지"로 해석</td></tr>
<tr><td>하드웨어 정밀도 (볼캐스터, TT 기어 유격)</td><td>반복 정밀도를 먼저 재서 구분</td></tr>
<tr><td>빌린 Pi 손상</td><td>납땜·GPIO 금지, 전압 먼저 확인, 우리 microSD 사용</td></tr>
</tbody></table></div>` },
  ],
});

/* ============================================================ 참고 */
PAGES.push({
  id: "research",
  group: "참고",
  icon: "🔎",
  title: "조사와 문의 결과",
  tagline: "로봇 회사의 차별점은 <b>데이터로 로봇을 개선해 본 경험</b>이고, 부품 호환은 판매처 문의로 확인했다.",
  meta: "시장 조사 2026-11 · 판매처 답변 2026-11-10 전후",
  updated: "2026-11-11",
  sections: [
    { h: "1. 로봇 회사가 원하는 기술", html: `
<div class="scroller"><table>
<thead><tr><th>층</th><th>공고 표현</th></tr></thead>
<tbody>
<tr><td><b>기본기</b></td><td>C++/Python, Linux, ROS 2, 30~100Hz 실시간 제어</td></tr>
<tr><td><b>이동</b></td><td>SLAM, 위치 추정, 경로 계획, 센서 융합</td></tr>
<tr><td><b>시뮬레이션</b></td><td>Isaac Sim/Lab, MuJoCo, sim-to-real</td></tr>
<tr><td><b>학습 기반 제어</b></td><td>모방학습, 강화학습, 정책 미세조정, PyTorch</td></tr>
<tr><td><b>파운데이션 모델</b></td><td>VLA, LeRobot (대개 석사 이상이나 경력)</td></tr>
</tbody></table></div>
<p class="tip">👉 이 프로젝트는 기본기·이동을 하드웨어로, 학습 층을 데이터 루프로 보여 준다.</p>` },
    { h: "2. 회사와 시장", type: "cards", items: [
      { t: "베어로보틱스", ex: "이동 → 조작", d: "LG전자가 과반 지분. 2026년 5월 Servi Q 공개, 6월 Kinisi Robotics(바퀴 달린 휴머노이드, VLA) 인수. 공고: 실내 위치 추정·내비게이션, 센서 융합, ROS 내비게이션 우대" },
      { t: "라이드플럭스", ex: "자율주행", d: "C++, Linux, ROS/ROS2, DDS/CAN. 차량 안전·양산 색이 강함. 제주시청 셔틀 운영 경험" },
      { t: "최근 흐름", ex: "데이터가 경쟁력", d: "LeRobot과 저가 로봇팔(SO-101), 소형 VLA 미세조정. 휴머노이드 출하 급증(대부분 중국)" },
    ]},
    { h: "3. 판매처 문의 결과", html: `
<div class="scroller"><table>
<thead><tr><th>상품</th><th>답변</th><th>반영</th></tr></thead>
<tbody>
<tr><td><b>엔코더 모터</b></td><td>케이블 양쪽 PH2.0 6핀, 축 5.40mm, D컷 3.70mm, 구멍 간격 17.54mm. 분해능 4729카운트/바퀴, 바퀴 반지름 33.1mm·간격 130.7mm(12/13 바닥 주행으로 보정), 바퀴 장착됨(12/12)</td><td>한쪽 잘라 납땜(끝)</td></tr>
<tr><td><b>RPLIDAR C1</b></td><td>USB 어댑터·USB-A 케이블 포함, M2.5, 간격 43mm, 4mm 넘게 넣으면 파손</td><td>양면테이프 고정</td></tr>
<tr><td><b>USB-C 터미널 케이블</b></td><td>Pi 5 전원용 비권장 (1~2A급, 26~28AWG, CC 처리 없음)</td><td>DFR0884 + USB-A to C로 교체</td></tr>
<tr><td><b>배터리팩</b></td><td>충전·출력 공통선, 3mm 실리콘선, 제주 +3,300원, 1주 내 발송. 극성은 답 없음</td><td>DC 암잭 병렬, 극성 직접 측정</td></tr>
<tr><td><b>터미널 쉴드</b></td><td>38핀 바로 결합, ESP32 핀헤더 납땜 출고, V핀 점퍼 3.3V/5V</td><td>점퍼 3.3V</td></tr>
<tr><td><b>퓨즈 홀더</b></td><td>(사진) 전선 인출형</td><td>레버 커넥터로 연결</td></tr>
<tr><td><b>카메라</b></td><td>USB-A 1m 포함, UVC 동작</td><td>도킹을 라이다로 해서 뺌</td></tr>
</tbody></table></div>
<p class="sm">디바이스마트 고객센터 070-7019-8887</p>` },
    { h: "4. 로봇팔은 다음에", html: `
<div class="why">디바이스마트에서 쓸 만한 로봇팔은 Seeed SO-ARM101 Pro 조립 키트(594,440원)뿐이라 이번 학기는 제외했다. 데이터 루프 소프트웨어는 그대로 다시 쓸 수 있어서 겨울방학에 이동 + 조작으로 넓히는 후보로 둔다.</div>` },
  ],
});

PAGES.push({
  id: "glossary",
  group: "참고",
  icon: "📖",
  title: "용어",
  tagline: "면접에서 설명할 수 있어야 하는 말만 모았다.",
  updated: "2026-11-11",
  sections: [
    { h: "1. 하드웨어·제어", type: "terms", items: [
      { t: "엔코더", d: "모터 축의 자석과 홀 센서로 바퀴 회전량, 속도, 방향(A상과 B상의 순서)을 재는 센서" },
      { t: "PID", d: "목표와 실제의 차이로 출력을 조절하는 제어. P 지금 차이, I 쌓인 차이, D 변하는 속도" },
      { t: "오도메트리", d: "바퀴 회전량으로 위치와 방향을 추정. 미끄러지면 오차가 쌓임" },
      { t: "IMU", d: "자이로와 가속도계. 몸통 회전을 직접 재서 엔코더 오차를 보정" },
      { t: "모터 드라이버", d: "ESP32의 약한 신호로 배터리 전력을 모터에 흘려주는 밸브", n: "PWM으로 속도, H-브리지로 방향" },
      { t: "강압 모듈", d: "배터리 11V를 5V, 6V로 낮추는 모듈" },
      { t: "퓨즈", d: "정해진 전류를 넘으면 녹아 끊어져 합선 사고를 막는 부품" },
      { t: "레버 커넥터", d: "납땜 없이 전선 여러 가닥을 잇는 부품. 전선용 멀티탭" },
      { t: "워치독", d: "주기적인 신호가 끊기면 멈추게 하는 장치", n: "지하철 데드맨 장치" },
    ]},
    { h: "2. 소프트웨어·학습", type: "terms", items: [
      { t: "FreeRTOS", d: "작은 칩용 실시간 운영체제. 정해진 시간 안에 반드시 처리하도록 보장" },
      { t: "ROS 2", d: "로봇 프로그램을 노드로 나누고 토픽으로 데이터를 주고받게 하는 프레임워크" },
      { t: "micro-ROS", d: "ESP32 같은 작은 칩도 ROS 2 노드가 되게 해주는 버전" },
      { t: "SLAM", d: "지도를 그리면서 동시에 그 안에서 내 위치를 찾는 기술" },
      { t: "Nav2", d: "지도 위 목표를 주면 경로를 짜고 장애물을 피해 이동하는 ROS 2 패키지" },
      { t: "모방학습", d: "시연을 보고 \"이 장면이면 이렇게 움직인다\"를 배우는 학습" },
      { t: "DAgger", d: "정책이 틀어질 때 사람이 개입한 데이터를 모아 다시 학습하는 방법", n: "데이터 플라이휠과 같은 생각" },
      { t: "teacher-student", d: "정답을 아는 선생 정책을 센서만 보는 학생 정책이 따라 배우는 구조" },
      { t: "도메인 무작위화", d: "시뮬레이션 조건을 무작위로 바꿔 실제에 강하게 만드는 방법" },
      { t: "sim-to-real", d: "시뮬레이션에서 배운 것을 실제 로봇에 옮기는 것. 그 성능 차이가 격차" },
      { t: "URDF", d: "로봇의 모양과 관절을 적은 모델 파일. ROS 2와 시뮬레이터가 같이 씀" },
      { t: "퍼지 제어", d: "\"가깝다·멀다\"처럼 경계가 흐린 말과 사람이 쓴 규칙으로 출력을 정하는 제어", n: "이 프로젝트의 고전 도킹 기준선" },
      { t: "소속 함수", d: "값이 어떤 언어 값(예: 가까움)에 얼마나 속하는지 0~1로 나타내는 함수" },
      { t: "스게노 방식", d: "규칙마다 출력을 숫자 하나로 두고 규칙 강도로 가중 평균하는 퍼지 추론", n: "계산이 가벼워 Pi에서 쓰기 좋음" },
    ]},
    { h: "3. 확인 문제", type: "qa", items: [
      { q: "학습 방식에서 ESP32의 모터 PID는 어떻게 되나?", choices: ["학습 정책이 대신한다", "그대로 쓴다", "도킹 구간에서만 끈다"], answer: 1,
        explain: "<p>정책이든 Nav2든 \"이 속도로 가라\"는 명령만 낸다. 그 속도를 실제로 내는 건 항상 ESP32 모터 PID다. 정책이 대신하는 건 Pi의 퍼지 도킹 제어기다.</p>" },
      { q: "지도 위치만으로 충전대에 도킹하지 않는 이유는?", a: "지도 위 로봇 위치는 수 cm씩 틀리고 지도 칸도 5cm 단위라 접점을 맞추기에 부족하다. 그래서 마지막 1m는 라이다로 충전대를 직접 보며 맞춘다." },
      { q: "주행 명령을 Wi-Fi(MQTT) 대신 USB(micro-ROS)로 보내는 가장 큰 이유는?", choices: ["비용이 싸서", "지연이 일정해서", "Pi에 Wi-Fi가 없어서"], answer: 1,
        explain: "<p>Wi-Fi는 가끔 수백 ms씩 멈칫해서 로봇이 비틀거리거나 워치독 때문에 괜히 멈춘다. 둘 다 무료다.</p>" },
    ]},
  ],
});
