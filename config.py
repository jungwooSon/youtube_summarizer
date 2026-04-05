"""
YouTube Summarizer - Configuration Settings
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


def _get_base_dir() -> Path:
    """PyInstaller로 빌드된 exe일 때는 설치(실행) 위치 기준, 아니면 프로젝트 루트."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


def _get_writable_root() -> Path:
    """쓰기 가능한 루트: frozen일 때는 LOCALAPPDATA 사용(관리자 권한 불필요)."""
    if getattr(sys, "frozen", False):
        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            root = Path(local_app) / "YouTube_텍스트_변환기"
            root.mkdir(parents=True, exist_ok=True)
            return root
    return _get_base_dir()


class Config:
    """Application configuration settings"""

    # Project paths (frozen 시 exe 위치 또는 프로젝트 루트)
    BASE_DIR = _get_base_dir()
    # 쓰기 가능한 디렉터리 루트 (frozen 시 LOCALAPPDATA 사용)
    _WRITABLE_ROOT = _get_writable_root()

    TEMP_DIR = _WRITABLE_ROOT / "temp"
    AUDIO_DIR = TEMP_DIR / "audio"
    CHUNKS_DIR = TEMP_DIR / "chunks"
    TRANSCRIPTS_DIR = TEMP_DIR / "transcripts"
    CACHE_DIR = _WRITABLE_ROOT / "cache"
    LOGS_DIR = _WRITABLE_ROOT / "logs"
    OUTPUTS_DIR = _WRITABLE_ROOT / "outputs"  # 텍스트 파일 저장 디렉토리
    
    # OpenAI Settings
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = "gpt-3.5-turbo"
    MAX_TOKENS_PER_REQUEST = 4000
    
    # Notion Settings
    NOTION_TOKEN = os.getenv("NOTION_TOKEN", "")
    NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID", "")
    
    # Whisper Settings
    WHISPER_MODEL = "base"
    WHISPER_DEVICE = "auto"  # auto, cpu, cuda
    
    # Audio Processing Settings
    CHUNK_DURATION_MINUTES = 10  # 10분 단위로 분할
    CHUNK_OVERLAP_SECONDS = 30   # 청크 간 30초 오버랩
    AUDIO_FORMAT = "mp3"
    AUDIO_BITRATE = "128k"
    
    # Text Processing Settings
    MAX_CHUNK_TOKENS = 3000
    SUMMARY_MAX_TOKENS = 500
    FINAL_SUMMARY_MAX_TOKENS = 800
    
    # Summarization Format Settings
    SUMMARY_FORMAT_STRUCTURED = "structured"  # 3단계 구조화된 요약
    SUMMARY_FORMAT_NARRATIVE = "narrative"    # 시간 순 내러티브 요약
    DEFAULT_SUMMARY_FORMAT = SUMMARY_FORMAT_STRUCTURED
    
    # Notion Integration Settings
    NOTION_ENABLED = False  # 기본값은 비활성화
    NOTION_CONTENT_MODE_SUMMARY = "summary_only"      # 요약만
    NOTION_CONTENT_MODE_FULL = "full_with_summary"    # 전체 텍스트 + 요약
    DEFAULT_NOTION_CONTENT_MODE = NOTION_CONTENT_MODE_SUMMARY
    
    # Download Settings
    MAX_FILE_SIZE_MB = 500  # 최대 다운로드 파일 크기
    DOWNLOAD_TIMEOUT = 300  # 5분 타임아웃
    
    # Performance Settings
    MAX_WORKERS = 4  # CPU 코어 수에 따라 조정
    
    @classmethod
    def validate_settings(cls):
        """설정 유효성 검사"""
        # 필요한 디렉토리 생성
        for directory in [cls.TEMP_DIR, cls.AUDIO_DIR, cls.CHUNKS_DIR, 
                         cls.TRANSCRIPTS_DIR, cls.CACHE_DIR, cls.LOGS_DIR, cls.OUTPUTS_DIR]:
            directory.mkdir(parents=True, exist_ok=True)
        
        return True
    
    @classmethod
    def validate_notion_settings(cls, token: str = None, database_id: str = None) -> dict:
        """
        Notion 설정 유효성 검사
        
        Args:
            token: Notion Integration Token (optional, uses env var if not provided)
            database_id: Notion Database ID (optional, uses env var if not provided)
            
        Returns:
            dict: 검증 결과 (status, message, details)
        """
        # 사용할 토큰과 데이터베이스 ID 결정
        notion_token = token or cls.NOTION_TOKEN
        notion_db_id = database_id or cls.NOTION_DATABASE_ID
        
        if not notion_token:
            return {
                "status": "error",
                "message": "Notion Integration Token이 설정되지 않았습니다.",
                "details": "환경변수 NOTION_TOKEN을 설정하거나 UI에서 토큰을 입력해주세요."
            }
        
        if not notion_db_id:
            return {
                "status": "error", 
                "message": "Notion Database ID가 설정되지 않았습니다.",
                "details": "환경변수 NOTION_DATABASE_ID를 설정하거나 UI에서 데이터베이스 ID를 입력해주세요."
            }
        
        # 토큰 형식 기본 검증
        if not notion_token.startswith("secret_"):
            return {
                "status": "warning",
                "message": "Notion 토큰 형식이 올바르지 않을 수 있습니다.",
                "details": "Notion Integration Token은 일반적으로 'secret_'으로 시작합니다."
            }
        
        # 데이터베이스 ID 형식 기본 검증 (32자리 hex)
        if len(notion_db_id.replace("-", "")) != 32:
            return {
                "status": "warning",
                "message": "Notion Database ID 형식이 올바르지 않을 수 있습니다.",
                "details": "Database ID는 32자리 문자열이어야 합니다."
            }
        
        return {
            "status": "success",
            "message": "Notion 설정이 유효합니다.",
            "details": "실제 연결은 Notion API 호출 시 확인됩니다."
        }

# Configuration instance
config = Config() 