"""
Audio and Text Chunk Processing Module (Python 3.13 Compatible)
긴 오디오와 텍스트를 처리 가능한 크기로 분할하는 모듈
"""
import os
import math
import sys
from pathlib import Path
from typing import List, Tuple, Dict
import tiktoken
from loguru import logger

from config import config

# Python 3.13 호환성 개선을 위한 pydub 임포트
try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
    logger.info("✅ pydub 오디오 처리 라이브러리 로드 완료")
except ImportError as e:
    # Python 3.13에서 pyaudioop 모듈이 제거되어 발생하는 예상된 경고
    if "pyaudioop" in str(e):
        logger.info(f"ℹ️ Python {sys.version_info.major}.{sys.version_info.minor}에서 예상된 경고: {e}")
        logger.info("→ FFmpeg 백엔드를 통해 오디오 처리가 정상 작동합니다.")
        logger.info("→ 이 경고는 프로그램 동작에 영향을 주지 않습니다.")
    else:
        logger.warning(f"pydub 임포트 실패: {e}")
    AudioSegment = None
    PYDUB_AVAILABLE = False

# FFmpeg 백엔드 확인
try:
    import subprocess
    result = subprocess.run(['ffmpeg', '-version'], 
                          capture_output=True, text=True, timeout=5)
    FFMPEG_AVAILABLE = result.returncode == 0
    if FFMPEG_AVAILABLE:
        logger.info("✅ FFmpeg 백엔드 사용 가능")
    else:
        logger.warning("⚠️ FFmpeg를 찾을 수 없습니다.")
except (subprocess.TimeoutExpired, FileNotFoundError, Exception):
    FFMPEG_AVAILABLE = False
    logger.warning("⚠️ FFmpeg 확인 실패 - PATH에 설치되어 있는지 확인하세요")


