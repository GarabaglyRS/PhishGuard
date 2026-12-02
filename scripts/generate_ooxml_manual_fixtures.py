from __future__ import annotations

import zipfile

from pathlib import Path


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[1]
)


TARGET_DIR = (
    PROJECT_ROOT
    / "test_files"
    / "ooxml"
)


def write_docx(
    path: Path,
    *,
    text: str,
    external_url: str | None = None,
) -> None:

    with zipfile.ZipFile(
        path,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:

        archive.writestr(
            "[Content_Types].xml",
            "<Types/>",
        )

        archive.writestr(
            "word/document.xml",
            f"""
            <w:document
                xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
                <w:body>
                    <w:p>
                        <w:r>
                            <w:t>{text}</w:t>
                        </w:r>
                    </w:p>
                </w:body>
            </w:document>
            """,
        )

        if external_url:

            archive.writestr(
                "word/_rels/document.xml.rels",
                f"""
                <Relationships
                    xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
                    <Relationship
                        Id="rId1"
                        Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
                        Target="{external_url}"
                        TargetMode="External"/>
                </Relationships>
                """,
            )


def write_xlsx(
    path: Path,
    *,
    text: str,
    hidden_sheet: bool = False,
    external_link: bool = False,
) -> None:

    hidden_state = (
        'state="hidden"'
        if hidden_sheet
        else 'state="visible"'
    )

    with zipfile.ZipFile(
        path,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:

        archive.writestr(
            "[Content_Types].xml",
            "<Types/>",
        )

        archive.writestr(
            "xl/workbook.xml",
            f"""
            <workbook
                xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
                <sheets>
                    <sheet
                        name="Sheet1"
                        sheetId="1"
                        {hidden_state}/>
                </sheets>
            </workbook>
            """,
        )

        archive.writestr(
            "xl/sharedStrings.xml",
            f"""
            <sst
                xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
                <si>
                    <t>{text}</t>
                </si>
            </sst>
            """,
        )

        archive.writestr(
            "xl/worksheets/sheet1.xml",
            """
            <worksheet
                xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
                <sheetData>
                    <row r="1">
                        <c r="A1" t="s">
                            <v>0</v>
                        </c>
                    </row>
                </sheetData>
            </worksheet>
            """,
        )

        if external_link:

            archive.writestr(
                "xl/externalLinks/externalLink1.xml",
                "<externalLink/>",
            )


def main() -> None:

    TARGET_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    write_docx(
        TARGET_DIR
        / "benign_report.docx",

        text=(
            "Внутренний отчёт отдела "
            "за текущий квартал."
        ),
    )

    write_docx(
        TARGET_DIR
        / "external_link.docx",

        text=(
            "Для ознакомления откройте "
            "ссылку из документа."
        ),

        external_url=(
            "https://account-check.example.test/login"
        ),
    )

    write_xlsx(
        TARGET_DIR
        / "benign_table.xlsx",

        text=(
            "Quarterly report"
        ),
    )

    write_xlsx(
        TARGET_DIR
        / "external_link_table.xlsx",

        text=(
            "Finance worksheet"
        ),

        hidden_sheet=True,

        external_link=True,
    )

    print(
        "OOXML fixtures created:"
    )

    for path in sorted(
        TARGET_DIR.iterdir()
    ):
        print(
            path
        )


if __name__ == "__main__":
    main()
