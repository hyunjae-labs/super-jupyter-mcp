# Architecture Overview

## 1. Stack Decision Metrics

| Metric | Weight | python_fastmcp_core | python_sdk_manual | hybrid_ts_core_python_bridge | typescript_core |
|-------|-------|----------------------|-------------------|------------------------------|-----------------|
| JupyterIntegration | 0.30 | 5 | 5 | 4 | 2 |
| ToolingExtensibility | 0.25 | 5 | 3 | 4 | 3 |
| ImplementationComplexity | 0.15 | 4 | 2 | 2 | 3 |
| Reliability | 0.15 | 4 | 3 | 3 | 2 |
| ClientCompatibility | 0.15 | 5 | 3 | 4 | 4 |
| **Weighted Score** | 1.00 | **4.70** | 3.45 | 3.55 | 2.70 |

정량 평가 결과 python_fastmcp_core 조합이 명확한 우위(4.70점)를 확보했습니다. FastMCP가 제공하는 멀티 전송 채널과 도구 관리가 핵심 가치이므로, 해당 스택을 기반으로 구현을 진행합니다.

## 2. 모듈 구성

- config.py: 환경 변수 기반 설정 로더, 워크스페이스/커널/그래프 옵션을 엄격하게 검증.
- workspace.py: 경로 화이트리스트와 노트북 읽기/쓰기/생성 유틸리티 제공.
- kernel.py: AsyncKernelManager를 활용해 커널 생명주기와 실행 스트리밍을 제어.
- graph.py: 셀 정의/사용 집합을 기반으로 한 의존성 그래프. 이후 AST/실행 추적 결합 예정.
- 	ools/notebook.py: FastMCP 도구 등록. 셀 읽기/쓰기/실행, downstream 그래프 조회 등 고정밀 기능.
- server.py: FastMCP 서버 팩토리와 CLI 진입점. 수명주기 동안 커널 정리 보장.

## 3. 향후 작업 항목

1. graph.py에 AST·실행 트레이싱 결합해 defines/uses 자동 추출.
2. kernel.py에 노트북 파일별 커널 풀링 및 에러 세분화 추가.
3. 	ools.notebook에 셀 생성/삭제, 출력 클리어, 노트북 요약 등 확장 도구 추가.
4. SSE/HTTP 전송 모드를 위한 observability (요청/응답 로깅, 핸들러 지연 측정).
5. 통합 테스트 (pytest-asyncio)와 리그레션 스위트 구성.
