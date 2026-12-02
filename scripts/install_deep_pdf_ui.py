from __future__ import annotations

import ast
import os
import re
import shutil
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader, select_autoescape


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "app" / "templates"
DETAIL = TEMPLATES / "my_check_detail.html"
FILE_PAGE = TEMPLATES / "file_analysis.html"
FILE_ROUTES = ROOT / "app" / "web" / "file_routes.py"
MARKER = "DEEP_PDF_UI_V1"


class InstallationError(RuntimeError):
    pass


def require_once(text: str, pattern: str, description: str) -> re.Match:
    matches = list(re.finditer(pattern, text, flags=re.DOTALL))
    if len(matches) != 1:
        raise InstallationError(
            f"{description}: ожидалось одно совпадение, найдено {len(matches)}. "
            "Файл не изменён."
        )
    return matches[0]


def find_if_end(text: str, opening: re.Match) -> int:
    """Находит парный endif, учитывая вложенные if и for."""
    stack = ["if"]
    tags = re.compile(r"{%-?\s*(.*?)\s*-?%}", re.DOTALL)
    for tag in tags.finditer(text, opening.end()):
        command = tag.group(1).strip().split(None, 1)[0]
        if command in {"if", "for"}:
            stack.append(command)
        elif command in {"endif", "endfor"}:
            expected = "end" + stack[-1]
            if command != expected:
                raise InstallationError("Нарушена вложенность старого Jinja-блока.")
            stack.pop()
            if not stack:
                return tag.end()
    raise InstallationError("Не найден закрывающий endif старого Deep-блока.")


def remove_legacy_deep_section(
    text: str,
    *,
    opening_pattern: str,
    description: str,
    assignment_pattern: str | None = None,
) -> str:
    """Удаляет только указанный старый блок, не затрагивая EML."""
    if assignment_pattern is None:
        opening = require_once(text, opening_pattern, description)
        start = opening.start()
    else:
        assignment = require_once(text, assignment_pattern, description)
        opening_start = assignment.end() + re.match(
            r"\s*", text[assignment.end():]
        ).end()
        opening = re.compile(r"{%\s*if\s+deep\s*%}").match(text, opening_start)
        if opening is None:
            raise InstallationError(f"{description}: после set deep не найден if deep.")
        start = assignment.start()
    end = find_if_end(text, opening)
    return text[:start] + text[end:]


def update_detail(text: str) -> str:
    text = remove_legacy_deep_section(
        text,
        opening_pattern=r"{%\s*if\s+deep\s*%}",
        assignment_pattern=(
            r"{%\s*set\s+deep\s*=\s*analysis\.get\(\s*"
            r"[\"']deep_analysis[\"']\s*\)\s*%}"
        ),
        description="Standalone Deep recommendation",
    )
    require_once(text, r"</main>", "Закрытие my_check_detail.html")
    insertion = '''    {# DEEP_PDF_UI_V1 #}
    {% if analysis and job.analysis_type == "file" and job.mode == "fast" %}
        {% set deep_source_job = job %}
        {% set deep_recommendation = analysis.get("deep_analysis") %}
        {% set show_deep_results = true %}
        {% include "partials/deep_pdf_panel.html" %}
    {% endif %}

</main>'''
    text = text.replace("</main>", insertion, 1)
    require_once(text, r"</body>", "Закрытие body подробного отчёта")
    return text.replace("</body>",
        '''<script src="{{ url_for('static', path='/deep_pdf_ui.js') }}?v=2" defer></script>
</body>''', 1)


def update_file_page(text: str) -> str:
    text = remove_legacy_deep_section(
        text,
        opening_pattern=r"{%\s*if\s+latest_deep_analysis\s*%}",
        description="Latest file Deep recommendation",
    )
    anchor = require_once(
        text,
        r"(?m)^[ \t]{8}{%\s*elif\s+latest_job\.status\s*==\s*[\"']failed[\"']\s*%}",
        "Latest file failed branch",
    )
    insertion = '''            {# DEEP_PDF_UI_V1 #}
            {% set deep_source_job = latest_job %}
            {% set deep_recommendation = latest_deep_analysis %}
            {% set show_deep_results = false %}
            {% include "partials/deep_pdf_panel.html" %}

'''
    text = text[:anchor.start()] + insertion + text[anchor.start():]
    require_once(text, r"</body>", "Закрытие body вкладки Файл")
    return text.replace("</body>",
        '''<script src="{{ url_for('static', path='/deep_pdf_ui.js') }}?v=2" defer></script>
</body>''', 1)


