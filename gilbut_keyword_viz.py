"""
gilbut_books.csv의 제목·설명에서 명사 키워드를 뽑아 빈도를 집계하고 시각화한다.

  python gilbut_keyword_viz.py
  python gilbut_keyword_viz.py --input gilbut_books.csv --top 30
"""
from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from pathlib import Path

# -----------------------------------------------------------------------------
# 키워드 추출 (Kiwi 형태소: 일반명사·고유명사 위주)
# -----------------------------------------------------------------------------
_NOUN_TAGS = frozenset({"NNG", "NNP"})


def load_stopwords() -> set[str]:
    """너무 흔한 조사·접속·지시어 등 (도서 제목 맥락)."""
    raw = """
    것 수 등 및 이 그 저 때 때로 로 을 를 이 가 은 는 에 의 와 과 도 만 도록
    또 또는 혹은 위한 통해 대해 대하여 관한 대한에서으로부터까지보다처럼
    만큼 정도 임 등등 각 각각 여러 몇 모든 모든의
    읽히고 공유되고 도와줄 매력적인 확실한 가장 바로 이런 그런 어떤
    """
    return {w.strip() for w in raw.split() if len(w.strip()) >= 1}


def extract_nouns(kiwi, text: str, stop: set[str]) -> list[str]:
    if not text:
        return []
    out: list[str] = []
    for tok in kiwi.tokenize(text):
        if tok.tag not in _NOUN_TAGS:
            continue
        w = tok.form.strip()
        if len(w) < 2:
            continue
        if w in stop:
            continue
        if re.fullmatch(r"[\d\s]+", w):
            continue
        out.append(w)
    return out


def read_corpus(path: Path) -> list[str]:
    rows: list[str] = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            t = (row.get("title") or "").strip()
            d = (row.get("description") or "").strip()
            rows.append(f"{t} {d}")
    return rows


def setup_matplotlib_korean_font() -> str | None:
    import matplotlib.font_manager as fm

    for name in ("Malgun Gothic", "NanumGothic", "AppleGothic"):
        try:
            p = fm.findfont(fm.FontProperties(family=name))
            if p and "DejaVu" not in p:
                import matplotlib.pyplot as plt

                plt.rcParams["font.family"] = name
                plt.rcParams["axes.unicode_minus"] = False
                return name
        except Exception:
            continue
    import matplotlib.pyplot as plt

    plt.rcParams["axes.unicode_minus"] = False
    return None


def plot_bar(words: list[str], counts: list[int], out_path: Path, title: str) -> None:
    import matplotlib.pyplot as plt

    setup_matplotlib_korean_font()
    fig, ax = plt.subplots(figsize=(10, max(6, len(words) * 0.35)))
    y = range(len(words))
    ax.barh(y, counts, color="#2e6da4", edgecolor="none")
    ax.set_yticks(list(y), words, fontsize=10)
    ax.invert_yaxis()
    ax.set_xlabel("출현 횟수 (제목+설명 합산)")
    ax.set_title(title)
    ax.grid(axis="x", alpha=0.3)
    plt.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_wordcloud(freq: dict[str, int], out_path: Path) -> bool:
    try:
        from wordcloud import WordCloud
    except ImportError:
        return False
    import matplotlib.pyplot as plt

    setup_matplotlib_korean_font()
    font_path = None
    import matplotlib.font_manager as fm

    for name in ("Malgun Gothic", "NanumGothic"):
        path = fm.findfont(fm.FontProperties(family=name))
        if path and "DejaVu" not in path:
            font_path = path
            break
    wc = WordCloud(
        font_path=font_path,
        width=1200,
        height=700,
        background_color="white",
        colormap="viridis",
        prefer_horizontal=0.85,
        min_font_size=12,
    ).generate_from_frequencies(freq)
    fig, ax = plt.subplots(figsize=(12, 7))
    ax.imshow(wc, interpolation="bilinear")
    ax.axis("off")
    plt.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description="Gilbut CSV 키워드 빈도 + 시각화")
    ap.add_argument("--input", type=Path, default=Path("gilbut_books.csv"))
    ap.add_argument("--top", type=int, default=25, help="상위 N개 키워드")
    ap.add_argument("--out-prefix", type=str, default="gilbut_keywords", help="출력 파일 접두어")
    args = ap.parse_args()

    if not args.input.exists():
        raise SystemExit(f"파일 없음: {args.input}")

    from kiwipiepy import Kiwi

    kiwi = Kiwi()
    stop = load_stopwords()
    corpus = read_corpus(args.input)
    if not corpus:
        raise SystemExit("CSV에 본문이 없습니다.")

    ctr: Counter[str] = Counter()
    for line in corpus:
        ctr.update(extract_nouns(kiwi, line, stop))

    top_n = args.top
    most = ctr.most_common(top_n)
    if not most:
        raise SystemExit("추출된 키워드가 없습니다.")

    prefix = args.out_prefix
    csv_out = Path(f"{prefix}_counts.csv")
    with csv_out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["keyword", "count"])
        w.writerows(most)

    words, counts = zip(*most)
    plot_bar(
        list(words),
        list(counts),
        Path(f"{prefix}_bar.png"),
        f"도서 제목·설명 명사 키워드 상위 {len(words)}개",
    )

    wc_path = Path(f"{prefix}_wordcloud.png")
    if plot_wordcloud(dict(most), wc_path):
        extra = f", 워드클라우드 {wc_path}"
    else:
        extra = " (wordcloud 패키지 없음 — pip install wordcloud)"

    print(f"집계 {len(ctr)}종 키워드, 상위 {len(most)}개 저장: {csv_out}, {prefix}_bar.png{extra}")


if __name__ == "__main__":
    main()
