"""纯文本守卫：把模型回复里的 Markdown 标记清掉，只留文字。"""
from __future__ import annotations

import re

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

# 需要整段删掉的块级标记
FENCE_RE = re.compile(r"```[a-zA-Z0-9_+-]*\n?(.*?)```", re.S)
HTML_TAG_RE = re.compile(r"</?[a-zA-Z][^>]{0,80}>")
LINK_RE = re.compile(r"\[([^\]\n]{1,80})\]\(([^)\n]{1,200})\)")
IMG_RE = re.compile(r"!\[[^\]\n]{0,80}\]\([^)\n]{0,200}\)")
BOLD_RE = re.compile(r"\*\*([^*\n]{1,200})\*\*")
ITALIC_STAR_RE = re.compile(r"(?<![\w*])\*([^*\n]{1,200})\*(?![\w*])")
ITALIC_UNDER_RE = re.compile(r"(?<![\w])_([^_\n]{1,200})_(?![\w])")
STRIKE_RE = re.compile(r"~~([^~\n]{1,200})~~")
CODE_INLINE_RE = re.compile(r"`([^`\n]{1,200})`")
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s*", re.M)
QUOTE_RE = re.compile(r"^\s{0,3}>\s?", re.M)
HR_RE = re.compile(r"^\s{0,3}([-*_])(?:\s*\1){2,}\s*$", re.M)
LIST_RE = re.compile(r"^\s{0,6}(?:[-+*]|\d{1,2}[.)])\s+", re.M)
# 行内编号：句子里出现「 1. 」「 2、」这种也拆掉
INLINE_NUM_RE = re.compile(r"(?<=[。！？；：\s])\d{1,2}[.、)]\s+(?=[\u4e00-\u9fff])")
# 连续重复的短句，例如「本管家、本管家」
DUP_PHRASE_RE = re.compile(r"([\u4e00-\u9fffA-Za-z]{2,12})、\1")
TABLE_SEP_RE = re.compile(r"^\s*\|?[\s:|-]{3,}\|?\s*$", re.M)
PIPE_RE = re.compile(r"\s*\|\s*")


def sanitize(text: str) -> str:
    if not text:
        return text
    out = str(text)
    out = FENCE_RE.sub(lambda m: m.group(1).strip(), out)
    out = IMG_RE.sub("", out)
    out = LINK_RE.sub(lambda m: m.group(1), out)
    out = HTML_TAG_RE.sub("", out)
    out = BOLD_RE.sub(lambda m: m.group(1), out)
    out = STRIKE_RE.sub(lambda m: m.group(1), out)
    out = ITALIC_STAR_RE.sub(lambda m: m.group(1), out)
    out = ITALIC_UNDER_RE.sub(lambda m: m.group(1), out)
    out = CODE_INLINE_RE.sub(lambda m: m.group(1), out)
    out = HR_RE.sub("", out)
    out = TABLE_SEP_RE.sub("", out)
    out = PIPE_RE.sub("，", out)
    out = HEADING_RE.sub("", out)
    out = QUOTE_RE.sub("", out)
    out = LIST_RE.sub("", out)
    out = INLINE_NUM_RE.sub("", out)
    for _ in range(3):
        out = DUP_PHRASE_RE.sub(lambda m: m.group(1), out)
    out = out.replace("： ，", "：").replace("， 。", "。").replace("  ，", "，")
    # 收掉残留的孤立标记
    out = out.replace("**", "").replace("`", "")
    out = re.sub(r"[ \t]+\n", "\n", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


@register("astrbot_plugin_text_guard", "DSH", "把回复里的 Markdown 标记清掉", "1.0.0")
class TextGuardPlugin(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}

    @filter.on_llm_response(priority=200000)
    async def on_llm_response(self, event: AstrMessageEvent, resp, *args, **kwargs):
        try:
            if resp is None:
                return
            raw = getattr(resp, "completion_text", "") or ""
            if not raw:
                return
            cleaned = sanitize(raw)
            if cleaned != raw:
                try:
                    resp.completion_text = cleaned
                except Exception:
                    try:
                        setattr(resp, "completion_text", cleaned)
                    except Exception:
                        logger.debug("[纯文本守卫] 无法写回 completion_text")
        except Exception as exc:  # noqa: BLE001
            logger.warning("[纯文本守卫] 清理失败: %s", exc)

    async def terminate(self) -> None:
        return None
