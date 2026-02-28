"""
Qt 서비스 계층용 파이프라인
Streamlit 없이 YouTube → 오디오 다운로드 → 청크 분할 → Whisper 전사 → 텍스트 파일 저장을 수행하는 모듈
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import re
from loguru import logger

from config import config
from .downloader import YouTubeDownloader
from .chunk_processor import ChunkProcessor
from .transcriber import WhisperTranscriber
from .progress_tracker import ProgressTracker, ProcessingStage


class YouTubeToTextService:
    """YouTube URL을 받아 텍스트 파일까지 생성하는 순수 서비스 계층"""

    def __init__(self, progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None) -> None:
        """
        Args:
            progress_callback: ProgressTracker가 생성하는 요약 딕셔너리를
                UI(예: PyQt) 쪽으로 전달하기 위한 콜백.
        """
        self.progress_tracker = ProgressTracker(update_callback=progress_callback)

    def _estimate_processing_time(self, duration_minutes: float) -> timedelta:
        """전체 예상 처리 시간을 대략적으로 계산"""
        # 기존 Streamlit 앱의 단순 추정 로직을 재사용
        download_time = duration_minutes * 0.1
        transcription_time = duration_minutes * 0.3
        total_minutes = max(download_time + transcription_time, 1.0)
        return timedelta(minutes=total_minutes)

    def run(self, url: str) -> Dict[str, Any]:
        """
        전체 파이프라인 실행

        Args:
            url: YouTube 영상 URL

        Returns:
            Dict: 처리 결과
                {
                    "success": bool,
                    "video_info": dict,
                    "transcript": str,
                    "output_file": str | None,
                }
        """
        logger.info(f"YouTubeToTextService 시작: {url}")

        # 로컬 변수 초기화
        downloader: Optional[YouTubeDownloader] = None
        chunk_processor: Optional[ChunkProcessor] = None
        transcriber: Optional[WhisperTranscriber] = None
        audio_file: Optional[Path] = None
        chunks: list[Path] = []
        full_transcript: str = ""
        video_info: Optional[Dict[str, Any]] = None
        output_path: Optional[Path] = None

        # ProgressTracker 초기화
        self.progress_tracker.reset()

        try:
            # 1) 초기화 단계
            self.progress_tracker.start_stage(ProcessingStage.INITIALIZATION)
            config.validate_settings()
            self.progress_tracker.complete_stage(ProcessingStage.INITIALIZATION, True)

            # 2) 영상 정보 수집
            self.progress_tracker.start_stage(ProcessingStage.VIDEO_INFO)
            downloader = YouTubeDownloader()
            video_info = downloader.get_video_metadata(url)
            if not video_info:
                raise RuntimeError("영상 정보를 가져올 수 없습니다.")
            self.progress_tracker.complete_stage(ProcessingStage.VIDEO_INFO, True)

            duration_min = (video_info.get("duration") or 0) / 60
            estimated_total = self._estimate_processing_time(duration_min or 30)
            self.progress_tracker.start_processing(estimated_total)

            # 3) 오디오 다운로드
            self.progress_tracker.start_stage(ProcessingStage.DOWNLOAD)
            # 다운로드 진행률은 DOWNLOAD 단계에 매핑
            downloader = YouTubeDownloader(
                progress_callback=self.progress_tracker.create_progress_callback(ProcessingStage.DOWNLOAD)
            )
            audio_file = downloader.download_audio(url, config.AUDIO_DIR)
            if not audio_file:
                raise RuntimeError("오디오 다운로드에 실패했습니다.")
            self.progress_tracker.complete_stage(ProcessingStage.DOWNLOAD, True)

            # 4) 오디오 청크 분할
            self.progress_tracker.start_stage(ProcessingStage.AUDIO_SPLIT)
            chunk_processor = ChunkProcessor()
            chunks = chunk_processor.split_audio(audio_file, config.CHUNKS_DIR)
            if not chunks:
                raise RuntimeError("오디오 청크를 생성하지 못했습니다.")
            self.progress_tracker.complete_stage(ProcessingStage.AUDIO_SPLIT, True)

            # 5) 청크 전사
            self.progress_tracker.start_stage(
                ProcessingStage.TRANSCRIPTION,
                total_items=len(chunks),
            )
            transcriber = WhisperTranscriber(
                progress_callback=self.progress_tracker.create_progress_callback(ProcessingStage.TRANSCRIPTION)
            )
            transcripts = transcriber.transcribe_chunks(chunks)
            full_transcript = transcriber.combine_chunk_transcripts(transcripts)
            if not full_transcript:
                raise RuntimeError("전사 결과가 비어 있습니다.")
            self.progress_tracker.complete_stage(ProcessingStage.TRANSCRIPTION, True)

            # 6) 요약/Notion 단계는 1차 PyQt 버전에서 실제 기능은 생략하되,
            #    진행률 100% 계산을 위해 성공 상태로만 마킹
            self.progress_tracker.complete_stage(ProcessingStage.SUMMARIZATION, True)
            self.progress_tracker.complete_stage(ProcessingStage.NOTION_WRITING, True)

            # 7) 텍스트 파일 저장
            output_path = self._save_transcript_file(video_info, full_transcript)

            # 전체 처리 완료
            self.progress_tracker.complete_processing(True)

            # 청크/다운로드 파일 정리
            if chunk_processor:
                chunk_processor.cleanup_chunks(config.CHUNKS_DIR)
            if downloader:
                downloader.cleanup_downloads(config.AUDIO_DIR)

            logger.success("YouTubeToTextService 완료")

            return {
                "success": True,
                "video_info": video_info,
                "transcript": full_transcript,
                "output_file": str(output_path) if output_path else None,
            }

        except Exception as e:
            logger.error(f"YouTubeToTextService 실행 중 오류: {e}")

            # 진행 단계 상태 업데이트
            if self.progress_tracker.current_stage:
                self.progress_tracker.complete_stage(
                    self.progress_tracker.current_stage,
                    success=False,
                    error_message=str(e),
                )
            self.progress_tracker.complete_processing(False)

            # 예외를 상위(UI)로 전달하여 메시지 박스 등에서 처리
            raise

    def _save_transcript_file(self, video_info: Dict[str, Any], transcript: str) -> Path:
        """config.OUTPUTS_DIR에 텍스트 파일 저장"""
        output_dir = config.OUTPUTS_DIR
        output_dir.mkdir(parents=True, exist_ok=True)

        title = video_info.get("title") or "untitled"
        uploader = video_info.get("uploader") or ""
        duration = (video_info.get("duration") or 0) / 60
        url = video_info.get("original_url") or video_info.get("webpage_url") or ""

        safe_title = self._sanitize_filename(title)
        file_path = output_dir / f"{safe_title}.txt"

        from datetime import datetime

        file_content = f"""YouTube 영상 텍스트 변환 결과
=============================================

제목: {title}
채널: {uploader}
영상 길이: {duration:.1f}분
URL: {url}
변환 일시: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

=============================================

{transcript}
"""

        file_path.write_text(file_content, encoding="utf-8")
        logger.info(f"전사 텍스트 파일 저장: {file_path}")
        return file_path

    def _sanitize_filename(self, filename: str) -> str:
        """파일명에서 특수문자 제거 (Windows 안전)"""
        # 파일명으로 사용할 수 없는 문자들 제거
        safe_name = re.sub(r'[<>:"/\\\\|?*]', "", filename)
        # 연속된 공백을 하나로 줄이고, 앞뒤 공백 제거
        safe_name = re.sub(r"\\s+", " ", safe_name).strip()
        # 너무 긴 파일명 제한 (200자)
        if len(safe_name) > 200:
            safe_name = safe_name[:200]
        return safe_name

