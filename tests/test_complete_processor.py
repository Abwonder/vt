import pandas as pd

from vtgodmode.complete_processor import CompleteProcessor


def test_normalize_name_and_ext():
    processor = CompleteProcessor()
    assert processor.normalize_name("foo.txt") == "foo"
    assert processor.normalize_ext("foo.txt") == "txt"
    assert processor.normalize_name("foo") == "foo"
    assert processor.normalize_ext("foo") is None


def test_build_summary_sheets_removes_duplicates_and_blanks():
    processor = CompleteProcessor()
    df = pd.DataFrame(
        {
            "SHA-256": ["abc", "abc", None, ""],
            "NAME": ["foo.txt", "bar.pdf", None, " "],
            "SIZE": ["1,234", "1,234", None, ""],
        }
    )

    summary = processor.build_summary_sheets(df)

    assert summary["hash"]["SHA-256"].tolist() == ["abc"]
    assert summary["name"]["NAME"].tolist() == ["bar", "foo"]
    assert summary["ext"]["EXT"].tolist() == ["pdf", "txt"]
    assert summary["size"]["SIZE"].tolist() == ["1234"]


def test_build_summary_sheets_filters_placeholder_names():
    processor = CompleteProcessor()
    df = pd.DataFrame(
        {
            "NAME": ["[null]", "[Link]", "valid.doc", "null", "Link"],
            "SIZE": ["1,000", "2,000", "3,000", "null", ""],
        }
    )

    summary = processor.build_summary_sheets(df)

    assert summary["name"]["NAME"].tolist() == ["valid"]
    assert summary["ext"]["EXT"].tolist() == ["doc"]
    assert summary["size"]["SIZE"].tolist() == ["1000", "2000", "3000"]
