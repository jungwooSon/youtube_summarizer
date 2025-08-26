"""
Progress Tracking Module
전체 처리 과정의 진행상황을 추적하고 관리하는 모듈
"""
import time
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Callable
from datetime import datetime, timedelta
from loguru import logger


class ProcessingStage(Enum):
    """처리 단계 열거형"""
    INITIALIZATION = "initialization"
    VIDEO_INFO = "video_info"
    DOWNLOAD = "download"
    AUDIO_SPLIT = "audio_split"
    TRANSCRIPTION = "transcription"
    SUMMARIZATION = "summarization"
    NOTION_WRITING = "notion_writing"
    COMPLETION = "completion"


@dataclass
class StageProgress:
    """단계별 진행상황 정보"""
    stage: ProcessingStage
    status: str = "pending"  # pending, in_progress, completed, failed
    progress_percentage: float = 0.0
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    estimated_duration: Optional[timedelta] = None
    current_item: str = ""
    total_items: int = 0
    completed_items: int = 0
    error_message: str = ""


class ProgressTracker:
    """진행상황 추적 및 관리 클래스"""
    
    def __init__(self, update_callback: Optional[Callable] = None):
        self.update_callback = update_callback
        self.stages: Dict[ProcessingStage, StageProgress] = {}
        self.overall_start_time: Optional[datetime] = None
        self.overall_end_time: Optional[datetime] = None
        self.current_stage: Optional[ProcessingStage] = None
        
        # 단계별 예상 시간 비율 (전체 처리 시간 대비)
        self.stage_time_ratios = {
            ProcessingStage.INITIALIZATION: 0.02,  # 2%
            ProcessingStage.VIDEO_INFO: 0.03,     # 3%
            ProcessingStage.DOWNLOAD: 0.15,       # 15%
            ProcessingStage.AUDIO_SPLIT: 0.05,    # 5%
            ProcessingStage.TRANSCRIPTION: 0.55,  # 55%
            ProcessingStage.SUMMARIZATION: 0.15,  # 15%
            ProcessingStage.NOTION_WRITING: 0.05, # 5%
        }
        
        self._initialize_stages()
    
    def _initialize_stages(self):
        """모든 단계 초기화"""
        for stage in ProcessingStage:
            if stage != ProcessingStage.COMPLETION:
                self.stages[stage] = StageProgress(stage=stage)
    
    def start_processing(self, estimated_total_duration: Optional[timedelta] = None):
        """전체 처리 시작"""
        self.overall_start_time = datetime.now()
        self.overall_end_time = None
        
        if estimated_total_duration:
            # 단계별 예상 시간 계산
            for stage, ratio in self.stage_time_ratios.items():
                if stage in self.stages:
                    self.stages[stage].estimated_duration = timedelta(
                        seconds=estimated_total_duration.total_seconds() * ratio
                    )
        
        logger.info("전체 처리 시작")
        self._notify_update()
    
    def start_stage(self, stage: ProcessingStage, total_items: int = 1, current_item: str = ""):
        """특정 단계 시작"""
        if stage not in self.stages:
            self.stages[stage] = StageProgress(stage=stage)
        
        stage_progress = self.stages[stage]
        stage_progress.status = "in_progress"
        stage_progress.start_time = datetime.now()
        stage_progress.progress_percentage = 0.0
        stage_progress.total_items = total_items
        stage_progress.completed_items = 0
        stage_progress.current_item = current_item
        stage_progress.error_message = ""
        
        self.current_stage = stage
        
        logger.info(f"단계 시작: {stage.value}")
        self._notify_update()
    
    def update_stage_progress(self, stage: ProcessingStage, progress: float, 
                            current_item: str = "", completed_items: int = None):
        """단계 진행상황 업데이트"""
        if stage not in self.stages:
            return
        
        stage_progress = self.stages[stage]
        stage_progress.progress_percentage = min(100.0, max(0.0, progress))
        
        if current_item:
            stage_progress.current_item = current_item
        
        if completed_items is not None:
            stage_progress.completed_items = completed_items
        
        self._notify_update()
    
    def complete_stage(self, stage: ProcessingStage, success: bool = True, error_message: str = ""):
        """단계 완료"""
        if stage not in self.stages:
            return
        
        stage_progress = self.stages[stage]
        stage_progress.end_time = datetime.now()
        stage_progress.status = "completed" if success else "failed"
        stage_progress.progress_percentage = 100.0 if success else stage_progress.progress_percentage
        stage_progress.error_message = error_message
        
        if success:
            logger.success(f"단계 완료: {stage.value}")
        else:
            logger.error(f"단계 실패: {stage.value} - {error_message}")
        
        self._notify_update()
    
    def complete_processing(self, success: bool = True):
        """전체 처리 완료"""
        self.overall_end_time = datetime.now()
        
        # 완료 단계 추가
        completion_stage = StageProgress(
            stage=ProcessingStage.COMPLETION,
            status="completed" if success else "failed",
            progress_percentage=100.0,
            start_time=self.overall_end_time,
            end_time=self.overall_end_time
        )
        self.stages[ProcessingStage.COMPLETION] = completion_stage
        
        if success:
            logger.success("전체 처리 완료")
        else:
            logger.error("전체 처리 실패")
        
        self._notify_update()
    
    def get_overall_progress(self) -> float:
        """전체 진행률 계산"""
        if not self.stages:
            return 0.0
        
        total_weight = sum(self.stage_time_ratios.values())
        weighted_progress = 0.0
        
        for stage, ratio in self.stage_time_ratios.items():
            if stage in self.stages:
                stage_progress = self.stages[stage].progress_percentage
                weighted_progress += (stage_progress / 100.0) * ratio
        
        return (weighted_progress / total_weight) * 100.0
    
    def get_estimated_remaining_time(self) -> Optional[timedelta]:
        """예상 남은 시간 계산"""
        if not self.overall_start_time or not self.current_stage:
            return None
        
        elapsed_time = datetime.now() - self.overall_start_time
        overall_progress = self.get_overall_progress()
        
        if overall_progress <= 0:
            return None
        
        # 현재 진행률 기반으로 총 예상 시간 계산
        estimated_total_time = elapsed_time / (overall_progress / 100.0)
        remaining_time = estimated_total_time - elapsed_time
        
        return max(remaining_time, timedelta(0))
    
    def get_stage_summary(self) -> Dict:
        """단계별 요약 정보"""
        summary = {
            "overall_progress": self.get_overall_progress(),
            "current_stage": self.current_stage.value if self.current_stage else None,
            "estimated_remaining": None,
            "elapsed_time": None,
            "stages": {}
        }
        
        # 경과 시간
        if self.overall_start_time:
            end_time = self.overall_end_time or datetime.now()
            summary["elapsed_time"] = str(end_time - self.overall_start_time).split('.')[0]
        
        # 예상 남은 시간
        remaining = self.get_estimated_remaining_time()
        if remaining:
            summary["estimated_remaining"] = str(remaining).split('.')[0]
        
        # 단계별 정보
        for stage, progress in self.stages.items():
            duration = None
            if progress.start_time:
                end_time = progress.end_time or datetime.now()
                duration = str(end_time - progress.start_time).split('.')[0]
            
            summary["stages"][stage.value] = {
                "status": progress.status,
                "progress": progress.progress_percentage,
                "current_item": progress.current_item,
                "completed_items": progress.completed_items,
                "total_items": progress.total_items,
                "duration": duration,
                "error": progress.error_message
            }
        
        return summary
    
    def get_processing_statistics(self) -> Dict:
        """처리 통계 정보"""
        if not self.overall_start_time:
            return {}
        
        stats = {
            "start_time": self.overall_start_time.isoformat(),
            "end_time": self.overall_end_time.isoformat() if self.overall_end_time else None,
            "total_duration": None,
            "successful_stages": 0,
            "failed_stages": 0,
            "stage_durations": {}
        }
        
        # 총 처리 시간
        if self.overall_end_time:
            total_duration = self.overall_end_time - self.overall_start_time
            stats["total_duration"] = str(total_duration).split('.')[0]
        
        # 단계별 통계
        for stage, progress in self.stages.items():
            if progress.status == "completed":
                stats["successful_stages"] += 1
            elif progress.status == "failed":
                stats["failed_stages"] += 1
            
            if progress.start_time and progress.end_time:
                duration = progress.end_time - progress.start_time
                stats["stage_durations"][stage.value] = str(duration).split('.')[0]
        
        return stats
    
    def _notify_update(self):
        """진행상황 업데이트 콜백 호출"""
        if self.update_callback:
            try:
                summary = self.get_stage_summary()
                self.update_callback(summary)
            except Exception as e:
                logger.error(f"진행상황 콜백 오류: {e}")
    
    def reset(self):
        """진행상황 초기화"""
        self.stages.clear()
        self.overall_start_time = None
        self.overall_end_time = None
        self.current_stage = None
        self._initialize_stages()
        logger.info("진행상황 추적기 초기화")
    
    def create_progress_callback(self, stage: ProcessingStage):
        """특정 단계용 진행률 콜백 함수 생성"""
        def callback(step_type: str, progress: float):
            self.update_stage_progress(stage, progress, current_item=step_type)
        
        return callback 