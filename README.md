# Super Jupyter MCP Server

Super Jupyter MCP는 Jupyter Notebook(.ipynb)을 **실시간으로 이해·편집·실행**할 수 있도록 설계된 Model Context Protocol 서버입니다. 기존 MCP 구현들의 장점을 결합하고, 노트북 전용 의존성 그래프와 심볼 단위 편집 도구를 제공하여 AI 보조 개발 경험을 IDE 수준으로 끌어올립니다.

## 핵심 특징

- 🔁 **FastMCP 기반 이중 전송 지원**: stdio · Streamable HTTP · SSE를 통합 지원해 Claude Desktop, Cursor, Windsurf 등 다양한 MCP 클라이언트와 곧바로 연동.
- 🧠 **셀/심볼 그래프 엔진**: `nbformat` AST와 실행 텔레메트리를 조합해 셀 간 의존성, 변수 정의/참조 관계를 실시간 추적.
- 🛠️ **고정밀 노트북 도구 세트**: 셀 편집, 실행, 출력 스트리밍은 물론, `find_cell_by_symbol`, `list_downstream_cells` 와 같이 IDE급 탐색 기능을 포함.
- 🧰 **Serena·Cursor MCP에서 검증된 패턴 차용**: 도구 메타데이터 자동 정규화, 프로젝트 Ignore 파이프라인, 상태 동기화 전략을 Python 레이어에서 재구현.
- 🔐 **보안 및 신뢰성 우선**: 허용 경로 화이트리스트, 커널 생명주기 감시, 재시도 · 타임아웃 · 인터럽트 로직을 표준화.

## 빠른 시작

```bash
# 가상환경 구성 예시 (uv)
uv venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
uv pip install -e .

# MCP 서버 실행 (stdio 모드)
python -m super_jupyter_mcp.server --mode stdio
```

> Streamable HTTP, SSE, 테스트 실행 등 상세 정보는 `docs/ARCHITECTURE.md`를 참고하세요.

## 현재 진행 상황

- [x] 기술 스택 정량 분석 및 Python FastMCP 코어 선택
- [x] 프로젝트 스캐폴드 및 의존성 정의
- [ ] Notebook Graph 엔진 구현
- [ ] FastMCP Tool 세트 완성 및 테스트 구축
- [ ] 통합 클라이언트 가이드 작성

## 라이선스

이 프로젝트는 MIT License를 따릅니다. 자세한 내용은 [LICENSE](LICENSE)를 확인하세요.
