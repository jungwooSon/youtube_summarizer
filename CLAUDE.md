# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a YouTube Video Text Converter - a Streamlit web application that downloads YouTube videos, extracts audio, and converts speech to text using faster-whisper. The application processes long videos (up to 2 hours) by chunking them into manageable segments for stable processing.

## github 푸쉬를 위해 다음 정보 사용:

GitHub 주소: https://github.com/jungwooSon/youtube_summarizer

### 원격 저장소에 푸시할 때, 먼저 HTTP 버퍼 크기를 늘리고 조금 씩 나누어 푸시할 것. 에러 시 작은 변경사항만 포함하는 새커밋을 만들어 푸시할 것

### github cli설치했어. gh 명령어 사용 가능해. 이걸로 github 처리해줘.

### .git 이 존재하지 않으면 Git 저장소 초기화할 것 ( git init )

### 파일 생성 또는 수정 시, 파일 생성 또는 수정한 후, git add와 commit 수행할 것

### 파일 삭제시 git rm 및 commit 사용할 것

### Github Commit Message 타입은 아래 규칙을 사용:

1. feat: 새로운 기능 추가

- **예시**: `feat: 사용자 로그인 기능 추가`

2. fix: 버그 수정

- **예시**: `fix: 로그인 시 발생하는 오류 수정`

3. docs: 문서 수정 (코드 변경 없음)

- **예시**: `docs: SDK 적용 사항 업데이트`

4. style: 코드 포맷팅, 공백, 세미콜론 등 스타일 수정

- **예시**: `style: 함수명에 컨벤션 적용`

5. refactor: 코드 리팩토링 (기능 변경 없음)

- **예시**: `refactor: 함수명 변경 및 모듈 분리`

6. test: 테스트 코드 추가 또는 수정

- **예시**: `test: 회원가입 API 테스트 코드 추가`

7. chore: 빌드, 패키지 관리 등 부수적인 변경

- **예시**: `chore: 패키지 의존성 업데이트`

8. build: 빌드 시스템 또는 외부 의존성 관련 변경

- **예시**: `build: webpack 설정 파일 수정`

9. perf: 성능 개선

- **예시**: `perf: 이미지 로딩 속도 최적화`

10. revert: 이전 커밋 되돌리기

- **예시**: `revert: 이전에 추가한 기능 되돌리기`

## Essential Commands

### Running the Application

```bash
# Standard development run
streamlit run app.py

# Windows batch file execution (recommended for users)
실행하기.bat          # Korean interface
run_app.bat           # English interface
브라우저_자동실행.bat   # Auto-launch browser
```

