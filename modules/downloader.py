"""
YouTube Video Audio Downloader Module
yt-dlp를 사용하여 유튜브 영상에서 오디오를 추출하는 모듈
"""
import yt_dlp
import os
import re
from pathlib import Path
from typing import Optional, Dict, Callable
from loguru import logger
import time

from config import config


class YouTubeDownloader:
    """유튜브 영상 오디오 다운로더 클래스"""
    
    def __init__(self, progress_callback: Optional[Callable] = None):
        self.progress_callback = progress_callback
        
    def download_audio(self, url: str, output_dir: Path) -> Optional[Path]:
        """
        유튜브 영상에서 오디오 추출
        
        Args:
            url: 유튜브 영상 URL
            output_dir: 오디오 저장 디렉토리
            
        Returns:
            Optional[Path]: 다운로드된 오디오 파일 경로
        """
        try:
            # URL 유효성 검사
            if not self._is_valid_youtube_url(url):
                raise ValueError("유효하지 않은 유튜브 URL입니다.")
            
            logger.info(f"유튜브 영상 정보 수집 중: {url}")
            
            # 비디오 정보 먼저 가져오기
            info = self._get_video_info(url)
            if not info:
                raise ValueError("영상 정보를 가져올 수 없습니다.")
            
            # 파일 크기 확인
            duration = info.get('duration', 0)
            if duration > 7200:  # 2시간 제한
                raise ValueError(f"영상이 너무 깁니다 ({duration/3600:.1f}시간). 2시간 이하 영상만 지원합니다.")
            
            # 안전한 파일명 생성
            title = self._sanitize_filename(info.get('title', 'unknown'))
            video_id = info.get('id', 'unknown')
            filename = f"{title}_{video_id}.%(ext)s"
            
            # yt-dlp 옵션 설정
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': str(output_dir / filename),
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '128',
                }],
                'writeinfojson': False,
                'writesubtitles': False,
                'writeautomaticsub': False,
                'ignoreerrors': True,
                'no_warnings': True,
                'progress_hooks': [self._progress_hook] if self.progress_callback else [],
            }
            
            # 다운로드 실행
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                logger.info(f"오디오 다운로드 시작: {info['title']}")
                ydl.download([url])
            
            # 다운로드된 파일 찾기
            audio_file = self._find_downloaded_file(output_dir, video_id, title)
            
            if audio_file and audio_file.exists():
                logger.success(f"오디오 다운로드 완료: {audio_file.name}")
                return audio_file
            else:
                raise FileNotFoundError("다운로드된 파일을 찾을 수 없습니다.")
                
        except Exception as e:
            logger.error(f"다운로드 실패: {e}")
            return None
    
    def _get_video_info(self, url: str) -> Optional[Dict]:
        """비디오 정보 수집"""
        try:
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                
                # 썸네일 URL 추출 (최고 품질 우선)
                thumbnail_url = self._get_best_thumbnail(info.get('thumbnails', []))
                
                return {
                    'title': info.get('title', ''),
                    'duration': info.get('duration', 0),
                    'id': info.get('id', ''),
                    'uploader': info.get('uploader', ''),
                    'upload_date': info.get('upload_date', ''),
                    'view_count': info.get('view_count', 0),
                    'description': info.get('description', '')[:500] + '...' if info.get('description') else '',
                    'thumbnail': thumbnail_url,
                    'webpage_url': info.get('webpage_url', ''),
                    'original_url': url
                }
                
        except Exception as e:
            logger.error(f"비디오 정보 수집 실패: {e}")
            return None
    
    def _get_best_thumbnail(self, thumbnails: list) -> Optional[str]:
        """최고 품질의 썸네일 URL 선택"""
        if not thumbnails:
            return None
        
        # 해상도별 우선순위 정의 (높은 순)
        priority_resolutions = [
            'maxresdefault',  # 최고 품질 (1920x1080)
            'sddefault',      # 표준 품질 (640x480)
            'hqdefault',      # 고품질 (480x360)
            'mqdefault',      # 중간품질 (320x180)
            'default'         # 기본 품질 (120x90)
        ]
        
        # 우선순위대로 썸네일 찾기
        for resolution in priority_resolutions:
            for thumbnail in thumbnails:
                thumbnail_id = thumbnail.get('id', '')
                if resolution in thumbnail_id:
                    return thumbnail.get('url')
        
        # 우선순위에 없으면 가장 큰 해상도 선택
        if thumbnails:
            best_thumbnail = max(
                thumbnails, 
                key=lambda x: (x.get('width', 0) * x.get('height', 0))
            )
            return best_thumbnail.get('url')
        
        return None
    
    def _is_valid_youtube_url(self, url: str) -> bool:
        """유튜브 URL 유효성 검사"""
        youtube_patterns = [
            r'(?:https?://)?(?:www\.)?youtube\.com/watch\?v=[\w-]+',
            r'(?:https?://)?(?:www\.)?youtu\.be/[\w-]+',
            r'(?:https?://)?(?:www\.)?youtube\.com/embed/[\w-]+',
        ]
        
        return any(re.match(pattern, url) for pattern in youtube_patterns)
    
    def _sanitize_filename(self, filename: str) -> str:
        """파일명에서 특수문자 제거"""
        # Windows에서 사용할 수 없는 문자 제거
        invalid_chars = r'[<>:"/\\|?*]'
        sanitized = re.sub(invalid_chars, '_', filename)
        
        # 길이 제한 (100자)
        if len(sanitized) > 100:
            sanitized = sanitized[:100]
        
        return sanitized
    
    def _find_downloaded_file(self, output_dir: Path, video_id: str, title: str) -> Optional[Path]:
        """다운로드된 파일 찾기"""
        # 가능한 파일명 패턴들
        patterns = [
            f"*{video_id}*.mp3",
            f"{self._sanitize_filename(title)}_*.mp3",
            "*.mp3"
        ]
        
        for pattern in patterns:
            files = list(output_dir.glob(pattern))
            if files:
                # 가장 최근 파일 반환
                return max(files, key=lambda f: f.stat().st_mtime)
        
        return None
    
    def _progress_hook(self, d):
        """다운로드 진행상황 콜백"""
        if self.progress_callback and d['status'] == 'downloading':
            try:
                if 'total_bytes' in d:
                    percentage = (d['downloaded_bytes'] / d['total_bytes']) * 100
                elif 'total_bytes_estimate' in d:
                    percentage = (d['downloaded_bytes'] / d['total_bytes_estimate']) * 100
                else:
                    percentage = 0
                
                self.progress_callback('download', percentage)
            except:
                pass
    
    def get_video_metadata(self, url: str) -> Optional[Dict]:
        """비디오 메타데이터만 가져오기 (다운로드 없이)"""
        return self._get_video_info(url)
    
    def cleanup_downloads(self, output_dir: Path, keep_latest: int = 1):
        """다운로드 디렉토리 정리"""
        try:
            mp3_files = list(output_dir.glob("*.mp3"))
            if len(mp3_files) > keep_latest:
                # 수정 시간 기준으로 정렬
                mp3_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
                
                # 오래된 파일들 삭제
                for old_file in mp3_files[keep_latest:]:
                    old_file.unlink()
                    logger.info(f"오래된 파일 삭제: {old_file.name}")
                    
        except Exception as e:
            logger.error(f"파일 정리 실패: {e}")
            
    @staticmethod
    def extract_video_id(url: str) -> Optional[str]:
        """URL에서 비디오 ID 추출"""
        patterns = [
            r'(?:v=|/)([a-zA-Z0-9_-]{11})',
            r'youtu\.be/([a-zA-Z0-9_-]{11})',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        
        return None 