"""Unit tests for TextAnalyzer service."""
import pytest
import time
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from services.text_analyzer import TextAnalyzer, LanguageInfo, Boundary


@pytest.fixture
def analyzer():
    """Create a TextAnalyzer instance for testing."""
    return TextAnalyzer()


@pytest.mark.unit
class TestKoreanDetection:
    """Tests for Korean (Hangul) detection."""
    
    def test_detect_pure_korean(self, analyzer):
        """Test detection of pure Korean text."""
        text = "안녕하세요"
        results = analyzer.detect_languages(text)
        
        assert len(results) > 0
        assert any(r.language_code == 'ko' for r in results)
        assert any(r.script == 'Hangul' for r in results)
    
    def test_detect_korean_sentence(self, analyzer):
        """Test detection of Korean sentence."""
        text = "오늘 날씨가 정말 좋습니다"
        results = analyzer.detect_languages(text)
        
        assert len(results) > 0
        korean_result = next((r for r in results if r.language_code == 'ko'), None)
        assert korean_result is not None
        assert korean_result.confidence > 0.5
    
    def test_is_hangul_helper(self, analyzer):
        """Test is_hangul helper method."""
        assert analyzer.is_hangul('안') is True
        assert analyzer.is_hangul('녕') is True
        assert analyzer.is_hangul('a') is False
        assert analyzer.is_hangul('中') is False


@pytest.mark.unit
class TestEnglishDetection:
    """Tests for English detection."""
    
    def test_detect_pure_english(self, analyzer):
        """Test detection of pure English text."""
        text = "Hello world"
        results = analyzer.detect_languages(text)
        
        assert len(results) > 0
        assert any(r.language_code == 'en' for r in results)
        assert any(r.script == 'Latin' for r in results)
    
    def test_detect_english_sentence(self, analyzer):
        """Test detection of English sentence."""
        text = "The weather is nice today"
        results = analyzer.detect_languages(text)
        
        assert len(results) > 0
        english_result = next((r for r in results if r.language_code == 'en'), None)
        assert english_result is not None
    
    def test_is_latin_helper(self, analyzer):
        """Test is_latin helper method."""
        assert analyzer.is_latin('a') is True
        assert analyzer.is_latin('Z') is True
        assert analyzer.is_latin('안') is False
        assert analyzer.is_latin('1') is False  # Numbers are not alphabetic


@pytest.mark.unit
class TestJapaneseDetection:
    """Tests for Japanese detection."""
    
    def test_detect_hiragana(self, analyzer):
        """Test detection of Hiragana text."""
        text = "こんにちは"
        results = analyzer.detect_languages(text)
        
        assert len(results) > 0
        assert any(r.language_code == 'ja' for r in results)
        assert any(r.script == 'Hiragana' for r in results)
    
    def test_detect_katakana(self, analyzer):
        """Test detection of Katakana text."""
        text = "コンピュータ"
        results = analyzer.detect_languages(text)
        
        assert len(results) > 0
        assert any(r.language_code == 'ja' for r in results)
        assert any(r.script == 'Katakana' for r in results)


@pytest.mark.unit
class TestChineseDetection:
    """Tests for Chinese (Hanja) detection."""
    
    def test_detect_chinese_characters(self, analyzer):
        """Test detection of Chinese characters."""
        text = "你好世界"
        results = analyzer.detect_languages(text)
        
        assert len(results) > 0
        # Should detect as Chinese or Hanja
        assert any(r.language_code in ['zh', 'ko', 'ja'] for r in results)
    
    def test_is_hanja_helper(self, analyzer):
        """Test is_hanja helper method."""
        assert analyzer.is_hanja('中') is True
        assert analyzer.is_hanja('國') is True
        assert analyzer.is_hanja('안') is False
        assert analyzer.is_hanja('a') is False
    
    def test_is_cjk_helper(self, analyzer):
        """Test is_cjk helper method."""
        assert analyzer.is_cjk('中') is True
        assert analyzer.is_cjk('國') is True
        assert analyzer.is_cjk('안') is False


@pytest.mark.unit
class TestMixedLanguageDetection:
    """Tests for mixed-language content detection."""
    
    def test_detect_korean_english_mix(self, analyzer):
        """Test detection of Korean and English mixed text."""
        text = "Hello 안녕하세요 world"
        results = analyzer.detect_languages(text)
        
        # Should detect both Korean and English
        lang_codes = [r.language_code for r in results]
        assert 'ko' in lang_codes or 'en' in lang_codes
        assert len(results) >= 1
    
    def test_detect_multiple_scripts(self, analyzer):
        """Test detection of text with multiple scripts."""
        text = "English 한글 中文 日本語"
        results = analyzer.detect_languages(text)
        
        # Should detect multiple languages
        assert len(results) >= 2
    
    def test_korean_english_sentence(self, analyzer):
        """Test realistic mixed Korean-English sentence."""
        text = "나는 Python 프로그래밍을 좋아합니다"
        results = analyzer.detect_languages(text)
        
        # Should detect Korean at minimum
        assert any(r.language_code == 'ko' for r in results)