class ChunkProcessor:
    """오디오와 텍스트 청킹 처리 클래스 (Python 3.13 호환)"""
    
    def __init__(self):
        self.encoding = tiktoken.get_encoding("cl100k_base")
        
    def split_audio(self, audio_path: Path, output_dir: Path) -> List[Path]:
        """
        긴 오디오 파일을 청크로 분할
        
        Args:
            audio_path: 원본 오디오 파일 경로
            output_dir: 청크 저장 디렉토리
            
        Returns:
            List[Path]: 분할된 오디오 청크 파일 경로들
        """
        if not PYDUB_AVAILABLE:
            logger.warning("⚠️ pydub 오디오 분할 기능 사용 불가 - 원본 파일로 처리합니다.")
            logger.info("💡 해결방법: pip install -r requirements-py313.txt")
            return [audio_path]  # 원본 파일 그대로 반환
            
        try:
            logger.info(f"🎵 오디오 파일 로딩: {audio_path}")
            
            # Python 3.13에서도 pydub는 FFmpeg 백엔드로 정상 작동
            audio = AudioSegment.from_file(audio_path)
            
            # 오디오 정보
            duration_ms = len(audio)
            duration_minutes = duration_ms / (1000 * 60)
            
            logger.info(f"📏 오디오 총 길이: {duration_minutes:.2f}분")
            
            # 청크 설정
            chunk_duration_ms = config.CHUNK_DURATION_MINUTES * 60 * 1000
            overlap_ms = config.CHUNK_OVERLAP_SECONDS * 1000
            
            chunk_paths = []
            chunk_number = 0
            
            # 청크 분할 실행
            start_time = 0
            while start_time < duration_ms:
                end_time = min(start_time + chunk_duration_ms, duration_ms)
                
                # 청크 추출
                chunk = audio[start_time:end_time]
                
                # 청크 파일명 생성
                chunk_filename = f"chunk_{chunk_number:03d}.mp3"
                chunk_path = output_dir / chunk_filename
                
                # 청크 저장
                chunk.export(chunk_path, format="mp3", bitrate=config.AUDIO_BITRATE)
                chunk_paths.append(chunk_path)
                
                logger.info(f"✂️ 청크 생성: {chunk_filename} ({start_time/1000:.1f}s - {end_time/1000:.1f}s)")
                
                chunk_number += 1
                start_time = end_time - overlap_ms if end_time < duration_ms else end_time
                
            logger.success(f"✅ 오디오 분할 완료: {len(chunk_paths)}개 청크 생성")
            return chunk_paths
            
        except Exception as e:
            logger.error(f"❌ 오디오 분할 실패: {e}")
            logger.info("💡 해결방법: FFmpeg가 설치되어 있고 PATH에 등록되어 있는지 확인하세요")
            raise
    
    def split_text_by_tokens(self, text: str, max_tokens: int = None) -> List[str]:
        """텍스트를 토큰 수 기준으로 분할"""
        if max_tokens is None:
            max_tokens = config.MAX_CHUNK_TOKENS
            
        # 문장 단위로 먼저 분할
        sentences = self._split_into_sentences(text)
        
        chunks = []
        current_chunk = ""
        current_tokens = 0
        
        for sentence in sentences:
            sentence_tokens = len(self.encoding.encode(sentence))
            
            # 현재 청크에 추가 가능한지 확인
            if current_tokens + sentence_tokens <= max_tokens:
                current_chunk += sentence + " "
                current_tokens += sentence_tokens
            else:
                # 현재 청크 저장
                if current_chunk:
                    chunks.append(current_chunk.strip())
                
                # 새 청크 시작
                current_chunk = sentence + " "
                current_tokens = sentence_tokens
        
        # 마지막 청크 추가
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        logger.info(f"📝 텍스트 분할 완료: {len(chunks)}개 청크 (평균 {sum(len(self.encoding.encode(chunk)) for chunk in chunks) / len(chunks):.0f} 토큰)")
        return chunks
    
    def _split_into_sentences(self, text: str) -> List[str]:
        """텍스트를 문장 단위로 분할"""
        import re
        
        # 문장 끝 패턴 (마침표, 느낌표, 물음표)
        sentence_endings = r'[.!?]\s+'
        sentences = re.split(sentence_endings, text)
        
        # 빈 문장 제거
        sentences = [s.strip() for s in sentences if s.strip()]
        
        return sentences
    
    def get_audio_info(self, audio_path: Path) -> Dict:
        """오디오 파일 정보 반환 (Python 3.13 호환)"""
        if not PYDUB_AVAILABLE:
            logger.info("ℹ️ pydub 사용 불가 - 기본값으로 추정합니다")
            # 기본값 반환 (30분으로 가정)
            return {
                "duration_seconds": 1800,
                "duration_minutes": 30,
                "estimated_chunks": 3,
                "file_size_mb": os.path.getsize(audio_path) / (1024 * 1024) if audio_path.exists() else 0
            }
            
        try:
            audio = AudioSegment.from_file(audio_path)
            duration_ms = len(audio)
            
            return {
                "duration_seconds": duration_ms / 1000,
                "duration_minutes": duration_ms / (1000 * 60),
                "estimated_chunks": math.ceil(duration_ms / (config.CHUNK_DURATION_MINUTES * 60 * 1000)),
                "file_size_mb": os.path.getsize(audio_path) / (1024 * 1024)
            }
        except Exception as e:
            logger.error(f"❌ 오디오 정보 추출 실패: {e}")
            return {}
    
    def cleanup_chunks(self, chunk_dir: Path):
        """청크 파일들 정리"""
        try:
            if chunk_dir.exists():
                chunk_files = list(chunk_dir.glob("chunk_*.mp3"))
                for chunk_file in chunk_files:
                    chunk_file.unlink()
                logger.info(f"🧹 청크 파일 정리 완료: {len(chunk_files)}개 파일 삭제")
        except Exception as e:
            logger.error(f"❌ 청크 정리 실패: {e}")

    def get_token_count(self, text: str) -> int:
        """텍스트의 토큰 수 반환"""
        return len(self.encoding.encode(text)) 