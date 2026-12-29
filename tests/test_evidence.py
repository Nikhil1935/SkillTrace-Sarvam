import pytest

from skillpassport.demo import CODE, sample_records
from skillpassport.evidence import normalize_evidence, observe_code, privacy_flags
from skillpassport.retrieval import select_evidence


def test_normalize_keeps_internal_whitespace_and_fixed_ids():
    text = "def f():\r\n    return 1"
    code, report = normalize_evidence(" \n" + text + " ", "  ", 0, 1)
    assert code.text == text and code.id == "E1"
    assert report.id == "E3" and report.text == "passed=0, total=1"
    assert not any(r.public_allowed or r.synthetic for r in (code, report))
    assert normalize_evidence("", " practice ")[0].id == "E2"
    assert normalize_evidence("", "", None, 3)[0].text == "total=3"
    assert normalize_evidence("", "", 0)[0].test_passed == 0


@pytest.mark.parametrize("passed,total", [(-1, 4), (4, -1), (3, 2), (True, 1), (1.0, 1),
                                         ("2", None), (2**53, None), (None, None)])
def test_empty_or_invalid_counts(passed, total):
    with pytest.raises(ValueError):
        normalize_evidence(" ", "", passed, total)


def test_character_limits_and_scope():
    with pytest.raises(ValueError, match="8,000"):
        normalize_evidence("x" * 8001, "")
    with pytest.raises(ValueError, match="15,000"):
        normalize_evidence("x" * 8000, "y" * 7000, 1, 1)
    records = sample_records()
    assert select_evidence(records, "practice") == records
    assert all(r.synthetic for r in records)
    with pytest.raises(ValueError):
        select_evidence([records[0], records[0]], "practice")


@pytest.mark.parametrize("sensitive", [
    'api_key = "example"', "PASSWORD = example", 'headers = {"token": "example"}',
    "contact@example.org", "+91 00000 00000", "Bearer example", "-----BEGIN PRIVATE KEY-----",
])
def test_flags_do_not_echo_input(sensitive):
    assert privacy_flags(normalize_evidence(CODE, sensitive)) == ["E2"]
    assert not privacy_flags(sample_records())


def test_observations_have_real_offsets_and_line_numbers():
    text = """def foo(xs):
    counts = {}
    for x in xs:
        if x:
            counts[x] = counts.get(x, 0) + 1
    while False:
        break
    try:
        return [k for k in xs[:3]]
    except KeyError:
        return []"""
    results = observe_code(text)
    assert {key: values[0].line for key, values in results.items()} == {
        "function_definition": 1, "dictionary": 2, "for_loop": 3, "if_condition": 4,
        "indexing": 5, "dictionary_operation": 5, "while_loop": 6,
        "try_except": 8, "comprehension": 9,
    }
    for values in results.values():
        for obs in values:
            assert text[obs.start:obs.end] == obs.text


def test_untrusted_source_is_only_parsed():
    assert observe_code('raise RuntimeError("never run")\nimport imaginary_nonexistent_module') == {}
    assert observe_code('x = "for i in js:"  # def f()') == {}
    assert "syntax_error" in observe_code("def broken(\nreturn")
    assert "try_except" not in observe_code("try: pass\nfinally: pass")


def test_handles_unicode_offsets_and_crlf():
    code = "x = 'गिनती'; d = {}\r\ny = d[1:3]"
    results = observe_code(code)
    assert results["dictionary"][0].text == "{}"
    assert results["indexing"][0].text == "d[1:3]"
