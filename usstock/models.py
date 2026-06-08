from __future__ import annotations

from dataclasses import dataclass, asdict, field


@dataclass(frozen=True)
class IndexQuote:
    name: str
    close: str
    change_pct: str


@dataclass(frozen=True)
class NewsStory:
    headline: str
    detail: str
    source_url: str


@dataclass(frozen=True)
class NewsScript:
    date: str
    title: str
    summary: str
    indices: list[IndexQuote] = field(default_factory=list)
    stories: list[NewsStory] = field(default_factory=list)
    script_text: str = ""

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "title": self.title,
            "summary": self.summary,
            "indices": [asdict(i) for i in self.indices],
            "stories": [asdict(s) for s in self.stories],
            "script_text": self.script_text,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "NewsScript":
        return cls(
            date=d["date"],
            title=d["title"],
            summary=d["summary"],
            indices=[IndexQuote(**i) for i in d.get("indices", [])],
            stories=[NewsStory(**s) for s in d.get("stories", [])],
            script_text=d.get("script_text", ""),
        )


@dataclass(frozen=True)
class Episode:
    date: str
    title: str
    description: str
    audio_url: str
    audio_bytes: int
    duration_seconds: int
    pub_date: str

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Episode":
        return cls(**d)
