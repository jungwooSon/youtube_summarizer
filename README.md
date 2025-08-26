# 🎥 YouTube 영상 텍스트 변환기

유튜브 영상의 오디오를 추출하여 AI가 자동으로 텍스트로 변환해주는 웹 애플리케이션입니다.

**긴 강의 영상(1시간 이상)도 안정적으로 처리 가능! OpenAI API 없이도 사용 가능!**

## ✨ 주요 기능

- 🎯 **유튜브 링크만으로 간편 사용**: URL 입력 후 클릭 한 번으로 완료
- 🚀 **긴 영상 최적화**: 1시간 이상 강의도 청크 단위로 안정적 처리
- 🧠 **고정밀 음성 인식**: faster-whisper로 정확한 텍스트 변환
- 📊 **실시간 진행률 표시**: 각 단계별 처리 상황 실시간 모니터링
- 💾 **자동 파일 저장**: 영상 제목으로 텍스트 파일 자동 저장
- 🌐 **직관적인 웹 인터페이스**: Streamlit 기반 사용자 친화적 UI
- 💰 **무료 사용**: OpenAI API 없이도 모든 기능 사용 가능

## 🛠️ 기술 스택

- **프론트엔드**: Streamlit
- **오디오 추출**: yt-dlp
- **음성 인식**: faster-whisper (로컬 실행)
- **언어**: Python 3.8+

## 📋 시스템 요구사항

### 필수 요구사항

- Python 3.8 이상
- Windows 10/11 (현재 버전 기준)
- 인터넷 연결 (유튜브 다운로드용)

### 권장 하드웨어

- **RAM**: 8GB 이상 (긴 영상 처리 시)
- **저장공간**: 2GB 이상 여유 공간
- **GPU**: CUDA 호환 GPU (선택사항, 전사 속도 향상)

## 🚀 설치 및 실행

### 1. 저장소 클론 및 이동

```bash
git clone <repository-url>
cd youtube_summarizer
```

### 2. 패키지 설치

```bash
pip install -r requirements.txt
```

### 3. 애플리케이션 실행

```bash
streamlit run app.py
```

브라우저에서 `http://localhost:8501`로 접속하여 사용하세요.

## 📖 사용법

### 1. 기본 사용법

1. 웹 브라우저에서 애플리케이션 접속
2. 유튜브 영상 URL 입력
3. '미리보기' 버튼으로 영상 정보 확인 (선택사항)
4. '변환 시작' 버튼 클릭
5. 처리 완료까지 대기 (진행률 표시)
6. 텍스트 파일 자동 저장 및 다운로드

### 2. 지원 영상 형식

- **길이**: 최대 2시간
- **언어**: 한국어, 영어 (기타 언어도 부분적 지원)
- **유형**: 강의, 발표, 인터뷰, 토론 등

### 3. 처리 시간 예상

| 영상 길이 | 예상 처리 시간 | 비고                    |
| --------- | -------------- | ----------------------- |
| 10분      | 2-4분          | 요약 단계 제거로 빨라짐 |
| 30분      | 6-10분         |                         |
| 1시간     | 12-18분        | 청크 단위 병렬 처리     |
| 2시간     | 25-35분        | 최대 지원 길이          |

## ⚙️ 설정 옵션

### 설정 옵션 (config.py)

```python
# Whisper 설정
WHISPER_MODEL="base"            # tiny, base, small, medium, large
WHISPER_DEVICE="auto"           # auto, cpu, cuda

# 오디오 처리 설정
CHUNK_DURATION_MINUTES=10       # 오디오 청크 크기 (분)
MAX_WORKERS=4                   # 병렬 처리 워커 수
```

### 사이드바 설정

- **오디오 청크 크기**: 5-20분 (긴 영상을 나누는 단위)
- **Whisper 모델**: tiny(빠름) ~ large(정확함)

## 📁 프로젝트 구조

