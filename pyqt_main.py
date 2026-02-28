"""
PyQt6 기반 YouTube 음성 → 텍스트 변환기

기존 Streamlit 앱의 핵심 파이프라인을 재사용하여
데스크톱 환경에서 동작하도록 구성한 메인 진입점.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QProgressBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config import config
from modules.progress_tracker import ProcessingStage
from modules.qt_pipeline import YouTubeToTextService


class ProcessingWorker(QThread):
    """백그라운드에서 YouTubeToTextService를 실행하는 워커 스레드"""

    progress = pyqtSignal(dict)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, url: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.url = url

    def run(self) -> None:
        """별도 스레드에서 서비스 실행"""
        try:
            service = YouTubeToTextService(progress_callback=self._on_progress)
            result = service.run(self.url)
            self.finished.emit(result)
        except Exception as e:  # pylint: disable=broad-except
            logger.error(f"ProcessingWorker 오류: {e}")
            self.error.emit(str(e))

    def _on_progress(self, summary: Dict[str, Any]) -> None:
        """ProgressTracker에서 호출되는 콜백 → PyQt 시그널로 전달"""
        self.progress.emit(summary)


class MainWindow(QMainWindow):
    """PyQt6 메인 윈도우"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("YouTube 영상 텍스트 변환기 (PyQt6)")
        self.resize(1100, 700)

        self.worker: Optional[ProcessingWorker] = None
        self.last_result: Optional[Dict[str, Any]] = None

        self._init_ui()

    # ------------------------------------------------------------------
    # UI 구성
    # ------------------------------------------------------------------
    def _init_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)

        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # 탭 위젯들
        self.input_tab = QWidget()
        self.progress_tab = QWidget()
        self.result_tab = QWidget()
        self.settings_tab = QWidget()

        self.tabs.addTab(self.input_tab, "입력/처리")
        self.tabs.addTab(self.progress_tab, "진행상황")
        self.tabs.addTab(self.result_tab, "결과")
        self.tabs.addTab(self.settings_tab, "설정")

        self._setup_input_tab()
        self._setup_progress_tab()
        self._setup_result_tab()
        self._setup_settings_tab()

    def _setup_input_tab(self) -> None:
        layout = QVBoxLayout(self.input_tab)

        title_label = QLabel("🎥 YouTube 영상 텍스트 변환기 (데스크톱 버전)")
        title_label.setStyleSheet("font-size: 20px; font-weight: bold;")
        layout.addWidget(title_label)

        desc_label = QLabel(
            "유튜브 URL을 입력하면 영상의 오디오를 다운로드하고 Whisper로 전사하여 텍스트 파일로 저장합니다.\n"
            "이 버전은 핵심 STT 파이프라인에 집중한 간단한 데스크톱 버전입니다."
        )
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)

        layout.addSpacing(12)

        # URL 입력 영역
        url_layout = QHBoxLayout()
        url_label = QLabel("YouTube URL:")
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://www.youtube.com/watch?v=...")

        url_layout.addWidget(url_label)
        url_layout.addWidget(self.url_edit)
        layout.addLayout(url_layout)

        layout.addSpacing(8)

        # 버튼 영역
        btn_layout = QHBoxLayout()
        btn_layout.addStretch(1)

        self.start_button = QPushButton("🚀 변환 시작")
        self.start_button.clicked.connect(self.on_start_clicked)  # type: ignore[arg-type]
        btn_layout.addWidget(self.start_button)

        layout.addLayout(btn_layout)
        layout.addStretch(1)

    def _setup_settings_tab(self) -> None:
        layout = QVBoxLayout(self.settings_tab)

        header = QLabel("⚙️ 처리 설정")
        header.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(header)

        layout.addSpacing(8)

        info = QLabel(
            "Whisper 모델과 오디오 청크 크기를 조정할 수 있습니다.\n"
            "설정을 변경한 뒤 저장하면 이후 작업부터 적용됩니다."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addSpacing(12)

        # 청크 크기 (분)
        chunk_layout = QHBoxLayout()
        chunk_label = QLabel("오디오 청크 크기 (분):")
        from PyQt6.QtWidgets import QSpinBox

        self.chunk_spin = QSpinBox()
        self.chunk_spin.setRange(1, 60)
        self.chunk_spin.setValue(config.CHUNK_DURATION_MINUTES)
        chunk_layout.addWidget(chunk_label)
        chunk_layout.addWidget(self.chunk_spin)
        chunk_layout.addStretch(1)
        layout.addLayout(chunk_layout)

        layout.addSpacing(8)

        # Whisper 모델 선택
        model_layout = QHBoxLayout()
        model_label = QLabel("Whisper 모델:")
        from PyQt6.QtWidgets import QComboBox

        self.model_combo = QComboBox()
        models = ["tiny", "base", "small", "medium", "large"]
        self.model_combo.addItems(models)
        try:
            current_index = models.index(config.WHISPER_MODEL)
        except ValueError:
            current_index = models.index("base")
        self.model_combo.setCurrentIndex(current_index)
        model_layout.addWidget(model_label)
        model_layout.addWidget(self.model_combo)
        model_layout.addStretch(1)
        layout.addLayout(model_layout)

        layout.addSpacing(16)

        save_btn = QPushButton("💾 설정 저장")
        save_btn.clicked.connect(self.on_save_settings_clicked)  # type: ignore[arg-type]
        layout.addWidget(save_btn)

        layout.addStretch(1)

    def _setup_progress_tab(self) -> None:
        layout = QVBoxLayout(self.progress_tab)

        header = QLabel("📊 처리 진행상황")
        header.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(header)

        layout.addSpacing(8)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        layout.addSpacing(8)

        self.label_overall = QLabel("전체 진행률: 0.0%")
        self.label_stage = QLabel("현재 단계: -")
        self.label_elapsed = QLabel("경과 시간: -")
        self.label_remaining = QLabel("예상 남은 시간: -")

        for lbl in (self.label_overall, self.label_stage, self.label_elapsed, self.label_remaining):
            layout.addWidget(lbl)

        layout.addSpacing(8)

        self.stage_text = QPlainTextEdit()
        self.stage_text.setReadOnly(True)
        self.stage_text.setPlaceholderText("단계별 상세 진행 로그가 여기에 표시됩니다.")
        layout.addWidget(self.stage_text, stretch=1)

    def _setup_result_tab(self) -> None:
        layout = QVBoxLayout(self.result_tab)

        header = QLabel("📄 전사 결과")
        header.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(header)

        layout.addSpacing(8)

        self.result_info_label = QLabel("아직 실행된 작업이 없습니다.")
        self.result_info_label.setWordWrap(True)
        layout.addWidget(self.result_info_label)

        layout.addSpacing(8)

        self.transcript_edit = QPlainTextEdit()
        self.transcript_edit.setReadOnly(True)
        self.transcript_edit.setPlaceholderText("전사된 전체 텍스트가 여기에 표시됩니다.")
        layout.addWidget(self.transcript_edit, stretch=1)

        layout.addSpacing(8)

        btn_layout = QHBoxLayout()

        self.btn_open_file = QPushButton("📄 텍스트 파일 열기")
        self.btn_open_folder = QPushButton("📂 출력 폴더 열기")

        self.btn_open_file.clicked.connect(self.on_open_file_clicked)  # type: ignore[arg-type]
        self.btn_open_folder.clicked.connect(self.on_open_folder_clicked)  # type: ignore[arg-type]

        btn_layout.addWidget(self.btn_open_file)
        btn_layout.addWidget(self.btn_open_folder)
        btn_layout.addStretch(1)

        layout.addLayout(btn_layout)

    # ------------------------------------------------------------------
    # 이벤트 핸들러
    # ------------------------------------------------------------------
    def on_start_clicked(self) -> None:
        url = self.url_edit.text().strip()
        if not url:
            QMessageBox.warning(self, "입력 오류", "YouTube URL을 입력해주세요.")
            return

        if self.worker is not None and self.worker.isRunning():
            QMessageBox.information(self, "알림", "이미 변환 작업이 진행 중입니다.")
            return

        # 출력 디렉토리 안내
        config.validate_settings()
        outputs_dir = config.OUTPUTS_DIR
        logger.info(f"출력 디렉토리: {outputs_dir}")

        self._reset_progress_ui()

        self.worker = ProcessingWorker(url, parent=self)
        self.worker.progress.connect(self.on_progress_updated)  # type: ignore[arg-type]
        self.worker.finished.connect(self.on_processing_finished)  # type: ignore[arg-type]
        self.worker.error.connect(self.on_processing_error)  # type: ignore[arg-type]

        self.start_button.setEnabled(False)
        self.tabs.setCurrentWidget(self.progress_tab)

        self.worker.start()

    def on_save_settings_clicked(self) -> None:
        """설정 탭에서 변경된 값을 config에 반영"""
        new_chunk = self.chunk_spin.value()
        new_model = self.model_combo.currentText()

        config.CHUNK_DURATION_MINUTES = int(new_chunk)
        config.WHISPER_MODEL = new_model

        QMessageBox.information(self, "저장 완료", "설정이 저장되었습니다.\n다음 작업부터 적용됩니다.")

    def on_progress_updated(self, summary: Dict[str, Any]) -> None:
        overall = float(summary.get("overall_progress", 0.0))
        self.progress_bar.setValue(int(overall))
        self.label_overall.setText(f"전체 진행률: {overall:.1f}%")

        current_stage_key = summary.get("current_stage") or "-"
        stage_display = self._get_stage_display_name(current_stage_key)
        self.label_stage.setText(f"현재 단계: {stage_display}")

        elapsed = summary.get("elapsed_time") or "-"
        remaining = summary.get("estimated_remaining") or "-"
        self.label_elapsed.setText(f"경과 시간: {elapsed}")
        self.label_remaining.setText(f"예상 남은 시간: {remaining}")

        # 단계별 정보 간단 로그
        stages = summary.get("stages", {})
        lines = []
        for stage_name, info in stages.items():
            emoji = {
                "pending": "⏳",
                "in_progress": "🔄",
                "completed": "✅",
                "failed": "❌",
            }.get(info.get("status", ""), "❓")
            display_name = self._get_stage_display_name(stage_name)
            progress = info.get("progress", 0.0)
            line = f"{emoji} {display_name} - {progress:.1f}%"
            if info.get("error"):
                line += f" (오류: {info['error']})"
            lines.append(line)

        self.stage_text.setPlainText("\n".join(lines))

    def on_processing_finished(self, result: Dict[str, Any]) -> None:
        self.start_button.setEnabled(True)
        self.last_result = result

        if not result.get("success"):
            QMessageBox.warning(self, "실패", "처리 중 문제가 발생했습니다. 로그를 확인해주세요.")
            return

        video_info = result.get("video_info") or {}
        transcript = result.get("transcript") or ""
        output_file = result.get("output_file")

        title = video_info.get("title", "제목 없음")
        uploader = video_info.get("uploader", "")
        duration = (video_info.get("duration") or 0) / 60

        info_text = f"제목: {title}\n채널: {uploader}\n영상 길이: {duration:.1f}분"
        if output_file:
            info_text += f"\n저장 위치: {output_file}"
        self.result_info_label.setText(info_text)

        self.transcript_edit.setPlainText(transcript)
        self.tabs.setCurrentWidget(self.result_tab)

        QMessageBox.information(self, "완료", "텍스트 변환이 완료되었습니다.")

    def on_processing_error(self, message: str) -> None:
        self.start_button.setEnabled(True)
        QMessageBox.critical(self, "오류", f"처리 중 오류가 발생했습니다:\n{message}")

    def on_open_file_clicked(self) -> None:
        if not self.last_result:
            QMessageBox.information(self, "알림", "열 수 있는 결과 파일이 없습니다.")
            return

        output_file = self.last_result.get("output_file")
        if not output_file:
            QMessageBox.information(self, "알림", "결과 파일 경로 정보가 없습니다.")
            return

        path = Path(output_file)
        if not path.exists():
            QMessageBox.warning(self, "경고", "저장된 텍스트 파일을 찾을 수 없습니다.")
            return

        try:
            os.startfile(str(path))  # Windows 전용
        except Exception as e:  # pylint: disable=broad-except
            logger.error(f"파일 열기 실패: {e}")
            QMessageBox.warning(self, "경고", f"파일을 열 수 없습니다:\n{e}")

    def on_open_folder_clicked(self) -> None:
        if self.last_result and self.last_result.get("output_file"):
            path = Path(self.last_result["output_file"]).parent
        else:
            path = config.OUTPUTS_DIR

        if not path.exists():
            QMessageBox.warning(self, "경고", "출력 폴더를 찾을 수 없습니다.")
            return

        try:
            os.startfile(str(path))  # Windows 전용
        except Exception as e:  # pylint: disable=broad-except
            logger.error(f"폴더 열기 실패: {e}")
            QMessageBox.warning(self, "경고", f"폴더를 열 수 없습니다:\n{e}")

    # ------------------------------------------------------------------
    # 유틸리티
    # ------------------------------------------------------------------
    def _reset_progress_ui(self) -> None:
        self.progress_bar.setValue(0)
        self.label_overall.setText("전체 진행률: 0.0%")
        self.label_stage.setText("현재 단계: -")
        self.label_elapsed.setText("경과 시간: -")
        self.label_remaining.setText("예상 남은 시간: -")
        self.stage_text.clear()

    def _get_stage_display_name(self, stage_name: str) -> str:
        mapping = {
            ProcessingStage.INITIALIZATION.value: "초기화",
            ProcessingStage.VIDEO_INFO.value: "영상 정보 수집",
            ProcessingStage.DOWNLOAD.value: "오디오 다운로드",
            ProcessingStage.AUDIO_SPLIT.value: "오디오 분할",
            ProcessingStage.TRANSCRIPTION.value: "음성 인식",
            ProcessingStage.SUMMARIZATION.value: "요약 생성",
            ProcessingStage.NOTION_WRITING.value: "Notion 페이지 작성",
            ProcessingStage.COMPLETION.value: "처리 완료",
            "-": "-",
        }
        return mapping.get(stage_name, stage_name)


def main() -> None:
    """애플리케이션 진입점"""
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

