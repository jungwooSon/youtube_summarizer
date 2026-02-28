"""
Audio Transcription Module using Faster-Whisper
faster-whisper를 사용하여 오디오를 텍스트로 변환하는 모듈
"""
import os
import time
from pathlib import Path
from typing import List, Optional, Dict, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from loguru import logger

try:
    from faster_whisper import WhisperModel
except ImportError:
    logger.warning("faster-whisper가 설치되지 않았습니다. pip install faster-whisper")
    WhisperModel = None

# VAD 필터 사용 가능 여부 (onnxruntime 필요)
try:
    import onnxruntime  # type: ignore[import]  # noqa: F401

    VAD_AVAILABLE = True
    logger.info("onnxruntime 감지됨 - Whisper VAD 필터 사용 가능")
except Exception:
    VAD_AVAILABLE = False
    logger.info("onnxruntime 미설치 - Whisper VAD 필터를 비활성화합니다.")

from config import config


class WhisperTranscriber:
    """Whisper 기반 음성 전사 클래스"""
    
    def __init__(self, progress_callback: Optional[Callable] = None):
        self.progress_callback = progress_callback
        self.model = None
        self._load_model()
        
    def _load_model(self):
        """Whisper 모델 로드"""
        try:
            if WhisperModel is None:
                raise ImportError("faster-whisper가 설치되지 않았습니다.")
                
            logger.info(f"Whisper 모델 로딩 중: {config.WHISPER_MODEL}")
            
            # 모델 로드 (CPU 또는 GPU)
            device = config.WHISPER_DEVICE
            if device == "auto":
                try:
                    import torch
                    device = "cuda" if torch.cuda.is_available() else "cpu"
                except ImportError:
                    device = "cpu"
            
            self.model = WhisperModel(
                config.WHISPER_MODEL, 
                device=device,
                compute_type="float16" if device == "cuda" else "int8"
            )
            
            logger.success(f"Whisper 모델 로드 완료 (device: {device})")
            
        except Exception as e:
            logger.error(f"Whisper 모델 로드 실패: {e}")
            self.model = None
    
    def transcribe_audio(self, audio_path: Path) -> Optional[str]:
        """
        단일 오디오 파일 전사
        
        Args:
            audio_path: 오디오 파일 경로
            
        Returns:
            Optional[str]: 전사된 텍스트
        """
        if not self.model:
            logger.error("Whisper 모델이 로드되지 않았습니다.")
            return None
            
        try:
            logger.info(f"오디오 전사 시작: {audio_path.name}")
            start_time = time.time()

            # Whisper 전사 실행 설정
            transcribe_kwargs = dict(
                language="ko",  # 한국어 우선
                beam_size=5,
                best_of=5,
                temperature=0.0,
                condition_on_previous_text=False,
            )

            # onnxruntime 이 있는 경우에만 VAD 필터 활성화
            if VAD_AVAILABLE:
                transcribe_kwargs.update(
                    vad_filter=True,
                    vad_parameters=dict(min_silence_duration_ms=1000),
                )

            try:
                segments, info = self.model.transcribe(str(audio_path), **transcribe_kwargs)
            except Exception as e:
                # onnxruntime 미설치 등으로 VAD 관련 에러가 날 경우 VAD 없이 한 번 더 시도
                msg = str(e)
                if "onnxruntime" in msg or "VAD filter requires the onnxruntime package" in msg:
                    logger.warning(
                        "VAD 필터 적용 중 onnxruntime 관련 오류 발생 - VAD 없이 재시도합니다: %s",
                        msg,
                    )
                    segments, info = self.model.transcribe(
                        str(audio_path),
                        language="ko",
                        beam_size=5,
                        best_of=5,
                        temperature=0.0,
                        condition_on_previous_text=False,
                        vad_filter=False,
                    )
                else:
                    raise
            
            # 세그먼트를 텍스트로 결합
            transcript_text = ""
            for segment in segments:
                transcript_text += segment.text + " "
            
            transcript_text = transcript_text.strip()
            
            # 처리 시간 계산
            processing_time = time.time() - start_time
            
            logger.success(f"전사 완료: {audio_path.name} ({processing_time:.1f}초)")
            logger.info(f"감지된 언어: {info.language} (신뢰도: {info.language_probability:.2f})")
            logger.info(f"텍스트 길이: {len(transcript_text)} 문자")
            
            return transcript_text
            
        except Exception as e:
            logger.error(f"전사 실패 ({audio_path.name}): {e}")
            return None
    
    def transcribe_chunks(self, chunk_paths: List[Path], max_workers: int = None) -> Dict[str, str]:
        """
        여러 오디오 청크 병렬 전사
        
        Args:
            chunk_paths: 오디오 청크 파일 경로들
            max_workers: 최대 워커 수
            
        Returns:
            Dict[str, str]: {파일명: 전사텍스트} 딕셔너리
        """
        if not chunk_paths:
            return {}
            
        if max_workers is None:
            max_workers = min(config.MAX_WORKERS, len(chunk_paths))
        
        logger.info(f"청크 병렬 전사 시작: {len(chunk_paths)}개 파일 (워커: {max_workers})")
        
        results = {}
        completed_count = 0
        
        # 진행률 콜백 함수
        def update_progress():
            nonlocal completed_count
            if self.progress_callback:
                progress = (completed_count / len(chunk_paths)) * 100
                self.progress_callback('transcription', progress)
        
        # 병렬 처리 실행
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # 작업 제출
            future_to_path = {
                executor.submit(self.transcribe_audio, chunk_path): chunk_path
                for chunk_path in chunk_paths
            }
            
            # 완료된 작업 수집
            for future in as_completed(future_to_path):
                chunk_path = future_to_path[future]
                try:
                    transcript = future.result()
                    if transcript:
                        results[chunk_path.name] = transcript
                        logger.info(f"청크 전사 완료: {chunk_path.name}")
                    else:
                        logger.warning(f"청크 전사 실패: {chunk_path.name}")
                        
                except Exception as e:
                    logger.error(f"청크 처리 예외 ({chunk_path.name}): {e}")
                
                completed_count += 1
                update_progress()
        
        logger.success(f"청크 전사 완료: {len(results)}/{len(chunk_paths)}개 성공")
        return results
    
    def combine_chunk_transcripts(self, transcripts: Dict[str, str]) -> str:
        """청크별 전사 결과를 시간순으로 결합"""
        if not transcripts:
            return ""
        
        # 파일명 순으로 정렬 (chunk_000.mp3, chunk_001.mp3, ...)
        sorted_chunks = sorted(transcripts.keys())
        
        combined_text = ""
        for chunk_name in sorted_chunks:
            text = transcripts[chunk_name].strip()
            if text:
                combined_text += text + "\n\n"
        
        # 마지막 개행 제거
        combined_text = combined_text.strip()
        
        logger.info(f"전사 결과 결합 완료: {len(combined_text)} 문자")
        return combined_text
    
    def save_transcript(self, transcript: str, output_path: Path) -> bool:
        """전사 결과를 파일로 저장"""
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(transcript)
            
            logger.info(f"전사 결과 저장: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"전사 결과 저장 실패: {e}")
            return False
    
    def load_transcript(self, file_path: Path) -> Optional[str]:
        """저장된 전사 결과 로드"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                transcript = f.read()
            
            logger.info(f"전사 결과 로드: {file_path}")
            return transcript
            
        except Exception as e:
            logger.error(f"전사 결과 로드 실패: {e}")
            return None
    
    def get_model_info(self) -> Dict:
        """모델 정보 반환"""
        if not self.model:
            return {"status": "not_loaded"}
        
        return {
            "status": "loaded",
            "model_size": config.WHISPER_MODEL,
            "device": config.WHISPER_DEVICE
        }
    
    def estimate_processing_time(self, audio_duration_minutes: float) -> float:
        """처리 시간 추정 (분 단위)"""
        # 경험적 비율: base 모델 기준 실시간의 0.2-0.5배
        base_ratio = 0.3
        
        # 모델 크기에 따른 조정
        model_ratios = {
            "tiny": 0.1,
            "base": 0.3,
            "small": 0.5,
            "medium": 0.8,
            "large": 1.2
        }
        
        ratio = model_ratios.get(config.WHISPER_MODEL, base_ratio)
        estimated_time = audio_duration_minutes * ratio
        
        return max(estimated_time, 0.5)  # 최소 30초
    
    def cleanup(self):
        """리소스 정리"""
        if self.model:
            del self.model
            self.model = None
            logger.info("Whisper 모델 메모리 해제")
    
    def __del__(self):
        """소멸자"""
        self.cleanup() 