# Definition of Done (DoD) - SOTA Notebook MCP

1. **Graph Intelligence**
   - AST 기반 정의/사용 추출로 NotebookGraph가 코드 셀 간 데이터 흐름을 정확히 캡처한다.
   - 실행 텔레메트리(커널 이벤트)를 반영해 런타임 의존성도 업데이트하며, 단위 테스트로 검증한다.

2. **Notebook Tooling Suite**
   - 셀 생성/삭제/이동/복제/타입변경/출력초기화/요약/검색 등의 IDE급 도구 12종 이상 제공.
   - 각 도구는 Workspace 권한 검사, 그래프 갱신, 오류 처리를 포함한다.

3. **Kernel Orchestration**
   - 커널 풀 및 실행 타임아웃/재시도/인터럽트 로직이 구현돼 있고, 실패 시 안전하게 복구된다.
   - 실행 결과 스트리밍과 누락 없는 로그 기록을 보장하고 테스트로 확인한다.

4. **Quality Gates**
   - pytest 전체 통과, 커버리지 주요 경로(그래프/도구/커널) 검증.
   - uff lint 및 mypy --strict 무경고.

5. **Documentation & UX**
   - README에 설치/실행/클라이언트 연결 가이드 포함.
   - ARCHITECTURE, GRAPH, TOOLING 문서가 내부 동작을 설명.
   - 예제 노트북 + 샘플 워크플로우 제공.

6. **Packaging & CLI**
   - CLI로 stdio/HTTP/SSE 실행 가능, 설정은 env/CLI 파라미터 양쪽 지원.
   - 버전 정보와 배포 메타데이터 완비, pip install -e . 후 즉시 동작 확인.

DoD 미달 항목 존재 시 "완성"으로 간주하지 않는다.