def update_file_routes(text: str) -> str:
    require_once(
        text,
        r"\bget_latest_owned_analysis_job\s*\(",
        "Вызов latest-job helper",
    )
    require_once(
        text,
        r"(?m)^\s{4}get_latest_owned_analysis_job,\s*$",
        "Импорт latest-job helper",
    )
    require_once(text, r"\Afrom __future__ import annotations\s*\n", "Future import")
    text = re.sub(
        r"(?m)^\s{4}get_latest_owned_analysis_job,\s*\n",
        "",
        text,
        count=1,
    )
    text = re.sub(
        r"\bget_latest_owned_analysis_job\s*\(",
        "get_latest_owned_fast_job(",
        text,
        count=1,
    )
    extra_import = (
        "from app.services.deep_document_report_service import (\n"
        "    get_latest_owned_fast_job,\n"
        ")\n\n"
    )
    future = require_once(
        text, r"\Afrom __future__ import annotations\s*\n", "Future import"
    )
    text = text[:future.end()] + extra_import + text[future.end():]
    ast.parse(text, filename=str(FILE_ROUTES))
    return text


def validate_sources(changes: dict[Path, str]) -> None:
    ast.parse(changes[FILE_ROUTES], filename=str(FILE_ROUTES))
    overlay = {
        path.relative_to(TEMPLATES).as_posix(): source
        for path, source in changes.items()
        if path.suffix == ".html"
    }
    environment = Environment(
        loader=ChoiceLoader([
            DictLoader(overlay),
            FileSystemLoader(str(TEMPLATES)),
        ]),
        autoescape=select_autoescape(["html"]),
    )
    for path in TEMPLATES.rglob("*.html"):
        environment.get_template(path.relative_to(TEMPLATES).as_posix())
    for name in overlay:
        environment.get_template(name)


def build_changes(originals: dict[Path, str]) -> dict[Path, str]:
    return {
        DETAIL: update_detail(originals[DETAIL]),
        FILE_PAGE: update_file_page(originals[FILE_PAGE]),
        FILE_ROUTES: update_file_routes(originals[FILE_ROUTES]),
    }


def main() -> None:
    targets = (DETAIL, FILE_PAGE, FILE_ROUTES)
    required = (
        ROOT / "app/services/deep_document_report_service.py",
        TEMPLATES / "partials/deep_pdf_panel.html",
        ROOT / "app/static/deep_pdf_ui.js",
    )
    for path in (*targets, *required):
        if not path.is_file():
            raise InstallationError(f"Не найден необходимый файл: {path}")
    originals = {path: path.read_text(encoding="utf-8") for path in targets}
    markers = [MARKER in originals[path] for path in (DETAIL, FILE_PAGE)]
    if any(markers):
        if not all(markers) or "get_latest_owned_fast_job(" not in originals[FILE_ROUTES]:
            raise InstallationError("Обнаружена частичная установка. Файлы не изменены.")
        validate_sources({path: originals[path] for path in targets})
        print("Deep UI уже установлен. Повторных изменений не требуется.")
        return
    if "get_latest_owned_fast_job(" in originals[FILE_ROUTES]:
        raise InstallationError("Маршруты уже изменены. Файлы не изменены.")
    changes = build_changes(originals)
    validate_sources(changes)
    backup_dir = ROOT / "backups" / (
        "before-deep-ui-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    )
    backup_dir.mkdir(parents=True, exist_ok=False)
    for path in targets:
        destination = backup_dir / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    staged: dict[Path, Path] = {}
    replaced: list[Path] = []
    try:
        for path, content in changes.items():
            temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
            temporary.write_text(content, encoding="utf-8")
            staged[path] = temporary
        for path, temporary in staged.items():
            os.replace(temporary, path)
            replaced.append(path)
    except Exception:
        for path in replaced:
            restore = path.with_name(path.name + ".restore.tmp")
            shutil.copy2(backup_dir / path.relative_to(ROOT), restore)
            os.replace(restore, path)
        raise
    finally:
        for temporary in staged.values():
            temporary.unlink(missing_ok=True)
    print("Deep PDF UI установлен. Резервные копии:", backup_dir)
    print("Изменены только:")
    for path in targets:
        print(" -", path.relative_to(ROOT))
    print("Fast, EML, БД и worker не изменены.")


if __name__ == "__main__":
    main()