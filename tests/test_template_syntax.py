from pathlib import Path

from jinja2 import Environment
from jinja2 import FileSystemLoader


TEMPLATES_DIR = (
    Path(__file__)
    .resolve()
    .parents[1]
    / "app"
    / "templates"
)


def test_all_html_templates_compile() -> None:
    """
    Проверяет синтаксис всех Jinja-шаблонов.

    Тест ловит:
    - лишние endif;
    - незакрытые if;
    - незакрытые for;
    - другие синтаксические ошибки Jinja.
    """

    environment = Environment(
        loader=FileSystemLoader(
            str(TEMPLATES_DIR)
        )
    )

    template_files = list(
        TEMPLATES_DIR.rglob(
            "*.html"
        )
    )

    assert template_files

    for template_file in template_files:
        relative_name = (
            template_file
            .relative_to(
                TEMPLATES_DIR
            )
            .as_posix()
        )

        environment.get_template(
            relative_name
        )