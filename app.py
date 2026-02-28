"""
YouTube Video Summarizer - Streamlit Web Application
유튜브 영상 요약 웹 애플리케이션
"""
import streamlit as st
import time
import asyncio
from pathlib import Path
from datetime import datetime, timedelta
import json
from loguru import logger

# 로깅 설정
logger.add("logs/app_{time}.log", rotation="1 day", level="INFO")

# 모듈 임포트
try:
    from config import config
    from modules import (
        ChunkProcessor, YouTubeDownloader, WhisperTranscriber, 
        TextSummarizer, NotionWriter,
        ProgressTracker, ProcessingStage
    )
except ImportError as e:
    st.error(f"모듈 임포트 오류: {e}")
    st.stop()


class YouTubeSummarizerApp:
    """유튜브 요약 앱 메인 클래스"""
    
    def __init__(self):
        self.setup_page_config()
        self.progress_tracker = None
        self.current_video_info = None
        
        # 세션 상태 초기화 (대기열 관리용)
        if "video_queue" not in st.session_state:
            st.session_state.video_queue = []
        if "queue_auto_id" not in st.session_state:
            st.session_state.queue_auto_id = 0
        if "current_queue_index" not in st.session_state:
            st.session_state.current_queue_index = None
        
    def setup_page_config(self):
        """Streamlit 페이지 설정"""
        st.set_page_config(
            page_title="YouTube 영상 텍스트 변환기",
            page_icon="🎥",
            layout="wide",
            initial_sidebar_state="expanded"
        )
        
    def render_header(self):
        """페이지 헤더 렌더링"""
        st.title("🎥 YouTube 영상 텍스트 변환기")
        st.markdown("""
        **긴 강의 영상을 텍스트로 변환!** 
        
        유튜브 링크만 입력하면 AI가 영상의 오디오를 추출하여 텍스트로 변환하고, 
        텍스트 파일로 저장해드립니다.
        """)
        
    def render_sidebar(self):
        """사이드바 렌더링"""
        st.sidebar.title("⚙️ 설정")
        
        # 시스템 상태 확인
        st.sidebar.success("✅ Whisper STT 모델 사용 가능")
        st.sidebar.info("💡 OpenAI API 없이도 사용 가능합니다")
        
        st.sidebar.markdown("---")
        
        # 처리 설정
        st.sidebar.subheader("🔧 처리 설정")
        
        # 청크 크기 설정
        chunk_duration = st.sidebar.slider(
            "오디오 청크 크기 (분)",
            min_value=5,
            max_value=20,
            value=config.CHUNK_DURATION_MINUTES,
            help="긴 영상을 작은 단위로 나누어 처리합니다."
        )
        
        # Whisper 모델 선택
        whisper_model = st.sidebar.selectbox(
            "Whisper 모델",
            ["tiny", "base", "small", "medium", "large"],
            index=["tiny", "base", "small", "medium", "large"].index(config.WHISPER_MODEL),
            help="큰 모델일수록 정확하지만 느립니다."
        )
        
        # 설정 적용
        if chunk_duration != config.CHUNK_DURATION_MINUTES:
            config.CHUNK_DURATION_MINUTES = chunk_duration
        
        if whisper_model != config.WHISPER_MODEL:
            config.WHISPER_MODEL = whisper_model
            
        st.sidebar.markdown("---")
        
        # 요약 설정
        st.sidebar.subheader("📝 요약 설정")
        
        # 요약 형식 선택
        summary_format = st.sidebar.selectbox(
            "요약 형식",
            ["structured", "narrative"],
            format_func=lambda x: "3단계 구조화 요약" if x == "structured" else "시간 순 내러티브 요약",
            index=0,
            help="구조화: 핵심 주제→아이디어 목록→세부 설명→Q1,Q2,Q3\n내러티브: 영상의 흐름대로 스토리텔링"
        )
        
        # 세션 상태에 저장
        st.session_state.summary_format = summary_format
        
        st.sidebar.markdown("---")
        
        # Notion 통합 설정
        st.sidebar.subheader("📓 Notion 통합")
        
        # Notion 활성화 토글
        notion_enabled = st.sidebar.checkbox(
            "Notion에 자동 저장",
            value=st.session_state.get('notion_enabled', False),
            help="완료 후 자동으로 Notion 페이지를 생성합니다."
        )
        st.session_state.notion_enabled = notion_enabled
        
        if notion_enabled:
            # Notion Integration Token 입력
            notion_token = st.sidebar.text_input(
                "Notion Integration Token",
                type="password",
                value=st.session_state.get('notion_token', ''),
                placeholder="secret_xxxxx...",
                help="Notion Integration에서 발급받은 토큰을 입력하세요."
            )
            st.session_state.notion_token = notion_token
            
            # Notion Database ID 입력
            notion_database_id = st.sidebar.text_input(
                "Notion Database ID",
                value=st.session_state.get('notion_database_id', ''),
                placeholder="xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx",
                help="요약을 저장할 Notion 데이터베이스 ID를 입력하세요."
            )
            st.session_state.notion_database_id = notion_database_id
            
            # 내용 모드 선택
            notion_content_mode = st.sidebar.selectbox(
                "저장할 내용",
                ["summary_only", "full_with_summary"],
                format_func=lambda x: "요약만" if x == "summary_only" else "전체 텍스트 + 요약",
                index=0,
                help="Notion에 저장할 내용의 범위를 선택하세요."
            )
            st.session_state.notion_content_mode = notion_content_mode
            
            # Notion 연결 테스트 버튼
            if notion_token and notion_database_id:
                if st.sidebar.button("🔗 Notion 연결 테스트"):
                    self.test_notion_connection(notion_token, notion_database_id)
            else:
                st.sidebar.warning("⚠️ Token과 Database ID를 입력해주세요.")
        
        st.sidebar.markdown("---")
        
        # 사용법 안내
        st.sidebar.subheader("📖 사용법")
        st.sidebar.markdown("""
        1. 유튜브 영상 URL 입력
        2. 요약 형식 및 Notion 설정
        3. '변환 시작' 버튼 클릭
        4. 처리 완료까지 대기
        5. 텍스트 파일 다운로드
        
        **지원 형식:**
        - 최대 2시간 길이
        - 한국어/영어 음성
        - 강의, 발표, 인터뷰 등
        
        **Notion 연동:**
        - Integration Token 필요
        - Database ID 필요
        - 자동 페이지 생성
        """)
        
    def check_system_status(self) -> dict:
        """시스템 상태 확인"""
        return {
            "whisper": True,  # faster-whisper는 로컬 실행
            "ready": True
        }
    
    def test_notion_connection(self, token: str, database_id: str):
        """Notion 연결 테스트"""
        with st.spinner("Notion 연결을 확인하는 중..."):
            try:
                notion_writer = NotionWriter(token=token, database_id=database_id)
                validation_result = notion_writer.validate_connection()
                
                if validation_result["status"] == "success":
                    st.sidebar.success("✅ Notion 연결 성공!")
                    st.sidebar.info(f"데이터베이스: {validation_result['details'].get('database_title', 'Unknown')}")
                elif validation_result["status"] == "error":
                    st.sidebar.error(f"❌ 연결 실패: {validation_result['message']}")
                    st.sidebar.info(f"상세: {validation_result['details']}")
                else:
                    st.sidebar.warning(f"⚠️ {validation_result['message']}")
                    st.sidebar.info(f"상세: {validation_result['details']}")
                    
            except Exception as e:
                st.sidebar.error(f"❌ 연결 테스트 중 오류: {e}")
                logger.error(f"Notion 연결 테스트 오류: {e}")
    
    def render_input_section(self):
        """URL 입력 섹션"""
        st.header("📥 유튜브 영상 입력")
        
        col1, col2 = st.columns([3, 1])
        
        with col1:
            url = st.text_input(
                "유튜브 영상 URL을 입력하세요:",
                placeholder="https://www.youtube.com/watch?v=...",
                help="유튜브 링크를 붙여넣어 주세요."
            )
        
        with col2:
            st.markdown("<br>", unsafe_allow_html=True)  # 버튼 정렬용
            preview_btn = st.button("🔍 미리보기", disabled=not url)
        
        # URL 미리보기
        if preview_btn and url:
            self.show_video_preview(url)
        
        return url
    
    def show_video_preview(self, url: str):
        """영상 미리보기 표시"""
        with st.spinner("영상 정보를 가져오는 중..."):
            try:
                downloader = YouTubeDownloader()
                video_info = downloader.get_video_metadata(url)
                
                if video_info:
                    self.current_video_info = video_info
                    
                    # 영상 정보 표시
                    st.subheader("📺 영상 정보")
                    
                    # 썸네일과 정보를 함께 표시
                    col1, col2, col3 = st.columns([1, 2, 1])
                    
                    with col1:
                        # 썸네일 표시
                        if video_info.get('thumbnail'):
                            try:
                                st.image(
                                    video_info['thumbnail'], 
                                    caption="영상 썸네일",
                                    width=200,
                                    use_container_width=True
                                )
                            except Exception as e:
                                st.write("🖼️ *썸네일을 로드할 수 없습니다*")
                                logger.warning(f"썸네일 로드 실패: {e}")
                        else:
                            st.write("🖼️ *썸네일 없음*")
                    
                    with col2:
                        st.write(f"**제목:** {video_info['title']}")
                        st.write(f"**채널:** {video_info['uploader']}")
                        st.write(f"**설명:** {video_info['description']}")
                    
                    with col3:
                        duration_min = video_info['duration'] / 60
                        st.metric("재생 시간", f"{duration_min:.1f}분")
                        st.metric("조회수", f"{video_info['view_count']:,}")
                        
                        # 처리 시간 예상
                        estimated_time = self.estimate_processing_time(duration_min)
                        st.metric("예상 처리 시간", f"{estimated_time:.1f}분")
                    
                    # 경고 메시지
                    if video_info['duration'] > 7200:  # 2시간
                        st.error("⚠️ 영상이 너무 깁니다. 2시간 이하 영상만 지원합니다.")
                    elif video_info['duration'] > 3600:  # 1시간
                        st.warning("⚠️ 긴 영상입니다. 처리에 시간이 오래 걸릴 수 있습니다.")
                    else:
                        st.success("✅ 처리 가능한 영상입니다.")
                        
                else:
                    st.error("영상 정보를 가져올 수 없습니다. URL을 확인해주세요.")
                    
            except Exception as e:
                st.error(f"오류 발생: {e}")
    
    def estimate_processing_time(self, duration_minutes: float) -> float:
        """처리 시간 예상"""
        # 다운로드: 0.1배, 전사: 0.3배 (요약 제거)
        download_time = duration_minutes * 0.1
        transcription_time = duration_minutes * 0.3
        
        return download_time + transcription_time
    
    def render_processing_section(self, url: str):
        """처리 섹션"""
        st.header("⚡ 텍스트 변환 시작")
        
        col1, col2, col3 = st.columns([1, 1, 2])
        
        with col1:
            start_btn = st.button(
                "🚀 이 영상만 바로 변환", 
                type="primary",
                disabled=not url
            )
        
        with col2:
            # 현재 입력 URL을 대기열에 추가
            add_btn = st.button(
                "➕ 대기열에 추가",
                disabled=not url
            )
        
        with col3:
            # 대기열에 있는 다음 영상을 처리
            has_pending = any(
                item.get("status", "pending") in ["pending", "error"]
                for item in st.session_state.video_queue
            )
            queue_start_btn = st.button(
                "▶️ 대기열 처리 시작",
                type="secondary",
                disabled=not has_pending
            )
        
        # 초기화 버튼은 아래에 별도로 배치
        if st.button("🔄 전체 초기화"):
            st.session_state.video_queue = []
            st.session_state.queue_auto_id = 0
            st.session_state.current_queue_index = None
            st.rerun()
        
        # 버튼 동작 처리
        if start_btn and url:
            # 기존 방식: 현재 URL만 바로 처리
            self.process_video(url)
        
        if add_btn and url:
            self.add_to_queue(url)
        
        if queue_start_btn and has_pending:
            self.process_next_in_queue()
        
        # 대기열 표시
        self.render_queue_section()
    
    def process_video(self, url: str, queue_index: int | None = None):
        """비디오 처리 메인 함수
        
        Args:
            url: 유튜브 영상 URL
            queue_index: 대기열에서 처리할 경우 해당 인덱스 (옵션)
        """
        # 진행상황 추적기 초기화
        progress_placeholder = st.empty()
        
        def update_progress(summary):
            with progress_placeholder.container():
                self.render_progress_display(summary)
        
        self.progress_tracker = ProgressTracker(update_callback=update_progress)
        
        try:
            # 전체 처리 시작
            if self.current_video_info:
                duration_min = self.current_video_info['duration'] / 60
                estimated_duration = timedelta(minutes=self.estimate_processing_time(duration_min))
            else:
                estimated_duration = timedelta(minutes=30)  # 기본값
            
            self.progress_tracker.start_processing(estimated_duration)
            
            # 1단계: 초기화
            self.progress_tracker.start_stage(ProcessingStage.INITIALIZATION)
            config.validate_settings()
            self.progress_tracker.complete_stage(ProcessingStage.INITIALIZATION, True)
            
            # 2단계: 영상 정보 수집
            self.progress_tracker.start_stage(ProcessingStage.VIDEO_INFO)
            downloader = YouTubeDownloader(
                progress_callback=self.progress_tracker.create_progress_callback(ProcessingStage.VIDEO_INFO)
            )
            
            if not self.current_video_info:
                video_info = downloader.get_video_metadata(url)
                if not video_info:
                    raise Exception("영상 정보를 가져올 수 없습니다.")
                self.current_video_info = video_info
            
            self.progress_tracker.complete_stage(ProcessingStage.VIDEO_INFO, True)
            
            # 3단계: 오디오 다운로드
            self.progress_tracker.start_stage(ProcessingStage.DOWNLOAD)
            audio_file = downloader.download_audio(url, config.AUDIO_DIR)
            if not audio_file:
                raise Exception("오디오 다운로드 실패")
            self.progress_tracker.complete_stage(ProcessingStage.DOWNLOAD, True)
            
            # 4단계: 오디오 분할
            self.progress_tracker.start_stage(ProcessingStage.AUDIO_SPLIT)
            chunk_processor = ChunkProcessor()
            chunks = chunk_processor.split_audio(audio_file, config.CHUNKS_DIR)
            self.progress_tracker.complete_stage(ProcessingStage.AUDIO_SPLIT, True)
            
            # 5단계: 전사
            self.progress_tracker.start_stage(
                ProcessingStage.TRANSCRIPTION, 
                total_items=len(chunks)
            )
            transcriber = WhisperTranscriber(
                progress_callback=self.progress_tracker.create_progress_callback(ProcessingStage.TRANSCRIPTION)
            )
            transcripts = transcriber.transcribe_chunks(chunks)
            full_transcript = transcriber.combine_chunk_transcripts(transcripts)
            self.progress_tracker.complete_stage(ProcessingStage.TRANSCRIPTION, True)
            
            # 6단계: 요약 생성
            self.progress_tracker.start_stage(ProcessingStage.SUMMARIZATION)
            summarizer = TextSummarizer(
                progress_callback=self.progress_tracker.create_progress_callback(ProcessingStage.SUMMARIZATION)
            )
            
            # 요약 형식에 따라 다른 요약 방법 사용
            summary_format = st.session_state.get('summary_format', 'structured')
            if summary_format == 'structured':
                summary = summarizer.create_structured_summary(full_transcript)
            else:  # narrative
                summary = summarizer.create_narrative_summary(full_transcript)
            
            if not summary:
                summary = "요약을 생성할 수 없습니다."
                logger.warning("요약 생성 실패")
            
            self.progress_tracker.complete_stage(ProcessingStage.SUMMARIZATION, True)
            
            # 7단계: Notion 페이지 작성 (활성화된 경우)
            notion_page_url = None
            if st.session_state.get('notion_enabled', False):
                self.progress_tracker.start_stage(ProcessingStage.NOTION_WRITING)
                
                notion_token = st.session_state.get('notion_token', '')
                notion_database_id = st.session_state.get('notion_database_id', '')
                notion_content_mode = st.session_state.get('notion_content_mode', 'summary_only')
                
                if notion_token and notion_database_id:
                    try:
                        notion_writer = NotionWriter(
                            token=notion_token,
                            database_id=notion_database_id,
                            progress_callback=self.progress_tracker.create_progress_callback(ProcessingStage.NOTION_WRITING)
                        )
                        
                        notion_result = notion_writer.create_video_summary_page(
                            video_info=self.current_video_info,
                            transcript=full_transcript,
                            summary=summary,
                            content_mode=notion_content_mode
                        )
                        
                        if notion_result["status"] == "success":
                            notion_page_url = notion_result["page_url"]
                            logger.success(f"Notion 페이지 생성 완료: {notion_page_url}")
                        else:
                            logger.error(f"Notion 페이지 생성 실패: {notion_result['message']}")
                            st.warning(f"⚠️ Notion 저장 실패: {notion_result['message']}")
                        
                        self.progress_tracker.complete_stage(ProcessingStage.NOTION_WRITING, True)
                        
                    except Exception as e:
                        logger.error(f"Notion 페이지 작성 중 오류: {e}")
                        st.warning(f"⚠️ Notion 저장 중 오류: {e}")
                        self.progress_tracker.complete_stage(ProcessingStage.NOTION_WRITING, False, str(e))
                else:
                    logger.warning("Notion 토큰 또는 데이터베이스 ID가 없어 건너뜀")
                    self.progress_tracker.complete_stage(ProcessingStage.NOTION_WRITING, False, "토큰 또는 데이터베이스 ID 없음")
            
            # 처리 완료
            self.progress_tracker.complete_processing(True)
            
            # 결과 표시 및 파일 저장
            self.render_results(
                video_info=self.current_video_info,
                transcript=full_transcript,
                summary=summary,
                notion_page_url=notion_page_url
            )
            
            # 파일 정리
            chunk_processor.cleanup_chunks(config.CHUNKS_DIR)
            downloader.cleanup_downloads(config.AUDIO_DIR)
            
            # 대기열 상태 갱신
            if queue_index is not None:
                try:
                    queue = st.session_state.video_queue
                    if 0 <= queue_index < len(queue):
                        queue[queue_index]["status"] = "completed"
                        queue[queue_index]["error"] = ""
                        st.session_state.video_queue = queue
                        st.session_state.current_queue_index = None
                except Exception as e:
                    logger.error(f"대기열 상태 갱신 중 오류: {e}")
            
        except Exception as e:
            # 대기열 상태 갱신 (실패)
            if queue_index is not None:
                try:
                    queue = st.session_state.video_queue
                    if 0 <= queue_index < len(queue):
                        queue[queue_index]["status"] = "error"
                        queue[queue_index]["error"] = str(e)
                        st.session_state.video_queue = queue
                        st.session_state.current_queue_index = None
                except Exception as ee:
                    logger.error(f"대기열 오류 상태 갱신 중 추가 오류: {ee}")
            
            if self.progress_tracker:
                if self.progress_tracker.current_stage:
                    self.progress_tracker.complete_stage(
                        self.progress_tracker.current_stage, 
                        False, 
                        str(e)
                    )
                self.progress_tracker.complete_processing(False)
            
            st.error(f"처리 중 오류 발생: {e}")
            logger.error(f"비디오 처리 오류: {e}")
    
    def render_progress_display(self, summary: dict):
        """진행상황 표시"""
        st.subheader("📊 처리 진행상황")
        
        # 전체 진행률
        overall_progress = summary.get("overall_progress", 0)
        st.progress(overall_progress / 100)
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("전체 진행률", f"{overall_progress:.1f}%")
        
        with col2:
            if summary.get("elapsed_time"):
                st.metric("경과 시간", summary["elapsed_time"])
        
        with col3:
            if summary.get("estimated_remaining"):
                st.metric("예상 남은 시간", summary["estimated_remaining"])
        
        # 현재 단계
        current_stage = summary.get("current_stage")
        if current_stage:
            stage_info = summary["stages"].get(current_stage, {})
            
            st.write(f"**현재 단계:** {self.get_stage_display_name(current_stage)}")
            
            if stage_info.get("current_item"):
                st.write(f"**진행 중:** {stage_info['current_item']}")
            
            if stage_info.get("total_items", 0) > 1:
                st.write(f"**진행 상황:** {stage_info.get('completed_items', 0)}/{stage_info['total_items']}")
        
        # 단계별 상세 정보 (접힌 상태)
        with st.expander("📋 단계별 상세 정보", expanded=False):
            for stage_name, stage_info in summary["stages"].items():
                status_emoji = {
                    "pending": "⏳",
                    "in_progress": "🔄",
                    "completed": "✅",
                    "failed": "❌"
                }.get(stage_info["status"], "❓")
                
                st.write(f"{status_emoji} **{self.get_stage_display_name(stage_name)}** "
                        f"({stage_info['progress']:.1f}%)")
                
                if stage_info.get("error"):
                    st.error(f"오류: {stage_info['error']}")
    
    def get_stage_display_name(self, stage_name: str) -> str:
        """단계명 한국어 변환"""
        stage_names = {
            "initialization": "초기화",
            "video_info": "영상 정보 수집",
            "download": "오디오 다운로드",
            "audio_split": "오디오 분할",
            "transcription": "음성 인식",
            "summarization": "요약 생성",
            "notion_writing": "Notion 페이지 작성",
            "completion": "처리 완료"
        }
        return stage_names.get(stage_name, stage_name)
    
    def add_to_queue(self, url: str):
        """현재 입력된 URL을 대기열에 추가"""
        try:
            downloader = YouTubeDownloader()
            video_info = downloader.get_video_metadata(url)
            
            if not video_info:
                st.error("영상 정보를 가져올 수 없습니다. URL을 다시 확인해주세요.")
                return
            
            queue_id = st.session_state.queue_auto_id
            st.session_state.queue_auto_id += 1
            
            item = {
                "id": queue_id,
                "url": url,
                "title": video_info.get("title") or "제목 없음",
                "duration": video_info.get("duration"),
                "uploader": video_info.get("uploader"),
                "status": "pending",  # pending, processing, completed, error
                "error": "",
            }
            
            st.session_state.video_queue.append(item)
            st.success(f"✅ 대기열에 추가됨: {item['title']}")
        
        except Exception as e:
            st.error(f"대기열에 추가 중 오류가 발생했습니다: {e}")
            logger.error(f"대기열 추가 오류: {e}")
    
    def process_next_in_queue(self):
        """대기열에서 다음 영상을 찾아 처리"""
        queue = st.session_state.video_queue
        
        # 대기 또는 오류 상태인 첫 번째 항목 찾기
        next_index = None
        for idx, item in enumerate(queue):
            if item.get("status", "pending") in ["pending", "error"]:
                next_index = idx
                break
        
        if next_index is None:
            st.info("대기 중인 영상이 없습니다.")
            return
        
        # 상태 갱신 후 처리 시작
        queue[next_index]["status"] = "processing"
        queue[next_index]["error"] = ""
        st.session_state.video_queue = queue
        st.session_state.current_queue_index = next_index
        
        url = queue[next_index]["url"]
        st.info(f"▶️ 대기열에서 다음 영상 처리 시작: {queue[next_index]['title']}")
        
        # 선택된 항목 처리
        self.process_video(url, queue_index=next_index)
    
    def render_queue_section(self):
        """현재 대기열 상태 표시"""
        st.subheader("📚 변환 대기열")
        
        queue = st.session_state.video_queue
        if not queue:
            st.info("현재 대기열에 등록된 영상이 없습니다. URL을 입력하고 '➕ 대기열에 추가' 버튼을 눌러주세요.")
            return
        
        status_display = {
            "pending": ("⏳", "대기 중"),
            "processing": ("🔄", "처리 중"),
            "completed": ("✅", "완료"),
            "error": ("❌", "오류"),
        }
        
        for idx, item in enumerate(queue):
            emoji, label = status_display.get(item.get("status", "pending"), ("❓", "알 수 없음"))
            cols = st.columns([4, 2, 2, 1])
            
            with cols[0]:
                st.markdown(f"**{idx + 1}. {item.get('title', '제목 없음')}**")
                st.caption(item.get("url", ""))
            
            with cols[1]:
                duration = item.get("duration")
                if duration:
                    st.write(f"⏱ 약 {duration / 60:.1f}분")
                uploader = item.get("uploader")
                if uploader:
                    st.caption(f"채널: {uploader}")
            
            with cols[2]:
                st.write(f"{emoji} {label}")
                if item.get("status") == "error" and item.get("error"):
                    st.caption(f"오류: {item['error']}")
            
            with cols[3]:
                if st.button("🗑", key=f"queue_remove_{item['id']}"):
                    # 항목 제거 후 다시 렌더링
                    new_queue = [q for q in queue if q["id"] != item["id"]]
                    st.session_state.video_queue = new_queue
                    # 현재 처리 중이던 인덱스가 바뀔 수 있으므로 초기화
                    st.session_state.current_queue_index = None
                    st.rerun()
    
    def render_results(self, video_info: dict, transcript: str, summary: str = None, notion_page_url: str = None):
        """결과 표시 및 텍스트 파일 저장"""
        st.header("📄 변환 완료!")
        
        # 텍스트 파일 자동 저장
        self.save_transcript_file(video_info, transcript, summary)
        
        # 영상 정보 표시
        with st.expander("📺 영상 정보", expanded=True):
            col1, col2, col3 = st.columns([1, 2, 1])
            
            with col1:
                # 썸네일 표시
                if video_info.get('thumbnail'):
                    try:
                        st.image(
                            video_info['thumbnail'], 
                            caption="영상 썸네일",
                            width=150,
                            use_container_width=True
                        )
                    except Exception as e:
                        st.write("🖼️ *썸네일 없음*")
                        logger.warning(f"썸네일 로드 실패: {e}")
                else:
                    st.write("🖼️ *썸네일 없음*")
            
            with col2:
                st.write(f"**제목:** {video_info['title']}")
                st.write(f"**채널:** {video_info['uploader']}")
                st.write(f"**URL:** {video_info.get('original_url', video_info.get('webpage_url', 'N/A'))}")
            
            with col3:
                duration_min = video_info['duration'] / 60
                st.metric("영상 길이", f"{duration_min:.1f}분")
                st.metric("텍스트 길이", f"{len(transcript):,}자")
                if summary:
                    st.metric("요약 길이", f"{len(summary):,}자")
        
        # 성공 메시지
        st.success("✅ 텍스트 변환 및 요약이 완료되었습니다!")
        st.info("💾 텍스트 파일이 자동으로 저장되었습니다.")
        
        # Notion 페이지 링크 표시
        if notion_page_url:
            st.success(f"✅ [Notion 페이지가 생성되었습니다!]({notion_page_url})")
        
        # 탭으로 결과 표시
        tabs = ["📝 요약", "📄 전체 텍스트", "💾 다운로드"]
        if not summary:
            tabs = ["📄 전체 텍스트", "💾 다운로드"]
        
        if summary:
            tab1, tab2, tab3 = st.tabs(tabs)
            
            with tab1:
                st.subheader("요약")
                st.markdown(summary, unsafe_allow_html=False)
            
            with tab2:
                st.subheader("변환된 전체 텍스트")
                st.text_area(
                    "음성에서 변환된 전체 텍스트",
                    transcript,
                    height=400,
                    help="음성에서 변환된 전체 텍스트입니다."
                )
            
            with tab3:
                self._render_download_section(video_info, transcript, summary)
        else:
            tab1, tab2 = st.tabs(tabs)
            
            with tab1:
                st.subheader("변환된 텍스트")
                st.text_area(
                    "음성에서 변환된 전체 텍스트",
                    transcript,
                    height=400,
                    help="음성에서 변환된 전체 텍스트입니다."
                )
            
            with tab2:
                self._render_download_section(video_info, transcript, summary)
    
    def _render_download_section(self, video_info: dict, transcript: str, summary: str = None):
        """다운로드 섹션 렌더링"""
        st.subheader("파일 다운로드")
        
        # 파일명 정리 (특수문자 제거)
        safe_title = self.sanitize_filename(video_info['title'])
        
        # 요약이 있는 경우와 없는 경우 다른 파일 내용 생성
        if summary:
            file_content = f"""YouTube 영상 요약 및 텍스트 변환 결과
=============================================

제목: {video_info['title']}
채널: {video_info['uploader']}
영상 길이: {video_info['duration'] / 60:.1f}분
URL: {video_info.get('original_url', video_info.get('webpage_url', 'N/A'))}
변환 일시: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

=============================================
요약
=============================================

{summary}

=============================================
전체 텍스트
=============================================

{transcript}
"""
        else:
            file_content = f"""YouTube 영상 텍스트 변환 결과
=============================================

제목: {video_info['title']}
채널: {video_info['uploader']}
영상 길이: {video_info['duration'] / 60:.1f}분
URL: {video_info.get('original_url', video_info.get('webpage_url', 'N/A'))}
변환 일시: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

=============================================

{transcript}
"""
        
        # 다운로드 버튼
        download_filename = f"{safe_title}_요약포함.txt" if summary else f"{safe_title}.txt"
        st.download_button(
            "📄 텍스트 파일 다운로드",
            data=file_content.encode('utf-8'),
            file_name=download_filename,
            mime="text/plain",
            help="영상 제목으로 된 텍스트 파일을 다운로드합니다."
        )
    
    def save_transcript_file(self, video_info: dict, transcript: str, summary: str = None):
        """텍스트 파일 자동 저장"""
        try:
            # 출력 디렉토리 생성
            output_dir = Path("outputs")
            output_dir.mkdir(exist_ok=True)
            
            # 파일명 생성 (특수문자 제거)
            safe_title = self.sanitize_filename(video_info['title'])
            file_suffix = "_요약포함" if summary else ""
            file_path = output_dir / f"{safe_title}{file_suffix}.txt"
            
            # 파일 내용 생성
            if summary:
                file_content = f"""YouTube 영상 요약 및 텍스트 변환 결과
=============================================

제목: {video_info['title']}
채널: {video_info['uploader']}
영상 길이: {video_info['duration'] / 60:.1f}분
URL: {video_info.get('original_url', video_info.get('webpage_url', 'N/A'))}
변환 일시: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

=============================================
요약
=============================================

{summary}

=============================================
전체 텍스트
=============================================

{transcript}
"""
            else:
                file_content = f"""YouTube 영상 텍스트 변환 결과
=============================================

제목: {video_info['title']}
채널: {video_info['uploader']}
영상 길이: {video_info['duration'] / 60:.1f}분
URL: {video_info.get('original_url', video_info.get('webpage_url', 'N/A'))}
변환 일시: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

=============================================

{transcript}
"""
            
            # 파일 저장
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(file_content)
            
            st.success(f"✅ 파일 저장 완료: `{file_path}`")
            logger.info(f"텍스트 파일 저장: {file_path}")
            
        except Exception as e:
            st.warning(f"⚠️ 파일 자동 저장 실패: {e}")
            logger.error(f"파일 저장 오류: {e}")
    
    def sanitize_filename(self, filename: str) -> str:
        """파일명에서 특수문자 제거"""
        import re
        # 파일명으로 사용할 수 없는 문자들 제거
        safe_name = re.sub(r'[<>:"/\\|?*]', '', filename)
        # 연속된 공백을 하나로 줄이고, 앞뒤 공백 제거
        safe_name = re.sub(r'\s+', ' ', safe_name).strip()
        # 너무 긴 파일명 제한 (200자)
        if len(safe_name) > 200:
            safe_name = safe_name[:200]
        return safe_name
    
    def run(self):
        """앱 실행"""
        self.render_header()
        self.render_sidebar()
        
        url = self.render_input_section()
        self.render_processing_section(url)


# 메인 실행
if __name__ == "__main__":
    try:
        app = YouTubeSummarizerApp()
        app.run()
    except Exception as e:
        st.error(f"앱 실행 오류: {e}")
        logger.error(f"앱 실행 오류: {e}") 