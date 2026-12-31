"""Cách chấm trích xuất. Nếu code chấm sai thì mọi con số trong báo cáo eval đều vô nghĩa."""

import json
from pathlib import Path

from conftest import FakeAI

from claimlens.config import Settings
from claimlens.evaluation import FIELDS, normalize, report, run_eval, score
from claimlens.schemas import ClaimData, ExtractedItem

SAMPLES = Path(__file__).parents[2] / "samples"


def claim(**changes: object) -> ClaimData:
    data: dict[str, object] = {
        "patient_name": "Nguyễn Văn An",
        "hospital": "Bệnh viện A",
        "admission_date": "2026-10-01",
        "discharge_date": "2026-10-03",
        "diagnosis": "Viêm phổi",
        "total_vnd": 300,
        "line_items": [
            {"description": "Giường", "amount_vnd": 100},
            {"description": "Thuốc", "amount_vnd": 200},
        ],
    }
    # "|": gộp hai dict, bên phải thắng. Giống { ...data, ...changes }.
    return ClaimData.model_validate(data | changes)


def test_text_ignores_case_and_punctuation_but_keeps_accents() -> None:
    assert normalize("  Viêm PHỔI, cấp. ") == normalize("viêm phổi cấp")
    assert normalize("Viêm phổi") != normalize("Viem phoi")


def test_money_must_match_exactly() -> None:
    result = score("a.pdf", claim(), claim(total_vnd=301))

    assert not result.correct["total_vnd"]
    assert result.wrong["total_vnd"] == ("300", "301")


def test_lines_are_matched_without_order_and_counted() -> None:
    reversed_lines = list(reversed(claim().line_items))
    assert score("a.pdf", claim(), claim(line_items=reversed_lines)).correct["line_items"]

    extra = [claim().line_items[0], ExtractedItem(description="Lạ", amount_vnd=1)]
    result = score("a.pdf", claim(), claim(line_items=extra))
    assert (result.lines_found, result.lines_expected, result.lines_extra) == (1, 2, 1)


def test_report_never_prints_patient_names() -> None:
    result = score("a.pdf", claim(), claim(patient_name="Trần Thị Bình"))

    text = report([result], Settings(), "2026-12-29")

    assert "Bình" not in text and "Nguyễn" not in text


class PerfectAI(FakeAI):
    """Trả đúng đáp án của từng hồ sơ, theo thứ tự trong manifest.json."""

    def __init__(self) -> None:
        super().__init__()
        manifest = json.loads((SAMPLES / "manifest.json").read_text(encoding="utf-8"))
        self.answers = [
            ClaimData.model_validate_json((SAMPLES / e["expected"]).read_text(encoding="utf-8"))
            for e in manifest
        ]

    def parse(self, **request: object):
        # Số request đã nhận cũng là thứ tự của hồ sơ đang đọc. Đặt sẵn đáp án rồi để
        # FakeAI (lớp cha) trả lời như bình thường.
        self.data = self.answers[len(self.requests)]
        return super().parse(**request)


def test_perfect_answers_score_full_marks_on_the_real_samples() -> None:
    scores = run_eval(PerfectAI(), Settings(), SAMPLES)

    assert len(scores) == 18
    # all(...): đúng khi MỌI phần tử đều đúng, giống .every(). Ở đây: mọi trường của mọi hồ sơ.
    assert all(all(s.correct[field] for field in FIELDS) for s in scores)
    assert all(s.warnings_ok for s in scores)


def test_failed_file_stays_in_the_denominator() -> None:
    fake = FakeAI()
    fake.error = ValueError()

    scores = run_eval(fake, Settings(), SAMPLES, ["hoso_01.pdf"])

    text = report(scores, Settings(), "2026-12-29")
    # Phải là 0/1, không phải 0/0: hồ sơ không đọc được cũng là sai, bỏ qua nó thì điểm đẹp giả.
    assert "| total_vnd | 0/1 |" in text
    assert "ValueError" in text


def test_group_limits_which_files_are_read() -> None:
    fake = FakeAI()

    scores = run_eval(fake, Settings(), SAMPLES, group="hard")

    assert [s.file for s in scores][:2] == ["hoso_09.pdf", "hoso_10.pdf"]
    assert len(fake.requests) == 10