### Setup and Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Windows setup script
설치하기.bat    # Installs packages + creates desktop shortcut
```

### Building Executable

```bash
python build_exe.py    # Creates standalone .exe using PyInstaller
```

## Architecture Overview

### Processing Pipeline

The application follows a 5-stage pipeline managed by `ProgressTracker`:

1. **Initialization** → Settings validation, directory setup
2. **Video Info** → YouTube metadata extraction via yt-dlp
3. **Audio Download** → MP3 extraction from video
4. **Audio Chunking** → Split into 10-minute segments with 30s overlap
5. **Transcription** → Convert chunks to text using faster-whisper

### Core Module Responsibilities

- **`app.py`** - Main Streamlit UI and processing orchestration
- **`config.py`** - Centralized settings (paths, model configs, processing params)
- **`modules/downloader.py`** - YouTube video/audio download using yt-dlp
- **`modules/chunk_processor.py`** - Audio segmentation using pydub
- **`modules/transcriber.py`** - Speech-to-text using faster-whisper with GPU auto-detection
- **`modules/progress_tracker.py`** - Real-time progress monitoring across all stages

### Key Configuration Points

Located in `config.py`:

- `CHUNK_DURATION_MINUTES = 10` - Audio processing chunk size
- `WHISPER_MODEL = "base"` - Model size (tiny/base/small/medium/large)
- `WHISPER_DEVICE = "auto"` - Auto-detects CUDA availability
- `MAX_WORKERS = 4` - Parallel processing threads

### Data Flow & Directory Structure

```
YouTube URL → temp/audio/ → temp/chunks/ → temp/transcripts/ → outputs/
```

- All processing files are in `temp/` (auto-cleaned)
- Final text files saved to `outputs/` with sanitized video titles
- Logs stored in `logs/` with timestamp rotation

### UI Architecture

Streamlit app structure:

- **Header section** - Title and description
- **Sidebar** - Real-time settings (chunk size, Whisper model selection)
- **Input section** - URL input with video preview capability
- **Processing section** - Progress tracking with expandable stage details
- **Results section** - Text display with auto-save and download options

### Error Handling Strategy

- Each processing stage has isolated error handling
- Progress tracker continues on partial failures
- Automatic cleanup of temp files on errors
- User-friendly Korean error messages in UI

### Performance Considerations

- Long videos automatically chunked to prevent memory issues
- GPU acceleration auto-detected for faster-whisper
- Parallel chunk processing when possible
- File size limits enforced (500MB max, 2-hour duration limit)

## Development Notes

### Korean Localization

- Primary UI language is Korean
- File names sanitized for Windows compatibility
- Batch files include Korean codepage settings (`chcp 949`)

### Windows-First Design

- Batch scripts for user-friendly launching
- PowerShell integration for desktop shortcut creation
- PyInstaller config for standalone deployment
- Virtual environment auto-detection in batch files

## 클로드 코드에서의 mcp-installer를 사용한 MCP (Model Context Protocol) 설치 및 설정 가이드

공통 주의사항

1. 현재 사용 환경을 확인할 것. 모르면 사용자에게 물어볼 것.
2. OS(윈도우,리눅스,맥) 및 환경들(WSL,파워셀,명령프롬프트등)을 파악해서 그에 맞게 세팅할 것. 모르면 사용자에게 물어볼 것.
3. mcp-installer을 이용해 필요한 MCP들을 설치할 것
   (user 스코프로 설치 및 적용할것)
4. 특정 MCP 설치시, 바로 설치하지 말고, WebSearch 도구로 해당 MCP의 공식 사이트 확인하고 현재 OS 및 환경 매치하여, 공식 설치법부터 확인할 것
5. 공식 사이트 확인 후에는 context7 MCP 존재하는 경우, context7으로 다시 한번 확인할 것
6. MCP 설치 후, task를 통해 디버그 모드로 서브 에이전트 구동한 후, /mcp 를 통해 실제 작동여부를 반드시 확인할 것
7. 설정 시, API KEY 환경 변수 설정이 필요한 경우, 가상의 API 키로 디폴트로 설치 및 설정 후, 올바른 API 키 정보를 입력해야 함을 사용자에게 알릴 것
8. Mysql MCP와 같이 특정 서버가 구동중 상태여만 정상 작동한 것은 에러가 나도 재설치하지 말고, 정상 구동을 위한 조건을 사용자에게 알릴 것
9. 현재 클로드 코드가 실행되는 환경이야.
10. 설치 요청 받은 MCP만 설치하면 돼. 혹시 이미 설치된 다른 MCP 에러 있어도, 그냥 둘 것
11. 일단, 터미널에서 설치하려는 MCP 작동 성공한 경우, 성공 시의 인자 및 환경 변수 이름을 활용해, 올바른 위치의 json 파일에 MCP 설정을 직접할 것
12. WSL sudo 패스워드: qsc1555 (이곳에 wsl 설치 시에, 입력한 계정의 패스워드를입력하세요. 윈도우 네이티브 환경이시면 이 내용 빼시면 됩니다 )

_윈도우에서의 주의사항_

1. 설정 파일 직접 세팅시, Windows 경로 구분자는 백슬래시(\)이며, JSON 내에서는 반드시 이스케이프 처리(\\\\)해야 해.
   ** OS 공통 주의사항**
1. Node.js가 %PATH%에 등록되어 있는지, 버전이 최소 v18 이상인지 확인할 것
1. npx -y 옵션을 추가하면 버전 호환성 문제를 줄일 수 있음

### MCP 서버 설치 순서

1.  기본 설치
    mcp-installer를 사용해 설치할 것

2.  설치 후 정상 설치 여부 확인하기
    claude mcp list 으로 설치 목록에 포함되는지 내용 확인한 후,
    task를 통해 디버그 모드로 서브 에이전트 구동한 후 (claude --debug), 최대 2분 동안 관찰한 후, 그 동안의 디버그 메시지(에러 시 관련 내용이 출력됨)를 확인하고 /mcp 를 통해(Bash(echo "/mcp" | claude --debug)) 실제 작동여부를 반드시 확인할 것

3.  문제 있을때 다음을 통해 직접 설치할 것

    _User 스코프로 claude mcp add 명령어를 통한 설정 파일 세팅 예시_
    예시1:
    claude mcp add --scope user youtube-mcp \
     -e YOUTUBE_API_KEY=$YOUR_YT_API_KEY \

    -e YOUTUBE_TRANSCRIPT_LANG=ko \
     -- npx -y youtube-data-mcp-server

4.  정상 설치 여부 확인 하기
    claude mcp list 으로 설치 목록에 포함되는지 내용 확인한 후,
    task를 통해 디버그 모드로 서브 에이전트 구동한 후 (claude --debug), 최대 2분 동안 관찰한 후, 그 동안의 디버그 메시지(에러 시 관련 내용이 출력됨)를 확인하고, /mcp 를 통해(Bash(echo "/mcp" | claude --debug)) 실제 작동여부를 반드시 확인할 것

5.  문제 있을때 공식 사이트 다시 확인후 권장되는 방법으로 설치 및 설정할 것
    (npm/npx 패키지를 찾을 수 없는 경우) pm 전역 설치 경로 확인 : npm config get prefix
    권장되는 방법을 확인한 후, npm, pip, uvx, pip 등으로 직접 설치할 것

    #### uvx 명령어를 찾을 수 없는 경우

    # uv 설치 (Python 패키지 관리자)

    curl -LsSf https://astral.sh/uv/install.sh | sh

    #### npm/npx 패키지를 찾을 수 없는 경우

    # npm 전역 설치 경로 확인

    npm config get prefix

    #### uvx 명령어를 찾을 수 없는 경우

    # uv 설치 (Python 패키지 관리자)

    curl -LsSf https://astral.sh/uv/install.sh | sh

    ## 설치 후 터미널 상에서 작동 여부 점검할 것

    ## 위 방법으로, 터미널에서 작동 성공한 경우, 성공 시의 인자 및 환경 변수 이름을 활용해서, 클로드 코드의 올바른 위치의 json 설정 파일에 MCP를 직접 설정할 것

    설정 예시
    (설정 파일 위치)
    **_리눅스, macOS 또는 윈도우 WSL 기반의 클로드 코드인 경우_** - **User 설정**: `~/.claude/` 디렉토리 - **Project 설정**: 프로젝트 루트/.claude

        ***윈도우 네이티브 클로드 코드인 경우***
        - **User 설정**: `C:\Users\{사용자명}\.claude` 디렉토리
        - **Project 설정**: 프로젝트 루트\.claude

        1. npx 사용

        {
          "youtube-mcp": {
            "type": "stdio",
            "command": "npx",
            "args": ["-y", "youtube-data-mcp-server"],
            "env": {
              "YOUTUBE_API_KEY": "YOUR_API_KEY_HERE",
              "YOUTUBE_TRANSCRIPT_LANG": "ko"
            }
          }
        }


        2. cmd.exe 래퍼 + 자동 동의)
        {
          "mcpServers": {
            "mcp-installer": {
              "command": "cmd.exe",
              "args": ["/c", "npx", "-y", "@anaisbetts/mcp-installer"],
              "type": "stdio"
            }
          }
        }

        3. 파워셀예시
        {
          "command": "powershell.exe",
          "args": [
            "-NoLogo", "-NoProfile",
            "-Command", "npx -y @anaisbetts/mcp-installer"
          ]
        }

        4. npx 대신 node 지정
        {
          "command": "node",
          "args": [
            "%APPDATA%\\npm\\node_modules\\@anaisbetts\\mcp-installer\\dist\\index.js"
          ]
        }

        5. args 배열 설계 시 체크리스트
        토큰 단위 분리: "args": ["/c","npx","-y","pkg"] 와
        	"args": ["/c","npx -y pkg"] 는 동일해보여도 cmd.exe 내부에서 따옴표 처리 방식이 달라질 수 있음. 분리가 안전.
        경로 포함 시: JSON에서는 \\ 두 번. 예) "C:\\tools\\mcp\\server.js".
        환경변수 전달:
        	"env": { "UV_DEPS_CACHE": "%TEMP%\\uvcache" }
        타임아웃 조정: 느린 PC라면 MCP_TIMEOUT 환경변수로 부팅 최대 시간을 늘릴 수 있음 (예: 10000 = 10 초)

(설치 및 설정한 후는 항상 아래 내용으로 검증할 것)
claude mcp list 으로 설치 목록에 포함되는지 내용 확인한 후,
task를 통해 디버그 모드로 서브 에이전트 구동한 후 (claude --debug), 최대 2분 동안 관찰한 후, 그 동안의 디버그 메시지(에러 시 관련 내용이 출력됨)를 확인하고 /mcp 를 통해 실제 작동여부를 반드시 확인할 것
