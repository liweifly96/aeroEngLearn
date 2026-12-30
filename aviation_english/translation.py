"""Local-first English to Chinese translation for vocabulary entries."""

from __future__ import annotations

import html
import json
from urllib.parse import quote
from urllib.request import Request, urlopen

from .paths import bundled_data_file


TRANSLATIONS_FILE = bundled_data_file("translations.json")


class TranslationLookupError(RuntimeError):
    pass


def translate_word(english: str) -> tuple[str, str]:
    term = english.strip()
    if not term:
        raise TranslationLookupError("请输入英文单词或短语。")

    with TRANSLATIONS_FILE.open("r", encoding="utf-8") as file:
        local = json.load(file)
    translation = local.get(term.casefold())
    if translation:
        return translation, "内置词表"

    url = "https://api.mymemory.translated.net/get?q=" + quote(term) + "&langpair=en|zh-CN"
    request = Request(url, headers={"User-Agent": "AviationEnglishStudyTool/1.0"})
    try:
        with urlopen(request, timeout=7) as response:
            payload = json.loads(response.read().decode("utf-8"))
        translated = html.unescape(payload.get("responseData", {}).get("translatedText", "")).strip()
        if not translated or translated.casefold() == term.casefold():
            raise TranslationLookupError("没有找到可用的中文释义。")
        return translated, "MyMemory 在线翻译"
    except TranslationLookupError:
        raise
    except Exception as exc:
        raise TranslationLookupError("在线匹配暂不可用。请联网重试，或手动填写中文释义。") from exc
