"""
Notion Writer Module - Notion API Integration
Notion API를 사용하여 페이지 생성 및 내용 작성을 담당하는 모듈
"""
import time
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime
from pathlib import Path
import re
from loguru import logger

try:
    from notion_client import Client
    from notion_client.errors import APIResponseError, RequestTimeoutError
except ImportError:
    logger.warning("notion-client 라이브러리가 설치되지 않았습니다. pip install notion-client")
    Client = None
    APIResponseError = RequestTimeoutError = Exception

from config import config


class NotionWriter:
    """Notion API 기반 페이지 작성 클래스"""
    
    def __init__(self, token: str = None, database_id: str = None, progress_callback: Optional[Callable] = None):
        """
        NotionWriter 초기화
        
        Args:
            token: Notion Integration Token
            database_id: Notion Database ID
            progress_callback: 진행상황 콜백 함수
        """
        self.token = token or config.NOTION_TOKEN
        self.database_id = database_id or config.NOTION_DATABASE_ID
        self.progress_callback = progress_callback
        self.client = None
        self._initialize_client()
    
    def _initialize_client(self):
        """Notion 클라이언트 초기화"""
        try:
            if Client is None:
                raise ImportError("notion-client 라이브러리가 설치되지 않았습니다.")
            
            if not self.token:
                raise ValueError("Notion Integration Token이 설정되지 않았습니다.")
            
            if not self.database_id:
                raise ValueError("Notion Database ID가 설정되지 않았습니다.")
            
            self.client = Client(auth=self.token)
            logger.success("Notion 클라이언트 초기화 완료")
            
        except Exception as e:
            logger.error(f"Notion 클라이언트 초기화 실패: {e}")
            self.client = None
    
    def validate_connection(self) -> Dict[str, Any]:
        """
        Notion API 연결 및 데이터베이스 접근 권한 검증
        
        Returns:
            Dict: 검증 결과 (status, message, details)
        """
        if not self.client:
            return {
                "status": "error",
                "message": "Notion 클라이언트가 초기화되지 않았습니다.",
                "details": "토큰이나 데이터베이스 ID를 확인해주세요."
            }
        
        try:
            # 데이터베이스 정보 조회로 연결 및 권한 확인
            database_info = self.client.databases.retrieve(database_id=self.database_id)
            
            return {
                "status": "success",
                "message": "Notion 연결이 성공적으로 확인되었습니다.",
                "details": {
                    "database_title": database_info.get("title", [{}])[0].get("plain_text", "Unknown"),
                    "database_id": self.database_id,
                    "can_create": True
                }
            }
            
        except APIResponseError as e:
            error_code = getattr(e, 'code', 'unknown')
            if error_code == 'object_not_found':
                return {
                    "status": "error",
                    "message": "데이터베이스를 찾을 수 없습니다.",
                    "details": f"Database ID가 올바른지 확인하거나, Integration이 해당 데이터베이스에 접근 권한이 있는지 확인해주세요. ID: {self.database_id}"
                }
            elif error_code == 'unauthorized':
                return {
                    "status": "error",
                    "message": "Notion API 접근 권한이 없습니다.",
                    "details": "Integration Token이 올바른지 확인하거나, 워크스페이스 접근 권한을 확인해주세요."
                }
            else:
                return {
                    "status": "error",
                    "message": f"Notion API 오류: {e}",
                    "details": f"오류 코드: {error_code}"
                }
                
        except Exception as e:
            return {
                "status": "error",
                "message": f"연결 검증 중 오류 발생: {e}",
                "details": "네트워크 연결이나 설정을 확인해주세요."
            }
    
    def create_video_summary_page(self, video_info: Dict, transcript: str, summary: str, 
                                  content_mode: str = "summary_only") -> Dict[str, Any]:
        """
        YouTube 영상 요약 페이지 생성
        
        Args:
            video_info: 영상 정보 딕셔너리
            transcript: 전체 전사 텍스트
            summary: 요약 텍스트 (구조화된 또는 내러티브)
            content_mode: 'summary_only' 또는 'full_with_summary'
            
        Returns:
            Dict: 페이지 생성 결과
        """
        if not self.client:
            return {
                "status": "error",
                "message": "Notion 클라이언트가 초기화되지 않았습니다.",
                "page_url": None
            }
        
        try:
            logger.info(f"Notion 페이지 생성 시작 - 모드: {content_mode}")
            
            # 진행상황 업데이트
            if self.progress_callback:
                self.progress_callback('notion_writing', 10)
            
            # 페이지 제목 생성
            page_title = self._sanitize_title(video_info.get('title', 'YouTube 영상 요약'))
            
            # 페이지 속성 설정
            page_properties = self._create_page_properties(video_info, page_title)
            
            # 진행상황 업데이트
            if self.progress_callback:
                self.progress_callback('notion_writing', 30)
            
            # 페이지 내용 블록 생성
            content_blocks = self._create_content_blocks(video_info, transcript, summary, content_mode)
            
            # 진행상황 업데이트
            if self.progress_callback:
                self.progress_callback('notion_writing', 60)
            
            # 페이지 생성
            page_response = self.client.pages.create(
                parent={"database_id": self.database_id},
                properties=page_properties,
                children=content_blocks
            )
            
            # 진행상황 업데이트
            if self.progress_callback:
                self.progress_callback('notion_writing', 100)
            
            page_url = page_response.get("url", "")
            logger.success(f"Notion 페이지 생성 완료: {page_url}")
            
            return {
                "status": "success",
                "message": "Notion 페이지가 성공적으로 생성되었습니다.",
                "page_url": page_url,
                "page_id": page_response.get("id", ""),
                "page_title": page_title
            }
            
        except APIResponseError as e:
            logger.error(f"Notion API 오류: {e}")
            return {
                "status": "error",
                "message": f"Notion API 오류: {e}",
                "page_url": None
            }
            
        except Exception as e:
            logger.error(f"페이지 생성 중 오류: {e}")
            return {
                "status": "error",
                "message": f"페이지 생성 실패: {e}",
                "page_url": None
            }
    
    def _sanitize_title(self, title: str) -> str:
        """페이지 제목 정리 (Notion 제한사항 고려)"""
        # Notion 페이지 제목은 최대 2000자
        if len(title) > 100:  # 적당한 길이로 제한
            title = title[:97] + "..."
        
        # 특수문자 정리
        title = re.sub(r'[^\w\s가-힣-]', '', title)
        title = re.sub(r'\s+', ' ', title).strip()
        
        return title or "YouTube 영상 요약"
    
    def _create_page_properties(self, video_info: Dict, title: str) -> Dict:
        """페이지 속성 생성"""
        properties = {
            "Title": {
                "title": [
                    {
                        "text": {
                            "content": title
                        }
                    }
                ]
            }
        }
        
        # 선택적 속성들 (데이터베이스 스키마에 따라 조정 필요)
        try:
            # 채널명
            if video_info.get('uploader'):
                properties["Channel"] = {
                    "rich_text": [
                        {
                            "text": {
                                "content": video_info['uploader'][:2000]  # Notion 제한
                            }
                        }
                    ]
                }
            
            # 영상 길이
            if video_info.get('duration'):
                duration_min = video_info['duration'] / 60
                properties["Duration"] = {
                    "number": round(duration_min, 1)
                }
            
            # 생성 날짜
            properties["Created"] = {
                "date": {
                    "start": datetime.now().isoformat()
                }
            }
            
        except Exception as e:
            logger.warning(f"페이지 속성 설정 중 일부 오류 (계속 진행): {e}")
        
        return properties
    
    def _create_content_blocks(self, video_info: Dict, transcript: str, summary: str, 
                              content_mode: str) -> List[Dict]:
        """페이지 내용 블록 생성"""
        blocks = []
        
        # 1. 영상 정보 섹션
        blocks.extend(self._create_video_info_blocks(video_info))
        
        # 2. 구분선
        blocks.append({
            "object": "block",
            "type": "divider",
            "divider": {}
        })
        
        # 3. 요약 섹션
        blocks.extend(self._create_summary_blocks(summary))
        
        # 4. 전체 텍스트 섹션 (full_with_summary 모드인 경우)
        if content_mode == "full_with_summary":
            blocks.append({
                "object": "block",
                "type": "divider",
                "divider": {}
            })
            blocks.extend(self._create_transcript_blocks(transcript))
        
        return blocks
    
    def _create_video_info_blocks(self, video_info: Dict) -> List[Dict]:
        """영상 정보 블록 생성"""
        blocks = []
        
        # 영상 정보 헤더
        blocks.append({
            "object": "block",
            "type": "heading_2",
            "heading_2": {
                "rich_text": [
                    {
                        "text": {
                            "content": "📺 영상 정보"
                        }
                    }
                ]
            }
        })
        
        # 영상 정보 내용
        info_text = []
        
        if video_info.get('title'):
            info_text.append(f"**제목:** {video_info['title']}")
        
        if video_info.get('uploader'):
            info_text.append(f"**채널:** {video_info['uploader']}")
        
        if video_info.get('duration'):
            duration_min = video_info['duration'] / 60
            info_text.append(f"**재생 시간:** {duration_min:.1f}분")
        
        video_url = video_info.get('original_url') or video_info.get('webpage_url', '')
        if video_url:
            info_text.append(f"**URL:** {video_url}")
        
        info_text.append(f"**변환 일시:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # 텍스트 블록으로 추가
        info_content = "\n".join(info_text)
        blocks.extend(self._text_to_blocks(info_content))
        
        return blocks
    
    def _create_summary_blocks(self, summary: str) -> List[Dict]:
        """요약 블록 생성"""
        blocks = []
        
        # 요약 헤더
        blocks.append({
            "object": "block",
            "type": "heading_2",
            "heading_2": {
                "rich_text": [
                    {
                        "text": {
                            "content": "📝 요약"
                        }
                    }
                ]
            }
        })
        
        # 요약 내용
        blocks.extend(self._text_to_blocks(summary))
        
        return blocks
    
    def _create_transcript_blocks(self, transcript: str) -> List[Dict]:
        """전체 전사 텍스트 블록 생성"""
        blocks = []
        
        # 전사 텍스트 헤더
        blocks.append({
            "object": "block",
            "type": "heading_2",
            "heading_2": {
                "rich_text": [
                    {
                        "text": {
                            "content": "📄 전체 텍스트"
                        }
                    }
                ]
            }
        })
        
        # 전사 텍스트 내용 (토글 블록으로 접을 수 있게)
        blocks.append({
            "object": "block",
            "type": "toggle",
            "toggle": {
                "rich_text": [
                    {
                        "text": {
                            "content": "전체 전사 텍스트 보기/접기"
                        }
                    }
                ],
                "children": self._text_to_blocks(transcript, is_child=True)
            }
        })
        
        return blocks
    
    def _text_to_blocks(self, text: str, is_child: bool = False) -> List[Dict]:
        """텍스트를 Notion 블록으로 변환"""
        blocks = []
        
        if not text.strip():
            return blocks
        
        # 텍스트를 단락으로 분할
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        
        for paragraph in paragraphs:
            if not paragraph:
                continue
            
            # 헤딩 감지 (**text** 형태)
            if paragraph.startswith('**') and paragraph.endswith('**') and len(paragraph) < 200:
                # 헤딩으로 처리
                heading_text = paragraph.strip('*').strip()
                blocks.append({
                    "object": "block",
                    "type": "heading_3",
                    "heading_3": {
                        "rich_text": [
                            {
                                "text": {
                                    "content": heading_text[:2000]  # Notion 제한
                                }
                            }
                        ]
                    }
                })
            elif paragraph.startswith('•') or paragraph.startswith('-'):
                # 불릿 리스트로 처리
                list_items = [item.strip() for item in paragraph.split('\n') if item.strip()]
                for item in list_items:
                    item_text = item.lstrip('•-').strip()
                    if item_text:
                        blocks.append({
                            "object": "block",
                            "type": "bulleted_list_item",
                            "bulleted_list_item": {
                                "rich_text": [
                                    {
                                        "text": {
                                            "content": item_text[:2000]
                                        }
                                    }
                                ]
                            }
                        })
            else:
                # 일반 단락으로 처리
                # Notion의 단일 블록 텍스트 제한을 고려하여 분할
                if len(paragraph) > 2000:
                    chunks = [paragraph[i:i+2000] for i in range(0, len(paragraph), 2000)]
                    for chunk in chunks:
                        blocks.append({
                            "object": "block",
                            "type": "paragraph",
                            "paragraph": {
                                "rich_text": [
                                    {
                                        "text": {
                                            "content": chunk
                                        }
                                    }
                                ]
                            }
                        })
                else:
                    blocks.append({
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [
                                {
                                    "text": {
                                        "content": paragraph
                                    }
                                }
                            ]
                        }
                    })
        
        return blocks
    
    def get_connection_status(self) -> Dict[str, Any]:
        """연결 상태 반환"""
        if not self.client:
            return {
                "connected": False,
                "message": "클라이언트가 초기화되지 않았습니다.",
                "token_set": bool(self.token),
                "database_id_set": bool(self.database_id)
            }
        
        validation_result = self.validate_connection()
        
        return {
            "connected": validation_result["status"] == "success",
            "message": validation_result["message"],
            "token_set": bool(self.token),
            "database_id_set": bool(self.database_id),
            "details": validation_result.get("details", {})
        }