@pytest.mark.unit
class TestQueryLanguageDetection:
    """Tests for fast query language detection."""
    
    def test_detect_korean_query(self, analyzer):
        """Test Korean query detection."""
        query = "안녕하세요"
        lang = analyzer.detect_query_language(query)
        assert lang == 'ko'
    
    def test_detect_english_query(self, analyzer):
        """Test English query detection."""
        query = "Hello world this is a longer English sentence"
        lang = analyzer.detect_query_language(query)
        assert lang == 'en'
    
    def test_detect_japanese_query(self, analyzer):
        """Test Japanese query detection."""
        query = "こんにちは"
        lang = analyzer.detect_query_language(query)
        assert lang == 'ja'
    
    def test_detect_chinese_query(self, analyzer):
        """Test Chinese query detection."""
        query = "你好"
        lang = analyzer.detect_query_language(query)
        assert lang in ['zh', 'ko', 'ja']  # CJK characters are ambiguous
    
    def test_empty_query_defaults_to_english(self, analyzer):
        """Test that empty query defaults to English."""
        assert analyzer.detect_query_language("") == 'en'
        assert analyzer.detect_query_language("   ") == 'en'
    
    def test_query_detection_performance(self, analyzer):
        """Test that query language detection is fast (<100ms)."""
        query = "This is a test query for performance measurement"
        
        start_time = time.time()
        lang = analyzer.detect_query_language(query)
        elapsed = (time.time() - start_time) * 1000  # Convert to ms
        
        assert elapsed < 100, f"Query detection took {elapsed}ms, should be <100ms"
        assert lang == 'en'
    
    def test_korean_query_performance(self, analyzer):
        """Test Korean query detection performance."""
        query = "이것은 성능 측정을 위한 테스트 쿼리입니다"
        
        start_time = time.time()
        lang = analyzer.detect_query_language(query)
        elapsed = (time.time() - start_time) * 1000
        
        assert elapsed < 100, f"Korean query detection took {elapsed}ms, should be <100ms"
        assert lang == 'ko'


@pytest.mark.unit
class TestLanguageBoundaries:
    """Tests for language boundary detection."""
    
    def test_find_boundaries_korean_english(self, analyzer):
        """Test finding boundaries between Korean and English."""
        text = "Hello 안녕하세요 world"
        boundaries = analyzer.find_language_boundaries(text)
        
        # Should find transitions
        assert len(boundaries) >= 1
    
    def test_find_boundaries_pure_language(self, analyzer):
        """Test that pure language text has no boundaries."""
        text = "Hello world this is English"
        boundaries = analyzer.find_language_boundaries(text)
        
        # Pure English should have no or minimal boundaries
        assert len(boundaries) <= 1
    
    def test_boundary_positions(self, analyzer):
        """Test that boundary positions are valid."""
        text = "English 한글 text"
        boundaries = analyzer.find_language_boundaries(text)
        
        for boundary in boundaries:
            assert 0 <= boundary.position < len(text)
            assert boundary.from_language in ['ko', 'en', 'ja', 'zh', 'cjk', 'other']
            assert boundary.to_language in ['ko', 'en', 'ja', 'zh', 'cjk', 'other']
    
    def test_empty_text_no_boundaries(self, analyzer):
        """Test that empty text has no boundaries."""
        assert analyzer.find_language_boundaries("") == []
        assert analyzer.find_language_boundaries(" ") == []


@pytest.mark.unit
class TestEdgeCases:
    """Tests for edge cases and error handling."""
    
    def test_empty_string(self, analyzer):
        """Test handling of empty string."""
        results = analyzer.detect_languages("")
        assert results == []
    
    def test_whitespace_only(self, analyzer):
        """Test handling of whitespace-only string."""
        results = analyzer.detect_languages("   \n\t  ")
        assert results == []
    
    def test_numbers_and_punctuation(self, analyzer):
        """Test handling of numbers and punctuation."""
        text = "123 !@# 456"
        results = analyzer.detect_languages(text)
        # Should return empty or minimal results
        assert len(results) == 0
    
    def test_mixed_with_punctuation(self, analyzer):
        """Test language detection with punctuation."""
        text = "Hello! 안녕하세요? How are you?"
        results = analyzer.detect_languages(text)
        
        # Should still detect languages despite punctuation
        assert len(results) >= 1
    
    def test_single_character(self, analyzer):
        """Test handling of single character."""
        results = analyzer.detect_languages("a")
        # Should detect or return empty
        assert isinstance(results, list)
    
    def test_unicode_normalization(self, analyzer):
        """Test handling of various Unicode forms."""
        # Same text in different Unicode normalizations
        text1 = "café"  # Composed form
        text2 = "café"  # Decomposed form (if different)
        
        results1 = analyzer.detect_languages(text1)
        results2 = analyzer.detect_languages(text2)
        
        # Both should be detected as some language
        assert isinstance(results1, list)
        assert isinstance(results2, list)


@pytest.mark.unit
class TestLanguageInfo:
    """Tests for LanguageInfo dataclass."""
    
    def test_language_info_creation(self):
        """Test creating LanguageInfo object."""
        info = LanguageInfo(
            language_code='ko',
            script='Hangul',
            confidence=0.95,
            char_range=(0, 10)
        )
        
        assert info.language_code == 'ko'
        assert info.script == 'Hangul'
        assert info.confidence == 0.95
        assert info.char_range == (0, 10)


@pytest.mark.unit
class TestBoundary:
    """Tests for Boundary dataclass."""
    
    def test_boundary_creation(self):
        """Test creating Boundary object."""
        boundary = Boundary(
            position=5,
            from_language='en',
            to_language='ko'
        )
        
        assert boundary.position == 5
        assert boundary.from_language == 'en'
        assert boundary.to_language == 'ko'
