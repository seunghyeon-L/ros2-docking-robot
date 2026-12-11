# 독립 검증 스크립트 (12/12)

`project/learning/` 결과를 별도 검증자가 확인할 때 쓴 스크립트입니다. 모두 `models/`·`data/`를 **읽기만** 하고, 결과는 이 폴더에 씁니다(큰 파일은 `.gitignore`).
실행은 `project\learning`에서 `.venv\Scripts\python.exe verify\<파일>.py`.

| 파일 | 하는 일 | 12/12 결과 |
|---|---|---|
| `eval_committed.py` | 커밋된 모델(`models/policy_*.npz`)을 표준 평가 배치로 다시 평가 | 6개 정책 × 2조건 × 300회 = 3600회 성공/실패·시간이 `results/`와 **모두 같음** |
| `control_ft.py` | **대조 실험**: C와 똑같은 학습 일정(A에서 출발, 3회차 × 15에폭, lr 3e-4, 회차마다 같은 장면 수)인데 DAgger 데이터 대신 **선생 시연만** 넣음 | 60.0% / 49.3% (깨끗함/어지러움) — C는 88.3% / 83.3%. 개선은 학습량이 아니라 데이터 종류에서 옴. 기록 `control_log.txt`, `control_result.json` |
| `stats.py <eval_episodes.csv>` | 같은 평가 배치 짝 비교(McNemar)와 Fisher 검정 | C>A p<1e-17, C>A_eq p<1e-12, 어지러움 C>고전 p<1e-20, 깨끗함 C vs 고전 +5%p(Fisher p=0.10, 짝 p=0.013), 어지러움 C vs 선생 −4.7%p(짝 p=0.016) |
| `check_ros.py` | ROS `policy_node`의 스캔 전처리와 `datafmt.laserscan_to_bins` 비교(무작위 스캔 2000개, inf/0/nan 포함), numpy 정책 출력 비교 | 다른 결과 0개 |
| `probe_rays.py` | 라이다 모델 민감도: 칸마다 빔 3개 중 최솟값(실제 C1에 가까움)으로 바꿔 평가 | C 88.7% / 81.0%(거의 그대로), 고전 기준선 어지러움 30.3%(47.3%에서 떨어짐) → 기준선 숫자는 라이다 모델에 민감 |
