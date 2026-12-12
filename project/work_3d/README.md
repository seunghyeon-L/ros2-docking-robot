# 작업 3D 안내 (`project/work_3d/`)

납땜부터 도킹까지 손으로 하는 단계를 3D 움직임과 "할 일 / 왜 / 확인 / 조심"으로 보여 주는 페이지입니다. 휴대폰을 작업대 옆에 세워 두고 한 단계씩 넘겨 봅니다.

- **열기:** `index.html`을 브라우저로 엽니다(인터넷 없이도 됨, three.js r128을 `vendor/`에 넣어 둠). 특정 단계로 바로: `index.html#solder/4` (장 이름/단계 번호).
- **값의 기준:** `project/주말_하드웨어_안내.md`, README 4·5장, `project/sw/esp32_pio/CHANGES_1212.md`, `project/주말_런북.md`. 숫자나 핀이 바뀌면 여기도 고칩니다. 그림 모양은 단순화한 것이고 보드의 핀 위치는 실물 인쇄를 따릅니다.

## 장 만드는 법

`chapters/*.js`마다 `GUIDE.add({id, title, guide, cam, base, build(c), steps})` 하나. 본보기는 `chapters/10_solder.js`.

| 항목 | 뜻 |
|---|---|
| `id` | 영어 소문자. 주소 `#id/단계` |
| `guide` | 글 안내의 위치. 예: `하드웨어 안내서 3장` |
| `cam` | `[카메라 x,y,z, 보는 곳 x,y,z]`. 단계마다 `cam`을 따로 줄 수 있음 |
| `base` | 단계에 `show`가 없을 때 보일 부품 이름들(없으면 전부) |
| `build(c)` | 부품을 만든다. 이름(`name`)을 붙인 것만 단계에서 켜고 끌 수 있음. 같은 이름을 여러 개에 붙여도 됨 |
| `steps[]` | `title`(짧게), `do`(할 일 2~4개), `table`(첫 줄이 머리), `why`, `check`(다음으로 가는 기준), `warn`, `quiz{q,a}`, `show/add/hide/dim/hi`(부품 이름 배열. `hi`는 주황으로 깜빡임), `labels[{at,text,tone,off,when}]`(`at`은 부품 이름이나 좌표, `tone`은 act/ok/bad, `off`는 화면 픽셀, `when(t)`이 거짓이면 숨김), `cam`, `anim(t,c)`(t초마다 불림) |

`c`로 쓸 수 있는 것: `group box cyl sphere wire lathe prism text arrow flow`, `P(이름)`, `move(이름,dx,dy,dz)`(처음 자리 기준), `show(이름,참/거짓)`, `fade(이름,0~1)`, `ease(t,a,b)`, `loop(t,주기)`, `lerp`, `mat`, `T`(THREE). 인자는 `engine.js`의 주석 참고. `anim`은 **t만으로 자리가 정해지게** 씁니다(앞뒤로 넘겨도 같은 모습).

## 쓰는 말

- 하드웨어가 처음인 사람이 작업하며 봅니다. 부품은 산 상품 이름으로, 한 문장에 한 가지. `~해요`체.
- "왜"는 그 일을 안 하면 무슨 일이 생기는지로 씁니다. 어려운 말은 처음 나올 때 풀어 씁니다.
- 안내서에 없는 값은 만들지 않습니다. 모르는 것은 "미확인"이라고 씁니다.
- 실제 사진처럼 꾸미지 않습니다. 그림은 설명용입니다.

## 검사

브라우저 콘솔에서 `GUIDE.test('장id')` → `문제 없음`이 나와야 합니다(없는 이름, 움직임 오류, 화면 밖·겹친 이름표). 1280×800과 375×812 두 크기에서 봅니다.
