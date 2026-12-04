# AI Video Studio

**Claude가 원본 영상을 편집 가능한 CapCut 초안으로 만드는 Skills와 스크립트** — 컷 편집, 다국어 자막, 그래픽 디자인, 텍스트 효과, 화살표, 타이밍을 맞춘 내레이션과 배경음악을 각각 독립 트랙에 배치하고, 화면·오디오·구도·여백을 자동으로 검사합니다. macOS · CapCut 데스크톱 · Claude Code.

[English](README.md) · [中文](README_CN.md) · 버전 `VERSION` · MIT 라이선스

> **현재 수동으로 해야 하는 단계:** CapCut에서 최종 MP4 내보내기. **3.3.0 신규:** Claude **Computer use**를 켜면 Claude가 Vrew에서
> 음성을 생성하고 WAV + SRT를 내보낼 수 있습니다(실제 3개 국어 프로젝트 1건에서 테스트, 사람이 지켜보는 상태에서 실행 —
> [docs/VREW_AUTOMATION.md](docs/VREW_AUTOMATION.md)). 켜지 않으면 음성은 직접 생성합니다.
> 그 사이의 과정은 모두 자동화되어 있습니다 — [docs/CAPABILITIES.md](docs/CAPABILITIES.md) 참고.

## 작동 방식
```
영상(Input/) ──► Claude + video-director 스킬
   분석 · 기획 · 디자인 · 스펙 ──► 내레이션 원고 ──► [음성: 사용자 또는 Vrew를 조작하는 Claude] ──► SRT 재분할 ──► 음성 타이밍 맞춤
   CapCut 초안 생성 ──► 구조 검사 ──► 화면/오디오/여백 QA(자동 수정) ──► 새 초안으로 설치
                                                      └─► [사용자: CapCut에서 검토 후 MP4 내보내기]
```
창작 판단(스타일, 컷, 문구, 레이아웃)은 Claude가, 실행은 검증된 스크립트가 담당하고, QA가 시청자가 알아챌 문제를 잡아냅니다. 경로·장소·가격 같은 사실은 절대 지어내지 않으며, 영상에 보이지 않으면 Claude가 질문합니다.

## 요구 사항
macOS 13 이상(Apple Silicon 또는 Intel) · Xcode Command Line Tools(`xcode-select --install`, Swift와 Python 3.9+ 포함) · [CapCut 데스크톱](https://www.capcut.com/)(9.5에서 테스트) · [Claude Code](https://claude.com/claude-code)(CLI 또는 데스크톱 앱) · 선택: 오디오를 내보낼 수 있는 TTS 앱(Vrew 5.0 테스트), Computer use를 켠 Claude 데스크톱 앱과 macOS에서 Claude에 부여한 손쉬운 사용·화면 기록 권한(Claude가 Vrew를 조작할 때 필요), APFS 볼륨(미디어 복제 시 추가 용량 없음).

## 설치
```bash
git clone https://github.com/seungriongr/AI-Video-Studio.git ~/AI-Video-Studio && cd ~/AI-Video-Studio
./install.sh            # 설정, 작업 폴더, Swift 도구 컴파일, ~/.claude/skills에 스킬 연결, 진단 실행
./doctor.sh             # 언제든 실행: OK / WARN / FAIL과 해결 방법 표시
```
`install.sh --project <폴더>`는 특정 프로젝트에만 연결, `install.sh --update`는 안전하게 업데이트합니다.

### 처음 한 번만
1. CapCut에서 **영상 클립 2개, 텍스트 2개, 스티커 1개**(아무 내용)로 프로젝트를 만들고 CapCut을 종료합니다.
2. `python3 -I skills/video-director/scripts/make_base.py --from "<그 프로젝트 이름>"`
3. 선택: 라이선스가 있는 음악·로고를 `~/AI-Video-Studio-Workspace/Brand/`에 넣고, `profiles/default`를 `profiles/<브랜드>`로 복사해 `brand.json`(이름, 색상, 언어, 음성)을 수정한 뒤 `~/.config/ai-video-studio/studio.json`의 `profile`을 바꿉니다.

## 사용 방법
1. 영상을 `~/AI-Video-Studio-Workspace/Input/`에 넣습니다.
2. Claude Code에서: *"video-director 스킬로 Input/<파일>을 <장소>까지 가는 3개 국어 길안내 영상으로 만들어 줘."*
3. Claude가 영상을 분석하고, 영상에 보이지 않는 사실만 질문하며, 초안을 만들고 검사한 뒤 언어별 내레이션 `.txt`를 줍니다 → TTS 앱에서 음성을 만들거나(또는 Computer use로 Claude가 Vrew를 조작) 오디오와 SRT를 프로젝트의 `voice/` 폴더에 저장합니다.
4. Claude가 음성을 맞추고 다시 빌드·검사한 뒤 CapCut에 **새** 초안으로 설치합니다(CapCut 종료 전 반드시 확인).
5. CapCut에서 초안을 열어 검토하고 MP4로 내보냅니다. 수정 의견은 단계별(이 영상 / 브랜드 / 스타일 / 기술)로 분류되어 기억됩니다.

## 폴더
| 저장소 | |
|---|---|
| `skills/video-director/` | 디렉터 스킬: `SKILL.md`, `references/`(디자인 지식), `scripts/`(Python, Swift, Shell) |
| `skills/video-voiceover/` | 내레이션, TTS 전달, 음성 맞춤 |
| `config/studio.example.json` | 기기 설정 템플릿 → `~/.config/ai-video-studio/studio.json` |
| `profiles/default/` | 브랜드 프로필 템플릿(색상, 글꼴, 언어, 음성, 검증된 리소스, 피드백 기록) |
| `examples/demo/` | 합성 영상으로 만드는 전체 예제 |
| `tests/` | 단위 테스트, 합성 영상 E2E 테스트, 비식별화된 테스트 데이터 |
| `docs/` | 기능, 설정, 구조, 워크플로, 개발, 서드파티 안내 |
작업 폴더(기본 `~/AI-Video-Studio-Workspace`): `Input/ Brand/ Reference/ Projects/ Output/ Backup/` + `.scratch/`.

## 문서
[기능](docs/CAPABILITIES.md) · [설정](docs/CONFIG.md) · [워크플로](docs/WORKFLOW.md) · [Vrew 자동 음성](docs/VREW_AUTOMATION.md) · [구조](docs/ARCHITECTURE.md) · [개발 가이드](docs/DEVELOPMENT.md) · [서드파티](docs/THIRD_PARTY.md) · [기여 가이드](CONTRIBUTING.md) · [보안](SECURITY.md) · [변경 기록](CHANGELOG.md)

## 안전
기존 CapCut 프로젝트는 절대 수정하지 않습니다(새 폴더만 생성, 스냅샷으로 다른 파일이 바뀌지 않았음을 증명) · 원본 영상은 수정하지 않습니다(체크섬) · 확인 없이 로그인·구매(TTS 크레딧 포함)·게시·앱 종료를 하지 않습니다 · CapCut은 샌드박스 앱이므로 CapCut용 미디어는 `~/Movies` 안의 폴더로 복제됩니다.

## 고지
독립 프로젝트이며 CapCut/ByteDance, Vrew/VoyagerX, Anthropic과 관련이 없습니다. 사용자 Mac의 CapCut 로컬 초안 파일을 읽고 씁니다. 초안 형식은 공개 문서가 없으며 CapCut 버전에 따라 바뀔 수 있습니다.

## 라이선스
MIT — [LICENSE](LICENSE) 참고.