```
youtube_summarizer/
├── app.py                    # Streamlit 메인 애플리케이션
├── config.py                # 설정 관리
├── requirements.txt          # 패키지 의존성
├── modules/                 # 핵심 모듈들
│   ├── __init__.py
│   ├── chunk_processor.py   # 오디오/텍스트 청킹
│   ├── downloader.py        # 유튜브 다운로더
│   ├── transcriber.py       # Whisper 전사
│   └── progress_tracker.py  # 진행상황 추적
├── outputs/                 # 변환된 텍스트 파일 (자동 생성)
├── temp/                    # 임시 파일 (자동 생성)
│   ├── audio/              # 다운로드된 오디오
│   ├── chunks/             # 분할된 오디오 청크
│   └── transcripts/        # 전사 중간 결과
├── cache/                   # 캐시 파일 (자동 생성)
├── logs/                    # 로그 파일 (자동 생성)
└── README.md               # 프로젝트 문서
```

## 🔧 고급 사용법

### 1. 처리 과정 상세

```
1. 초기화 (5%) - 설정 검증 및 환경 준비
2. 영상 정보 수집 (5%) - 메타데이터 추출
3. 오디오 다운로드 (20%) - yt-dlp로 MP3 추출
4. 오디오 분할 (10%) - 10분 단위 청크로 분할
5. 음성 인식 (60%) - Whisper로 텍스트 변환
```

### 2. GPU 가속 (선택사항)

CUDA 호환 GPU가 있는 경우 자동으로 감지하여 Whisper 처리 속도가 크게 향상됩니다.

### 3. 배치 처리

여러 영상을 연속으로 처리할 때는 각 영상 완료 후 "초기화" 버튼을 눌러 메모리를 정리하세요.

## 🧪 테스트용 샘플 영상

다음과 같은 유형의 영상으로 테스트해보세요:

- **TED 강연** (10-20분): 명확한 발음, 체계적 구성
- **교육용 콘텐츠** (30분-1시간): 강의식 설명
- **인터뷰/대담** (1-2시간): 대화형 콘텐츠

## 🔧 문제해결

### 자주 발생하는 오류들

#### 1. "faster-whisper가 설치되지 않았습니다"

```bash
pip install faster-whisper
```

#### 2. "영상이 너무 깁니다"

- 2시간 이하 영상만 지원됩니다
- 긴 영상은 여러 부분으로 나누어 처리하세요

#### 3. 메모리 부족 오류

- 청크 크기를 5분으로 줄여보세요
- 다른 프로그램을 종료하여 메모리를 확보하세요

### 성능 최적화 팁

1. **GPU 사용**: CUDA 설치로 전사 속도 향상
2. **청크 크기 조정**: 메모리에 따라 5-15분으로 조정
3. **Whisper 모델**: 정확도 vs 속도에 따라 선택
   - 빠름: tiny, base
   - 균형: small
   - 정확: medium, large

## 📊 비용 정보

### OpenAI API 사용량 (예상)

- **10분 영상**: 약 $0.05-0.10
- **1시간 영상**: 약 $0.30-0.60
- **2시간 영상**: 약 $0.60-1.20

_실제 비용은 텍스트 길이와 요약 복잡도에 따라 달라질 수 있습니다._

## 🤝 기여하기

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📝 라이선스

이 프로젝트는 MIT 라이선스 하에 배포됩니다. 자세한 내용은 `LICENSE` 파일을 참조하세요.

## 📞 지원 및 문의

- **이슈 리포트**: GitHub Issues
- **기능 요청**: GitHub Discussions
- **문서**: 이 README 파일

---

**Made with ❤️ for better learning and productivity**

## 🔍 **1단계: 디버깅 정보 확인**

1. **브라우저에서 F5키**로 새로고침
2. **터미널 창을 확인**하면 다음과 같은 디버깅 정보가 나타날 것입니다:
   ```
   [DEBUG] .env 파일 경로: O:\youtube_summarizer\.env
   [DEBUG] .env 파일 존재 여부: True/False
   [DEBUG] .env 파일 내용: ...
   [DEBUG] 환경변수에서 읽은 OPENAI_API_KEY: ...
   ```

이 정보를 확인해주세요!

## 🛠️ **2단계: 임시 해결책 (즉시 작동)**

`.env` 파일 문제를 우회해서 **config.py에 직접 설정**하는 방법:

```

```
