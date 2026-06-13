"""產生手機可直接收聽的網頁播放器(index.html)。"""
from __future__ import annotations

from html import escape

from podcast_ai_stock.models import Episode

_STYLE = (
    "body{font-family:-apple-system,system-ui,sans-serif;margin:0;background:#0b1f3a;color:#eef4f8}"
    "header{padding:20px 16px;background:linear-gradient(135deg,#0b1f3a,#104040)}"
    "header h1{margin:0;font-size:22px}header p{margin:6px 0 0;color:#9bb}"
    ".wrap{max-width:760px;margin:0 auto;padding:12px 16px 40px}"
    ".ep{background:#13263f;border:1px solid #20364f;border-radius:12px;padding:14px;margin:12px 0}"
    ".hd{display:flex;justify-content:space-between;align-items:baseline}"
    ".dur{color:#2ecc71;font-size:13px}"
    ".desc{color:#b9c7d6;font-size:14px;margin:8px 0 10px;line-height:1.5}"
    "audio{width:100%}"
)


def _fmt_duration(seconds: int) -> str:
    m, s = divmod(int(seconds), 60)
    return f"{m:02d}:{s:02d}"


def build_index_html(episodes: list[Episode], title: str) -> str:
    """從 episode 清單(新到舊)產生單頁播放器 HTML。"""
    eps = sorted(episodes, key=lambda e: e.date, reverse=True)
    rows = []
    for e in eps:
        rows.append(
            f'<div class="ep"><div class="hd"><b>{escape(e.date)}</b>'
            f'<span class="dur">{_fmt_duration(e.duration_seconds)}</span></div>'
            f'<div class="desc">{escape(e.description)}</div>'
            f'<audio controls preload="none" src="{escape(e.audio_url)}"></audio></div>'
        )
    return (
        '<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{escape(title)}</title><style>{_STYLE}</style></head><body>"
        f'<header><h1>📈 {escape(title)}</h1><p>每日美股重點新聞 · 共 {len(eps)} 集</p></header>'
        f'<div class="wrap">{"".join(rows)}</div></body></html>'
    )
