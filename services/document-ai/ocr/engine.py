import cv2
import numpy as np
import torch
from typing import List, Optional, Tuple

PADDLE_AVAILABLE = False
try:
    import logging
    # Suppress verbose paddleocr logs since show_log=False is deprecated in newer versions
    logging.getLogger("ppocr").setLevel(logging.WARNING)
    import os
    # Disable oneDNN to avoid NotImplementedError on CPU in PaddlePaddle 3.x
    os.environ["PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT"] = "0"
    from paddleocr import PaddleOCR
    import paddle
    if paddle.__version__.startswith("3."):
        print("[OCR] PaddlePaddle 3.x detected on CPU. Disabling PaddleOCR to prevent oneDNN NotImplementedError crashes. Falling back to EasyOCR.")
        PADDLE_AVAILABLE = False
    else:
        PADDLE_AVAILABLE = True
        print("[OCR] PaddleOCR libraries imported successfully.")
except Exception:
    print("[OCR] PaddleOCR not available. Falling back to EasyOCR.")

# We will verify and load easyocr
import easyocr

# ─── Language Registry ───────────────────────────────────────────────────────
# Maps a common ISO-style language code to the backend-specific language codes.
# PaddleOCR uses its own language keys; EasyOCR uses different ones.
# Only languages supported by both backends (or at least one) are listed.
SUPPORTED_LANGUAGES = {
    # code:  (paddleocr_lang, easyocr_lang, display_name)
    "en":    ("en",     "en",    "English"),
    "hi":    ("hi",     "hi",    "Hindi"),
    "mr":    ("mr",     "mr",    "Marathi"),
    "ne":    ("ne",     "ne",    "Nepali"),
    "ta":    ("ta",     "ta",    "Tamil"),
    "te":    ("te",     "te",    "Telugu"),
    "kn":    ("kn",     "kn",    "Kannada"),
    "bn":    ("bn",     "bn",    "Bengali"),
    "gu":    ("gu",     "gu",    "Gujarati"),
    "pa":    ("pa",     "pa",    "Punjabi"),
    "ml":    (None,     "ml",    "Malayalam"),   # PaddleOCR doesn't support Malayalam
    "ur":    ("ur",     "ur",    "Urdu"),
    "ar":    ("ar",     "ar",    "Arabic"),
    "fr":    ("fr",     "fr",    "French"),
    "de":    ("german", "de",    "German"),
    "es":    ("es",     "es",    "Spanish"),
    "pt":    ("pt",     "pt",    "Portuguese"),
    "ru":    ("ru",     "ru",    "Russian"),
    "ja":    ("japan",  "ja",    "Japanese"),
    "ko":    ("korean", "ko",    "Korean"),
    "zh":    ("ch",     "ch_sim","Chinese (Simplified)"),
}

# Default languages for Indian KYC documents
DEFAULT_LANGUAGES = ["en", "hi"]


