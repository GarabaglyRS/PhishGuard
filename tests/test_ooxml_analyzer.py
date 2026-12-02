from __future__ import annotations

import io
import zipfile

from app.analyzers.file.ooxml_analyzer import (
    analyze_ooxml,
)
from app.analyzers.file.ooxml_parser import (
    parse_ooxml_content,
)
from app.analyzers.text.schemas import (
    EmbeddedUrlAnalysis,
    TextAnalysisResult,
    TextNlpAnalysisResult,
    TextVerdict,
)


def _build_zip(
    entries: dict[str, str | bytes],
) -> bytes:

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:

        for name, content in entries.items():

            if isinstance(
                content,
                str,
            ):
                content = content.encode(
                    "utf-8"
                )

            archive.writestr(
                name,
                content,
            )

    return buffer.getvalue()


def _docx_bytes() -> bytes:

    return _build_zip(
        {
            "[Content_Types].xml": (
                "<Types/>"
            ),

            "word/document.xml": (
                """
                <w:document
                    xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
                    <w:body>
                        <w:p>
                            <w:r>
                                <w:t>Служебная записка</w:t>
                            </w:r>
                        </w:p>
                    </w:body>
                </w:document>
                """
            ),

            "word/_rels/document.xml.rels": (
                """
                <Relationships
                    xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
                    <Relationship
                        Id="rId1"
                        Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
                        Target="https://example.test/login"
                        TargetMode="External"/>
                </Relationships>
                """
            ),
        }
    )


def _xlsx_bytes() -> bytes:

    return _build_zip(
        {
            "[Content_Types].xml": (
                "<Types/>"
            ),

            "xl/workbook.xml": (
                """
                <workbook
                    xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
                    <sheets>
                        <sheet
                            name="Visible"
                            sheetId="1"
                            state="visible"/>
                        <sheet
                            name="Hidden"
                            sheetId="2"
                            state="hidden"/>
                    </sheets>
                </workbook>
                """
            ),

            "xl/sharedStrings.xml": (
                """
                <sst
                    xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
                    <si>
                        <t>Quarterly report</t>
                    </si>
                </sst>
                """
            ),

            "xl/worksheets/sheet1.xml": (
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
                """
            ),

            "xl/externalLinks/externalLink1.xml": (
                "<externalLink/>"
            ),
        }
    )


def _benign_text_result() -> TextAnalysisResult:

    return TextAnalysisResult(
        analysis_id=None,

        text_sha256=(
            "0" * 64
        ),

        text_length=16,

        word_count=2,

        extracted_url_count=0,

        has_urls=False,

        text_score=0,

        nlp_score=10,

        url_score=0,

        score=10,

        risk_level="low",

        verdict=(
            TextVerdict.LEGITIMATE
        ),

        summary="test",

        evidence=[],

        nlp_analysis=(
            TextNlpAnalysisResult(
                status="available",

                model_name="test",

                phishing_probability=0.10,

                phishing_probability_percent=10.0,

                phishing_threshold=0.50,

                risk_score=10,

                predicted_phishing=False,

                categories=[],

                text_truncated=False,

                message="test",
            )
        ),

        urls=[],

        analyzer_version="test",
    )


def test_parse_docx_text_and_external_url() -> None:

    result = parse_ooxml_content(
        raw_file=_docx_bytes(),
        document_type="docx",
    )

    assert (
        result.has_extractable_text
        is True
    )

    assert (
        "Служебная записка"
        in result.extracted_text
    )

    assert (
        result.external_relationship_count
        == 1
    )

    assert (
        result.urls
        == [
            "https://example.test/login"
        ]
    )


def test_parse_xlsx_text_hidden_sheet_and_external_link() -> None:

    result = parse_ooxml_content(
        raw_file=_xlsx_bytes(),
        document_type="xlsx",
    )

    assert (
        "Quarterly report"
        in result.extracted_text
    )

    assert (
        result.hidden_sheet_count
        == 1
    )

    assert (
        result.external_link_count
        == 1
    )


def test_docx_fast_reuses_existing_text_and_url_analyzers(
    monkeypatch,
) -> None:

    monkeypatch.setattr(
        (
            "app.analyzers.file."
            "ooxml_analyzer."
            "analyze_document_text"
        ),

        lambda text: (
            _benign_text_result()
        ),
    )

    fake_url = (
        EmbeddedUrlAnalysis(
            input_url=(
                "https://example.test/login"
            ),

            normalized_url=(
                "https://example.test/login"
            ),

            hostname="example.test",

            registered_domain=(
                "example.test"
            ),

            score=70,

            risk_level="high",

            verdict="suspicious",

            summary="test",

            ml_probability_percent=80.0,

            threat_intelligence_matched=False,

            evidence_codes=[],
        )
    )

    monkeypatch.setattr(
        (
            "app.analyzers.file."
            "ooxml_analyzer."
            "analyze_embedded_url"
        ),

        lambda url: fake_url,
    )

    result = analyze_ooxml(
        raw_file=_docx_bytes(),
        filename="document.docx",
    )

    assert (
        result.document_type
        == "docx"
    )

    assert (
        result.url_score
        == 70
    )

    assert (
        result.score
        >= 70
    )

    assert (
        result.risk_level
        == "high"
    )


def test_xlsx_external_link_produces_medium_structural_signal(
    monkeypatch,
) -> None:

    monkeypatch.setattr(
        (
            "app.analyzers.file."
            "ooxml_analyzer."
            "analyze_document_text"
        ),

        lambda text: (
            _benign_text_result()
        ),
    )

    result = analyze_ooxml(
        raw_file=_xlsx_bytes(),
        filename="report.xlsx",
    )

    assert (
        result.document_type
        == "xlsx"
    )

    assert (
        result.structural_score
        >= 25
    )

    assert (
        result.risk_level
        in {
            "medium",
            "high",
        }
    )
