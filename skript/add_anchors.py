#!/usr/bin/env python3
"""Добавляет явные якоря <a id="..."> заголовкам Markdown-файла.

Зачем
=====
Ссылки в документации и на странице тестов ведут на якоря вида
`02-sql-joins.md#10-типичные-ошибки`. Якоря без явного `<a id>`
работают за счёт автослагов MkDocs и молча ломаются при переименовании
заголовка или смене настроек slugify. Скрипт проставляет явные якоря
всем заголовкам (## и ###), у которых их ещё нет, вычисляя slug тем же
алгоритмом, что и MkDocs (slugify_unicode — кириллица сохраняется).

Что скрипт НЕ делает:
- не трогает заголовки с уже проставленным якорем (их id учитывается
  при поиске дублей);
- не заглядывает внутрь fenced-блоков ``` ... ``` и ~~~ ... ~~~;
- не меняет ничего, кроме самих строк заголовков.

Использование
=============
    python3 add_anchors.py файл1.md файл2.md
    python3 add_anchors.py docs/              # вся папка рекурсивно
    python3 add_anchors.py --check docs/      # только показать, ничего не менять

Скрипт перезаписывает файлы НА МЕСТЕ. Перед первым запуском — коммит в git,
чтобы изменения можно было откатить и просмотреть через git diff.
"""

from __future__ import annotations

import argparse
import re
import unicodedata
from pathlib import Path

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*(?:#+\s*)?$")
ANCHOR_RE = re.compile(r"<a\s+id=[\"']([^\"']+)[\"']")
FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def slugify_unicode(value: str, separator: str = "-") -> str:
    """Повторяет markdown.extensions.toc.slugify(unicode=True).

    NFKD-нормализация, удаление знаков кроме \\w и пробелов/дефисов,
    нижний регистр, сжатие повторов разделителя.
    """
    value = unicodedata.normalize("NFKD", value)
    value = re.sub(r"[^\w\s-]", "", value).strip().lower()
    return re.sub(rf"[\s{re.escape(separator)}]+", separator, value)


def _unique(slug: str, used: set[str]) -> str:
    """MkDocs стилем разрешает коллизии: slug, slug_1, slug_2..."""
    if slug not in used:
        return slug
    n = 1
    while f"{slug}_{n}" in used:
        n += 1
    return f"{slug}_{n}"


def _iter_lines(text: str):
    return text.splitlines(keepends=True)


def _is_fence(line: str, in_fence: str | None) -> str | None:
    m = FENCE_RE.match(line)
    if not m:
        return in_fence
    marker = m.group(1)
    if in_fence is None:
        return marker[0]
    if marker[0] == in_fence:
        return None
    return in_fence


def collect_explicit_ids(text: str) -> set[str]:
    """Первый проход: собираем уже существующие якоря (вне fenced)."""
    ids: set[str] = set()
    fence = None
    for line in _iter_lines(text):
        fence = _is_fence(line, fence)
        if fence is not None:
            continue
        hm = HEADING_RE.match(line)
        if hm:
            am = ANCHOR_RE.search(hm.group(2))
            if am:
                ids.add(am.group(1))
    return ids


def process_text(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Возвращает новый текст и список (slug, заголовок) добавленных якорей."""
    used = collect_explicit_ids(text)
    out = []
    added: list[tuple[str, str]] = []
    fence = None
    for line in _iter_lines(text):
        fence = _is_fence(line, fence)
        if fence is not None:
            out.append(line)
            continue
        hm = HEADING_RE.match(line)
        if not hm:
            out.append(line)
            continue
        level, title = hm.group(1), hm.group(2)
        if ANCHOR_RE.search(title):
            out.append(line)
            continue
        slug = _unique(slugify_unicode(title), used)
        used.add(slug)
        nl = "\n" if line.endswith("\n") else ""
        out.append(f'{level} <a id="{slug}">{title}</a>{nl}')
        added.append((slug, title))
    return "".join(out), added


def process_file(path: Path, check: bool) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8")
    new_text, added = process_text(text)
    if added and not check:
        path.write_text(new_text, encoding="utf-8")
    return added


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Проставляет явные <a id> заголовкам Markdown."
    )
    parser.add_argument("paths", nargs="+", help="файлы .md или папки")
    parser.add_argument(
        "--check", action="store_true",
        help="только показать добавления, файлы не менять",
    )
    args = parser.parse_args()

    files: list[Path] = []
    for raw in args.paths:
        p = Path(raw)
        if p.is_dir():
            files.extend(sorted(p.rglob("*.md")))
        else:
            files.append(p)
    if not files:
        print("Не найдено ни одного файла.")
        return 1

    total = 0
    for path in files:
        added = process_file(path, args.check)
        total += len(added)
        if added:
            print(f"\n{path}: добавлено якорей — {len(added)}")
            for slug, title in added:
                print(f'  + #{slug}  ←  "{title}"')
        else:
            print(f"{path}: якоря уже есть, изменений нет")

    mode = "проверка (--check), файлы не менялись" if args.check else "файлы перезаписаны"
    print(f"\nИтого добавлено: {total} ({mode})")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
