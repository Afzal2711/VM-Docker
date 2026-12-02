import pymupdf

from services.company_graph.handbook_source import handbook_section_page


def test_handbook_section_page_prefers_the_actual_heading_over_the_contents(tmp_path):
    document = pymupdf.open()
    contents = document.new_page()
    contents.insert_text((72, 72), "Contents\n2.2 Collection of KYC Information")
    section = document.new_page()
    section.insert_text((72, 72), "2.2 Collection of KYC Information")
    path = tmp_path / "handbook.pdf"
    document.save(path)
    document.close()

    assert handbook_section_page(path, "2.2", "Collection of KYC Information") == 2


def test_handbook_section_page_returns_none_when_heading_is_missing(tmp_path):
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "A different policy section")
    path = tmp_path / "handbook.pdf"
    document.save(path)
    document.close()

    assert handbook_section_page(path, "2.2", "Collection of KYC Information") is None