class OCREngine:
    def __init__(self, default_languages: Optional[List[str]] = None):
        """
        Multilingual OCR Engine with dual-pass strategy for Indian KYC documents.

        Indian identity documents (PAN, Aadhaar) always use Latin script for critical
        identifiers (PAN numbers, Aadhaar UIDs, dates) even when the rest of the card
        is printed in a regional language. This engine uses a dual-pass approach:

        1. **English-only pass** — always runs first to reliably extract structural data
           (numbers, dates, IDs) in Latin script.
        2. **Multilingual pass** — runs second with additional languages to capture names
           and other text in regional scripts (Devanagari, Tamil, etc.).

        Both passes are merged, with the English pass providing the baseline and the
        multilingual pass supplementing with additional text lines.

        Args:
            default_languages: Default language codes to use when none are specified.
                             Defaults to ["en", "hi"] for Indian KYC documents.
        """
        self.default_languages = default_languages or DEFAULT_LANGUAGES

        # Cache of initialized readers keyed by frozenset of language codes
        self._paddle_readers: dict = {}
        self._easy_readers: dict = {}

        # Track whether the default reader has been initialized (for startup health checks)
        self._initialized = False

    def _resolve_languages(self, languages: Optional[List[str]] = None) -> List[str]:
        """Resolves and validates the requested language list."""
        langs = languages or self.default_languages
        # Filter to supported languages and deduplicate while preserving order
        seen = set()
        resolved = []
        for lang in langs:
            code = lang.lower().strip()
            if code in SUPPORTED_LANGUAGES and code not in seen:
                resolved.append(code)
                seen.add(code)
            elif code not in SUPPORTED_LANGUAGES:
                print(f"[OCR] Warning: Unsupported language code '{code}' — skipping. Supported: {list(SUPPORTED_LANGUAGES.keys())}")
        # Always include English as a fallback
        if "en" not in seen:
            resolved.insert(0, "en")
        return resolved

    def _get_paddle_reader(self, lang_code: str = "en"):
        """Returns a cached PaddleOCR reader for a SINGLE language, or creates one.
        PaddleOCR only supports one language at a time."""
        if not PADDLE_AVAILABLE:
            return None

        paddle_code = SUPPORTED_LANGUAGES.get(lang_code, ("en",))[0]
        if paddle_code is None:
            return None

        if paddle_code in self._paddle_readers:
            return self._paddle_readers[paddle_code]

        use_gpu = torch.cuda.is_available()
        try:
            print(f"[OCR] Initializing PaddleOCR (lang={paddle_code}, use_gpu={use_gpu})...")
            reader = PaddleOCR(lang=paddle_code, use_textline_orientation=True, use_gpu=use_gpu)
            self._paddle_readers[paddle_code] = reader
            return reader
        except Exception as e:
            print(f"[OCR] Failed to initialize PaddleOCR for lang={paddle_code}: {str(e)}")
            self._paddle_readers[paddle_code] = None
            return None

    def _get_easy_reader(self, lang_codes: List[str]):
        """Returns a cached EasyOCR reader for the given language combo, or creates one."""
        # Map to EasyOCR language codes
        easy_langs = []
        for lang in lang_codes:
            easy_code = SUPPORTED_LANGUAGES[lang][1]
            if easy_code and easy_code not in easy_langs:
                easy_langs.append(easy_code)

        if not easy_langs:
            easy_langs = ["en"]

        cache_key = frozenset(easy_langs)
        if cache_key in self._easy_readers:
            return self._easy_readers[cache_key]

        use_gpu = torch.cuda.is_available()
        try:
            print(f"[OCR] Initializing EasyOCR Reader (langs={easy_langs}, use_gpu={use_gpu})...")
            reader = easyocr.Reader(easy_langs, gpu=use_gpu)
            self._easy_readers[cache_key] = reader
            return reader
        except Exception as e:
            print(f"[OCR] Failed to initialize EasyOCR Reader for langs={easy_langs}: {str(e)}")
            self._easy_readers[cache_key] = None
            return None

    def _lazy_init(self, languages: Optional[List[str]] = None):
        """
        Pre-initializes the OCR readers for the given (or default) languages.
        Called at startup for health checks and on first OCR call.

        Dual-pass strategy:
        - Always initializes an English-only reader for reliable structural data extraction.
        - Also initializes a multilingual reader if additional languages are requested.
        """
        langs = self._resolve_languages(languages)

        # 1. Always ensure an English-only reader exists (critical for PAN/Aadhaar numbers)
        paddle_en = self._get_paddle_reader("en")
        if paddle_en is None:
            self._get_easy_reader(["en"])

        # 2. If additional languages beyond English are requested, prepare a multilingual reader
        non_en_langs = [l for l in langs if l != "en"]
        if non_en_langs:
            # For EasyOCR: create a combined reader (it handles multiple scripts well)
            self._get_easy_reader(langs)
            # For PaddleOCR: pre-warm the first additional language reader
            if PADDLE_AVAILABLE:
                self._get_paddle_reader(non_en_langs[0])

        self._initialized = True

    def _resize_image_for_ocr(self, img: np.ndarray, max_dim: int = 1000) -> np.ndarray:
        """
        Resizes the image to a maximum dimension to optimize CPU OCR speeds.
        """
        if img is None or img.size == 0:
            return img
        h, w = img.shape[:2]
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            new_w = int(w * scale)
            new_h = int(h * scale)
            img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
            print(f"[OCR] Resized image from {w}x{h} to {new_w}x{new_h} to optimize CPU inference.")
        return img

    def _run_ocr_single(self, image: np.ndarray, lang_codes: List[str]) -> Tuple[str, float]:
        """Runs OCR with the given language codes on a single image. Returns (text, confidence)."""
        # Try PaddleOCR first (English-only since it's single-lang)
        if len(lang_codes) == 1:
            paddle_reader = self._get_paddle_reader(lang_codes[0])
            if paddle_reader is not None:
                try:
                    result = paddle_reader.ocr(image)
                    if result and result[0]:
                        page_result = result[0]
                        texts = page_result.get('rec_texts', [])
                        confs = page_result.get('rec_scores', [])
                        full_text = " ".join(texts).strip()
                        avg_conf = float(np.mean(confs)) if confs else 0.0
                        if full_text:
                            return full_text, avg_conf
                except Exception as e:
                    print(f"[OCR] PaddleOCR inference error: {str(e)}. Falling back to EasyOCR.")

        # Fall back to EasyOCR (handles multi-language)
        easy_reader = self._get_easy_reader(lang_codes)
        if easy_reader is not None:
            try:
                results = easy_reader.readtext(image)
                if results:
                    texts = [res[1] for res in results]
                    confs = [res[2] for res in results]
                    full_text = " ".join(texts).strip()
                    avg_conf = float(np.mean(confs)) if confs else 0.0
                    return full_text, avg_conf
            except Exception as e:
                print(f"[OCR] EasyOCR inference error: {str(e)}")

        return "", 0.0

    def _run_ocr_lines(self, image: np.ndarray, lang_codes: List[str]) -> list:
        """Runs OCR and returns individual text lines."""
        lines = []

        # Try PaddleOCR first (single-lang)
        if len(lang_codes) == 1:
            paddle_reader = self._get_paddle_reader(lang_codes[0])
            if paddle_reader is not None:
                try:
                    result = paddle_reader.ocr(image)
                    if result and result[0]:
                        page_result = result[0]
                        lines = page_result.get('rec_texts', [])
                        if lines:
                            return lines
                except Exception as e:
                    print(f"[OCR] PaddleOCR lines error: {str(e)}")

        # Fall back to EasyOCR
        easy_reader = self._get_easy_reader(lang_codes)
        if easy_reader is not None:
            try:
                results = easy_reader.readtext(image)
                for res in results:
                    lines.append(res[1])
                return lines
            except Exception as e:
                print(f"[OCR] EasyOCR lines error: {str(e)}")

        return lines

    def ocr_roi(self, roi_image: np.ndarray, languages: Optional[List[str]] = None) -> Tuple[str, float]:
        """
        Extracts text and confidence from a cropped ROI region.
        Uses dual-pass: English first, then multilingual merge.

        Args:
            roi_image: Cropped image region as numpy array.
            languages: Optional list of language codes (e.g., ["en", "hi"]).
                      Defaults to the engine's default languages.

        Returns:
            text (str): extracted string
            confidence (float): confidence value in [0, 1]
        """
        langs = self._resolve_languages(languages)
        self._lazy_init(langs)

        if roi_image is None or roi_image.size == 0:
            return "", 0.0

        # Crop ROI images are usually small, but downscaling helps if they are unexpectedly large
        roi_image = self._resize_image_for_ocr(roi_image, max_dim=400)

        # Pass 1: English-only OCR (reliable for Latin characters — PAN numbers, dates, UIDs)
        en_text, en_conf = self._run_ocr_single(roi_image, ["en"])

        # If only English was requested, return immediately
        non_en_langs = [l for l in langs if l != "en"]
        if not non_en_langs:
            return en_text, en_conf

        # Pass 2: Multilingual OCR (captures regional scripts like Devanagari names)
        ml_text, ml_conf = self._run_ocr_single(roi_image, langs)

        # Merge: prefer the longer/higher-confidence result
        # English pass is authoritative for structural data (numbers, IDs)
        # Multilingual pass captures regional script text the English pass missed
        if en_text and ml_text:
            # If multilingual captured more text (likely regional script content), prefer it
            if len(ml_text) > len(en_text) and ml_conf >= 0.3:
                return ml_text, ml_conf
            # Otherwise stick with the reliable English result
            return en_text, en_conf
        elif ml_text:
            return ml_text, ml_conf
        else:
            return en_text, en_conf

    def ocr_full_image(self, image: np.ndarray, languages: Optional[List[str]] = None) -> list:
        """
        Performs OCR on the entire image and returns all detected text lines.
        Uses dual-pass: English first for structural data, then multilingual
        to capture regional script text.

        Args:
            image: Full document image as numpy array.
            languages: Optional list of language codes (e.g., ["en", "hi"]).
                      Defaults to the engine's default languages.
        """
        langs = self._resolve_languages(languages)
        self._lazy_init(langs)

        if image is None or image.size == 0:
            return []

        # Downscale the full image to speed up CPU inference dramatically
        image = self._resize_image_for_ocr(image, max_dim=1000)

        # Pass 1: English-only OCR (reliable for PAN numbers, Aadhaar UIDs, DOBs, etc.)
        en_lines = self._run_ocr_lines(image, ["en"])

        # If only English was requested, return immediately
        non_en_langs = [l for l in langs if l != "en"]
        if not non_en_langs:
            return en_lines

        # Pass 2: Multilingual OCR (captures Devanagari/regional names)
        ml_lines = self._run_ocr_lines(image, langs)

        # Merge: combine both passes, deduplicating similar lines
        # English lines are the baseline; add any multilingual lines that are novel
        merged = list(en_lines)
        en_set = set(line.strip().lower() for line in en_lines)
        for ml_line in ml_lines:
            # Add lines from multilingual pass that weren't captured by English pass
            if ml_line.strip().lower() not in en_set:
                merged.append(ml_line)
                en_set.add(ml_line.strip().lower())

        return merged

    @staticmethod
    def get_supported_languages() -> dict:
        """Returns the registry of all supported languages."""
        return {
            code: info[2]
            for code, info in SUPPORTED_LANGUAGES.items()
        }
