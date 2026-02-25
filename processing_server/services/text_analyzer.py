"""
Text Analyzer Service for Multilingual Content Detection

This module provides language detection and text analysis capabilities for
Korean (Hangul), Hanja (Chinese characters), English, Japanese, and Chinese scripts.
"""

import re
import time
from typing import List, Tuple, Optional
from dataclasses import dataclass
from langdetect import detect_langs, LangDetectException
import unicodedata


@dataclass
class LanguageInfo:
    """Language detection result with script and confidence information."""
    language_code: str  # ISO 639-1 code (ko, en, ja, zh)
    script: str  # Script name: 'Hangul', 'Hanja', 'Latin', 'Hiragana', 'Katakana', 'CJK'
    confidence: float  # Confidence score 0.0-1.0
    char_range: Tuple[int, int]  # Character range (start, end)


@dataclass
class Boundary:
    """Language transition boundary marker."""
    position: int  # Character position of boundary
    from_language: str  # Language code before boundary
    to_language: str  # Language code after boundary


class TextAnalyzer:
    """
    Analyzes text for language detection and script identification.
    
    Supports:
    - Korean (Hangul): U+AC00 to U+D7AF
    - Hanja (Chinese characters): U+4E00 to U+9FFF
    - Japanese Hiragana: U+3040 to U+309F
    - Japanese Katakana: U+30A0 to U+30FF
    - Latin (English and others): U+0000 to U+007F (Basic Latin)
    - CJK Unified Ideographs: U+4E00 to U+9FFF
    """
    
    # Unicode ranges for script detection
    HANGUL_RANGE = (0xAC00, 0xD7AF)
    HANJA_RANGE = (0x4E00, 0x9FFF)
    HIRAGANA_RANGE = (0x3040, 0x309F)
    KATAKANA_RANGE = (0x30A0, 0x30FF)
    LATIN_RANGE = (0x0000, 0x007F)
    
    def __init__(self):
        """Initialize the TextAnalyzer."""
        pass
    
    def detect_languages(self, text: str) -> List[LanguageInfo]:
        """
        Detect all languages present in text.
        
        Uses both Unicode script detection and langdetect library for
        comprehensive language identification.
        
        Args:
            text: Text content to analyze
            
        Returns:
            List of LanguageInfo with language codes, scripts, and confidence scores
            
        Example:
            >>> analyzer = TextAnalyzer()
            >>> results = analyzer.detect_languages("Hello 안녕하세요")
            >>> [r.language_code for r in results]
            ['en', 'ko']
        """
        if not text or not text.strip():
            return []
        
        languages = []
        
        # First, detect scripts using Unicode ranges
        script_info = self._detect_scripts(text)
        
        # Then use langdetect for language identification
        try:
            lang_probs = detect_langs(text)
            lang_map = {lang.lang: lang.prob for lang in lang_probs}
        except LangDetectException:
            # If langdetect fails, fall back to script-based detection
            lang_map = {}
        
        # Combine script detection with language detection
        for script, char_range, char_count in script_info:
            if char_count == 0:
                continue
            
            # Map script to language code
            if script == 'Hangul':
                lang_code = 'ko'
                confidence = lang_map.get('ko', 0.9)
            elif script == 'Hanja':
                # Hanja could be Korean, Chinese, or Japanese
                # Use langdetect to disambiguate
                if 'ko' in lang_map and lang_map['ko'] > 0.3:
                    lang_code = 'ko'
                    confidence = lang_map['ko']
                elif 'zh-cn' in lang_map or 'zh-tw' in lang_map:
                    lang_code = 'zh'
                    confidence = max(lang_map.get('zh-cn', 0), lang_map.get('zh-tw', 0))
                elif 'ja' in lang_map:
                    lang_code = 'ja'
                    confidence = lang_map['ja']
                else:
                    lang_code = 'zh'  # Default to Chinese for Hanja
                    confidence = 0.7
            elif script in ['Hiragana', 'Katakana']:
                lang_code = 'ja'
                confidence = lang_map.get('ja', 0.9)
            elif script == 'Latin':
                # Use langdetect for Latin script languages
                # Prioritize English, but could be other languages
                if 'en' in lang_map:
                    lang_code = 'en'
                    confidence = lang_map['en']
                elif lang_map:
                    # Use the most probable Latin-script language
                    latin_langs = {k: v for k, v in lang_map.items() 
                                 if k in ['en', 'es', 'fr', 'de', 'it', 'pt']}
                    if latin_langs:
                        lang_code = max(latin_langs, key=latin_langs.get)
                        confidence = latin_langs[lang_code]
                    else:
                        lang_code = 'en'
                        confidence = 0.5
                else:
                    lang_code = 'en'
                    confidence = 0.5
            elif script == 'CJK':
                # CJK Unified Ideographs - use langdetect
                if 'zh-cn' in lang_map or 'zh-tw' in lang_map:
                    lang_code = 'zh'
                    confidence = max(lang_map.get('zh-cn', 0), lang_map.get('zh-tw', 0))
                elif 'ja' in lang_map:
                    lang_code = 'ja'
                    confidence = lang_map['ja']
                elif 'ko' in lang_map:
                    lang_code = 'ko'
                    confidence = lang_map['ko']
                else:
                    lang_code = 'zh'
                    confidence = 0.6
            else:
                continue
            
            languages.append(LanguageInfo(
                language_code=lang_code,
                script=script,
                confidence=confidence,
                char_range=char_range
            ))
        
        # Deduplicate languages (keep highest confidence)
        unique_languages = {}
        for lang_info in languages:
            key = (lang_info.language_code, lang_info.script)
            if key not in unique_languages or lang_info.confidence > unique_languages[key].confidence:
                unique_languages[key] = lang_info
        
        return list(unique_languages.values())
    
    def _detect_scripts(self, text: str) -> List[Tuple[str, Tuple[int, int], int]]:
        """
        Detect Unicode scripts present in text.
        
        Args:
            text: Text to analyze
            
        Returns:
            List of tuples: (script_name, (start_pos, end_pos), char_count)
        """
        scripts = {
            'Hangul': 0,
            'Hanja': 0,
            'Hiragana': 0,
            'Katakana': 0,
            'Latin': 0,
            'CJK': 0
        }
        
        first_pos = {script: None for script in scripts}
        last_pos = {script: None for script in scripts}
        
        for i, char in enumerate(text):
            code_point = ord(char)
            
            if self.HANGUL_RANGE[0] <= code_point <= self.HANGUL_RANGE[1]:
                script = 'Hangul'
            elif self.HANJA_RANGE[0] <= code_point <= self.HANJA_RANGE[1]:
                script = 'Hanja'
            elif self.HIRAGANA_RANGE[0] <= code_point <= self.HIRAGANA_RANGE[1]:
                script = 'Hiragana'
            elif self.KATAKANA_RANGE[0] <= code_point <= self.KATAKANA_RANGE[1]:
                script = 'Katakana'
            elif self.LATIN_RANGE[0] <= code_point <= self.LATIN_RANGE[1]:
                if char.isalpha():  # Only count alphabetic Latin characters
                    script = 'Latin'
                else:
                    continue
            else:
                continue
            
            scripts[script] += 1
            if first_pos[script] is None:
                first_pos[script] = i
            last_pos[script] = i
        
        result = []
        for script, count in scripts.items():
            if count > 0:
                start = first_pos[script]
                end = last_pos[script] + 1
                result.append((script, (start, end), count))
        
        return result
    
    def detect_query_language(self, query: str) -> str:
        """
        Quickly detect primary language of a query (<100ms).
        
        Uses a fast heuristic approach based on Unicode script detection
        for performance, falling back to langdetect only if needed.
        
        Args:
            query: User query text
            
        Returns:
            Primary language code (ko, en, ja, zh)
            
        Example:
            >>> analyzer = TextAnalyzer()
            >>> analyzer.detect_query_language("안녕하세요")
            'ko'
            >>> analyzer.detect_query_language("Hello world")
            'en'
        """
        start_time = time.time()
        
        if not query or not query.strip():
            return 'en'  # Default to English for empty queries
        
        # Fast script-based detection
        script_counts = {
            'Hangul': 0,
            'Hanja': 0,
            'Hiragana': 0,
            'Katakana': 0,
            'Latin': 0
        }
        
        for char in query:
            code_point = ord(char)
            
            if self.HANGUL_RANGE[0] <= code_point <= self.HANGUL_RANGE[1]:
                script_counts['Hangul'] += 1
            elif self.HANJA_RANGE[0] <= code_point <= self.HANJA_RANGE[1]:
                script_counts['Hanja'] += 1
            elif self.HIRAGANA_RANGE[0] <= code_point <= self.HIRAGANA_RANGE[1]:
                script_counts['Hiragana'] += 1
            elif self.KATAKANA_RANGE[0] <= code_point <= self.KATAKANA_RANGE[1]:
                script_counts['Katakana'] += 1
            elif self.LATIN_RANGE[0] <= code_point <= self.LATIN_RANGE[1] and char.isalpha():
                script_counts['Latin'] += 1
        
        # Determine primary language based on script counts
        if script_counts['Hangul'] > 0:
            return 'ko'
        elif script_counts['Hiragana'] > 0 or script_counts['Katakana'] > 0:
            return 'ja'
        elif script_counts['Hanja'] > 0:
            # Hanja alone is ambiguous, use langdetect
            try:
                lang_probs = detect_langs(query)
                if lang_probs:
                    primary_lang = lang_probs[0].lang
                    if primary_lang in ['ko', 'ja']:
                        return primary_lang
                    elif primary_lang in ['zh-cn', 'zh-tw']:
                        return 'zh'
            except LangDetectException:
                pass
            return 'zh'  # Default to Chinese for Hanja
        elif script_counts['Latin'] > 0:
            # For Latin script, use langdetect for better accuracy
            try:
                lang_probs = detect_langs(query)
                if lang_probs:
                    return lang_probs[0].lang
            except LangDetectException:
                pass
            return 'en'  # Default to English
        
        # If no recognizable script, default to English
        return 'en'
    
    def find_language_boundaries(self, text: str) -> List[Boundary]:
        """
        Identify language transition points in text.
        
        Detects where text transitions from one language to another,
        useful for avoiding mid-sentence splits during chunking.
        
        Args:
            text: Text content to analyze
            
        Returns:
            List of Boundary objects marking language transitions
            
        Example:
            >>> analyzer = TextAnalyzer()
            >>> boundaries = analyzer.find_language_boundaries("Hello 안녕하세요 world")
            >>> len(boundaries)
            2
        """
        if not text or len(text) < 2:
            return []
        
        boundaries = []
        
        # Detect script for each character
        char_scripts = []
        for char in text:
            code_point = ord(char)
            
            if self.HANGUL_RANGE[0] <= code_point <= self.HANGUL_RANGE[1]:
                script = 'ko'
            elif self.HANJA_RANGE[0] <= code_point <= self.HANJA_RANGE[1]:
                script = 'cjk'
            elif self.HIRAGANA_RANGE[0] <= code_point <= self.HIRAGANA_RANGE[1]:
                script = 'ja'
            elif self.KATAKANA_RANGE[0] <= code_point <= self.KATAKANA_RANGE[1]:
                script = 'ja'
            elif self.LATIN_RANGE[0] <= code_point <= self.LATIN_RANGE[1] and char.isalpha():
                script = 'en'
            else:
                script = 'other'  # Whitespace, punctuation, etc.
            
            char_scripts.append(script)
        
        # Find transitions between different scripts
        current_script = None
        for i, script in enumerate(char_scripts):
            if script == 'other':
                continue  # Skip whitespace and punctuation
            
            if current_script is not None and script != current_script and current_script != 'other':
                # Found a transition
                boundaries.append(Boundary(
                    position=i,
                    from_language=current_script,
                    to_language=script
                ))
            
            current_script = script
        
        return boundaries
    
    def is_hangul(self, char: str) -> bool:
        """Check if a character is Hangul (Korean)."""
        if not char:
            return False
        code_point = ord(char)
        return self.HANGUL_RANGE[0] <= code_point <= self.HANGUL_RANGE[1]
    
    def is_hanja(self, char: str) -> bool:
        """Check if a character is Hanja (Chinese character)."""
        if not char:
            return False
        code_point = ord(char)
        return self.HANJA_RANGE[0] <= code_point <= self.HANJA_RANGE[1]
    
    def is_latin(self, char: str) -> bool:
        """Check if a character is Latin script."""
        if not char:
            return False
        code_point = ord(char)
        return self.LATIN_RANGE[0] <= code_point <= self.LATIN_RANGE[1] and char.isalpha()
    
    def is_cjk(self, char: str) -> bool:
        """Check if a character is CJK Unified Ideograph."""
        if not char:
            return False
        code_point = ord(char)
        return self.HANJA_RANGE[0] <= code_point <= self.HANJA_RANGE[1]
