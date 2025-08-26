"""
Text Summarization Module using OpenAI GPT
OpenAI GPT API를 사용하여 텍스트 요약을 수행하는 모듈
"""
import time
from typing import List, Dict, Optional, Callable
from pathlib import Path
import json
from loguru import logger

try:
    import openai
    from openai import OpenAI
except ImportError:
    logger.warning("openai 라이브러리가 설치되지 않았습니다. pip install openai")
    OpenAI = None

from config import config
from .chunk_processor import ChunkProcessor


class TextSummarizer:
    """OpenAI GPT 기반 텍스트 요약 클래스"""
    
    def __init__(self, progress_callback: Optional[Callable] = None):
        self.progress_callback = progress_callback
        self.client = None
        self.chunk_processor = ChunkProcessor()
        self._initialize_client()
        
    def _initialize_client(self):
        """OpenAI 클라이언트 초기화"""
        try:
            if OpenAI is None:
                raise ImportError("openai 라이브러리가 설치되지 않았습니다.")
            
            if not config.OPENAI_API_KEY:
                raise ValueError("OpenAI API 키가 설정되지 않았습니다.")
            
            self.client = OpenAI(api_key=config.OPENAI_API_KEY)
            logger.success("OpenAI 클라이언트 초기화 완료")
            
        except Exception as e:
            logger.error(f"OpenAI 클라이언트 초기화 실패: {e}")
            self.client = None
    
    def summarize_long_text(self, text: str) -> Dict[str, any]:
        """
        긴 텍스트의 단계별 요약
        
        Args:
            text: 요약할 원본 텍스트
            
        Returns:
            Dict: 요약 결과 (청크별, 중간, 최종 요약 포함)
        """
        if not self.client:
            logger.error("OpenAI 클라이언트가 초기화되지 않았습니다.")
            return {}
        
        logger.info("긴 텍스트 단계별 요약 시작")
        
        # 1단계: 텍스트를 청크로 분할
        text_chunks = self.chunk_processor.split_text_by_tokens(text)
        logger.info(f"텍스트 분할 완료: {len(text_chunks)}개 청크")
        
        # 2단계: 각 청크별 요약
        chunk_summaries = self._summarize_chunks(text_chunks)
        
        # 3단계: 중간 통합 요약 (청크가 많은 경우)
        if len(chunk_summaries) > 6:
            intermediate_summaries = self._create_intermediate_summaries(chunk_summaries)
        else:
            intermediate_summaries = chunk_summaries
        
        # 4단계: 최종 통합 요약
        final_summary = self._create_final_summary(intermediate_summaries)
        
        result = {
            "chunk_summaries": chunk_summaries,
            "intermediate_summaries": intermediate_summaries if len(chunk_summaries) > 6 else None,
            "final_summary": final_summary,
            "stats": {
                "original_length": len(text),
                "original_tokens": self.chunk_processor.get_token_count(text),
                "chunk_count": len(text_chunks),
                "final_summary_length": len(final_summary) if final_summary else 0
            }
        }
        
        logger.success("단계별 요약 완료")
        return result
    
    def _summarize_chunks(self, chunks: List[str]) -> List[str]:
        """청크별 요약 생성"""
        summaries = []
        total_chunks = len(chunks)
        
        logger.info(f"청크별 요약 시작: {total_chunks}개 청크")
        
        for i, chunk in enumerate(chunks):
            try:
                # 진행상황 업데이트
                if self.progress_callback:
                    progress = (i / total_chunks) * 50  # 전체 진행의 50%
                    self.progress_callback('summarization', progress)
                
                summary = self._summarize_single_chunk(chunk, i + 1)
                if summary:
                    summaries.append(summary)
                    logger.info(f"청크 {i+1}/{total_chunks} 요약 완료")
                else:
                    logger.warning(f"청크 {i+1} 요약 실패")
                
                # API 레이트 리미트 방지
                time.sleep(0.5)
                
            except Exception as e:
                logger.error(f"청크 {i+1} 요약 중 오류: {e}")
        
        logger.success(f"청크별 요약 완료: {len(summaries)}개 생성")
        return summaries
    
    def _summarize_single_chunk(self, text: str, chunk_number: int) -> Optional[str]:
        """단일 청크 요약"""
        try:
            prompt = f"""
다음은 강의나 발표의 일부입니다. 이 내용을 핵심만 간추려서 요약해주세요.

요약 지침:
- 주요 개념과 핵심 메시지 중심으로 정리
- 구체적인 예시나 부가 설명은 간소화
- 2-3개 문단으로 구성
- 명확하고 이해하기 쉬운 문장으로 작성

텍스트:
{text}

요약:
"""

            response = self.client.chat.completions.create(
                model=config.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": "당신은 텍스트 요약 전문가입니다. 주어진 텍스트의 핵심 내용을 간결하고 명확하게 요약합니다."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=config.SUMMARY_MAX_TOKENS,
                temperature=0.3
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"청크 요약 API 호출 실패: {e}")
            return None
    
    def _create_intermediate_summaries(self, chunk_summaries: List[str]) -> List[str]:
        """중간 통합 요약 생성 (청크가 많은 경우)"""
        logger.info("중간 통합 요약 생성 중")
        
        # 청크 요약들을 3-4개씩 그룹화
        group_size = 4
        groups = [chunk_summaries[i:i + group_size] for i in range(0, len(chunk_summaries), group_size)]
        
        intermediate_summaries = []
        
        for i, group in enumerate(groups):
            try:
                combined_text = "\n\n".join(group)
                
                prompt = f"""
다음은 강의나 발표의 여러 부분을 요약한 내용들입니다. 이들을 하나로 통합하여 일관성 있는 요약을 만들어주세요.

통합 지침:
- 중복되는 내용은 제거하고 핵심만 남기기
- 논리적 흐름에 맞게 재구성
- 3-4개 문단으로 구성
- 전체적인 맥락 유지

요약들:
{combined_text}

통합 요약:
"""

                response = self.client.chat.completions.create(
                    model=config.OPENAI_MODEL,
                    messages=[
                        {"role": "system", "content": "당신은 텍스트 통합 요약 전문가입니다. 여러 요약을 하나로 일관성 있게 통합합니다."},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=config.SUMMARY_MAX_TOKENS,
                    temperature=0.3
                )
                
                intermediate_summaries.append(response.choices[0].message.content.strip())
                logger.info(f"중간 요약 {i+1}/{len(groups)} 완료")
                
                # 진행상황 업데이트
                if self.progress_callback:
                    progress = 50 + (i / len(groups)) * 25  # 50-75%
                    self.progress_callback('summarization', progress)
                
                time.sleep(0.5)
                
            except Exception as e:
                logger.error(f"중간 요약 {i+1} 생성 실패: {e}")
        
        logger.success(f"중간 통합 요약 완료: {len(intermediate_summaries)}개 생성")
        return intermediate_summaries
    
    def _create_final_summary(self, summaries: List[str]) -> Optional[str]:
        """최종 통합 요약 생성"""
        if not summaries:
            return None
        
        logger.info("최종 통합 요약 생성 중")
        
        try:
            combined_text = "\n\n".join(summaries)
            
            prompt = f"""
다음은 강의나 발표의 전체 내용을 요약한 것들입니다. 이를 바탕으로 전체 내용의 핵심을 담은 최종 요약을 작성해주세요.

최종 요약 지침:
- 전체 강의/발표의 핵심 메시지와 주요 포인트 정리
- 논리적 구조로 체계적 구성 (도입-본론-결론)
- 5-7개 문단으로 구성
- 독자가 전체 내용을 이해할 수 있도록 완성도 높은 요약
- 구체적인 수치나 중요한 사실은 포함

요약들:
{combined_text}

최종 요약:
"""

            response = self.client.chat.completions.create(
                model=config.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": "당신은 최고급 텍스트 요약 전문가입니다. 전체 내용의 핵심을 완벽하게 담은 최종 요약을 작성합니다."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=config.FINAL_SUMMARY_MAX_TOKENS,
                temperature=0.2
            )
            
            # 진행상황 업데이트
            if self.progress_callback:
                self.progress_callback('summarization', 100)
            
            final_summary = response.choices[0].message.content.strip()
            logger.success("최종 요약 생성 완료")
            return final_summary
            
        except Exception as e:
            logger.error(f"최종 요약 생성 실패: {e}")
            return None
    
    def save_summary_result(self, result: Dict, output_path: Path) -> bool:
        """요약 결과를 JSON 파일로 저장"""
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            
            logger.info(f"요약 결과 저장: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"요약 결과 저장 실패: {e}")
            return False
    
    def load_summary_result(self, file_path: Path) -> Optional[Dict]:
        """저장된 요약 결과 로드"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                result = json.load(f)
            
            logger.info(f"요약 결과 로드: {file_path}")
            return result
            
        except Exception as e:
            logger.error(f"요약 결과 로드 실패: {e}")
            return None
    
    def create_structured_summary(self, text: str) -> Optional[str]:
        """
        3단계 구조화된 요약 생성
        
        Args:
            text: 요약할 원본 텍스트
            
        Returns:
            str: 구조화된 요약 (1단계→2단계→3단계→Q1,Q2,Q3)
        """
        if not self.client:
            logger.warning("OpenAI 클라이언트가 없어 기본 구조화 요약 사용")
            return self._create_fallback_structured_summary(text)
        
        try:
            logger.info("3단계 구조화된 요약 생성 시작")
            
            prompt = f"""
다음 텍스트를 아래 구조에 따라 정확히 요약해주세요:

✅ [구조화된 요약과 디테일 정리]

**1단계: 전체 주제 요약**
영상이나 텍스트 전체의 핵심 주제 또는 메시지를 한두 문장으로 간결하게 정리.

**2단계: 핵심 주제 목록**
주요 주장, 내용 흐름, 논리 전개 등을 목록으로 나열.

**3단계: 각 핵심 주제에 대한 세부 설명**
위 목록에 대한 구체적인 설명과 예시 내용과 스토리텔링을 포함.

**🔁 생각해볼만한 점 제시 (3개)**
관련 주제를 더 깊이 탐색할 수 있도록 굵은 글씨로 **Q1**, **Q2**, **Q3** 형태로 제시.

요약 원칙:
- 불필요한 반복 제거, 핵심 주장 명확화, 논리적 연결 필수
- 서론, 본론, 결론 또는 시간 순 구조 가능 (내용에 따라 판단)
- 3단계 정리 구조를 가능한 한 유지
- 중립적이되 핵심 주장을 살리는 요약
- 핵심 인사이트 또는 시사점은 요약 마지막에 정리

텍스트:
{text}

구조화된 요약:
"""

            response = self.client.chat.completions.create(
                model=config.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": "당신은 전문 텍스트 분석가입니다. 주어진 구조를 정확히 따라 체계적이고 통찰력 있는 요약을 작성합니다."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=config.FINAL_SUMMARY_MAX_TOKENS * 2,  # 구조화된 요약은 더 길 수 있음
                temperature=0.3
            )
            
            structured_summary = response.choices[0].message.content.strip()
            logger.success("3단계 구조화된 요약 생성 완료")
            return structured_summary
            
        except Exception as e:
            logger.error(f"구조화된 요약 생성 실패: {e}")
            return self._create_fallback_structured_summary(text)
    
    def create_narrative_summary(self, text: str) -> Optional[str]:
        """
        시간 순 내러티브 요약 생성
        
        Args:
            text: 요약할 원본 텍스트
            
        Returns:
            str: 시간 순 내러티브 요약
        """
        if not self.client:
            logger.warning("OpenAI 클라이언트가 없어 기본 내러티브 요약 사용")
            return self._create_fallback_narrative_summary(text)
        
        try:
            logger.info("시간 순 내러티브 요약 생성 시작")
            
            prompt = f"""
다음 텍스트를 영상의 흐름대로 정리한 "시간 순 내러티브 요약"으로 작성해주세요:

요약 원칙:
- 영상의 전개 순서를 유지하며 스토리텔링 방식으로 정리
- "처음에는...", "이어서...", "마지막으로..." 같은 시간적 연결어 사용
- 내용의 논리적 흐름과 발화자의 의도된 순서 보존
- 각 단계별 핵심 내용과 중요한 전환점 포함
- 청취자가 영상을 보지 않고도 전체 흐름을 이해할 수 있도록 작성

구성:
1. 도입부: 영상의 시작 부분과 주제 제시
2. 전개부: 주요 내용들의 시간 순 전개
3. 마무리: 결론이나 핵심 메시지

텍스트:
{text}

시간 순 내러티브 요약:
"""

            response = self.client.chat.completions.create(
                model=config.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": "당신은 스토리텔링 전문가입니다. 주어진 내용을 시간 순서에 따라 자연스러운 내러티브로 요약합니다."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=config.FINAL_SUMMARY_MAX_TOKENS,
                temperature=0.4
            )
            
            narrative_summary = response.choices[0].message.content.strip()
            logger.success("시간 순 내러티브 요약 생성 완료")
            return narrative_summary
            
        except Exception as e:
            logger.error(f"내러티브 요약 생성 실패: {e}")
            return self._create_fallback_narrative_summary(text)
    
    def _create_fallback_structured_summary(self, text: str) -> str:
        """OpenAI API 없이 기본 구조화 요약 생성"""
        logger.info("기본 구조화 요약 생성 (OpenAI API 없음)")
        
        # 텍스트를 문장 단위로 분할
        sentences = [s.strip() for s in text.split('.') if s.strip()]
        if not sentences:
            return "요약을 생성할 수 없습니다."
        
        # 기본 구조 생성
        total_sentences = len(sentences)
        
        # 1단계: 첫부분과 마지막 부분에서 주제 추출
        topic_sentences = sentences[:2] + sentences[-2:] if total_sentences > 4 else sentences[:2]
        topic_summary = '. '.join(topic_sentences[:2]) + '.'
        
        # 2단계: 중간 부분에서 핵심 주제들 추출 (매 10번째 문장)
        key_topics = []
        step = max(1, total_sentences // 5)
        for i in range(0, total_sentences, step):
            if i < total_sentences:
                key_topics.append(f"• {sentences[i]}")
        
        # 3단계: 더 자세한 설명 (더 많은 문장 포함)
        detail_sentences = sentences[total_sentences//4:total_sentences*3//4] if total_sentences > 8 else sentences
        details = '. '.join(detail_sentences[:3]) + '.'
        
        structured_summary = f"""✅ [구조화된 요약과 디테일 정리]

**1단계: 전체 주제 요약**
{topic_summary}

**2단계: 핵심 주제 목록**
{chr(10).join(key_topics[:5])}

**3단계: 각 핵심 주제에 대한 세부 설명**
{details}

**🔁 생각해볼만한 점 제시 (3개)**
**Q1: 이 내용의 핵심 아이디어를 실제 상황에 어떻게 적용할 수 있을까요?**
**Q2: 제시된 관점과 다른 시각에서 바라본다면 어떤 새로운 인사이트를 얻을 수 있을까요?**
**Q3: 이 주제와 관련해서 더 깊이 탐구해볼 만한 영역은 무엇일까요?**
"""
        
        return structured_summary
    
    def _create_fallback_narrative_summary(self, text: str) -> str:
        """OpenAI API 없이 기본 내러티브 요약 생성"""
        logger.info("기본 내러티브 요약 생성 (OpenAI API 없음)")
        
        sentences = [s.strip() for s in text.split('.') if s.strip()]
        if not sentences:
            return "요약을 생성할 수 없습니다."
        
        total_sentences = len(sentences)
        
        # 시간 순 구성
        intro = sentences[:2] if total_sentences > 6 else sentences[:1]
        middle = sentences[total_sentences//3:total_sentences*2//3] if total_sentences > 6 else sentences[1:-1]
        ending = sentences[-2:] if total_sentences > 4 else sentences[-1:]
        
        narrative_summary = f"""**처음에는** {'. '.join(intro)}.

**이어서** {'. '.join(middle[:3])}.

**마지막으로** {'. '.join(ending)}.

이를 통해 전체적인 내용의 흐름과 핵심 메시지를 파악할 수 있습니다."""
        
        return narrative_summary

    def get_api_status(self) -> Dict:
        """API 상태 확인"""
        if not self.client:
            return {"status": "not_initialized", "api_key": bool(config.OPENAI_API_KEY)}
        
        try:
            # 간단한 테스트 요청
            response = self.client.chat.completions.create(
                model=config.OPENAI_MODEL,
                messages=[{"role": "user", "content": "테스트"}],
                max_tokens=10
            )
            
            return {
                "status": "active",
                "model": config.OPENAI_MODEL,
                "api_key": True
            }
            
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "api_key": bool(config.OPENAI_API_KEY)
            } 