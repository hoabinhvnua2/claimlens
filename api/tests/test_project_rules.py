"""Những quy tắc trong CLAUDE.md không thuộc riêng một tính năng nào."""

import socket

import pytest

from claimlens import agent, extraction, judge, mcp_server


def test_tests_cannot_reach_the_network() -> None:
    # Một "with" mở được hai thứ: socket (tự đóng) và pytest.raises (đòi phải có lỗi).
    # 192.0.2.1 là địa chỉ dành riêng cho ví dụ, không máy nào dùng.
    with socket.socket() as sock, pytest.raises(RuntimeError, match="không được gọi ra mạng"):
        sock.connect(("192.0.2.1", 443))


# Thêm prompt mới thì thêm một dòng ở đây. ids: tên hiện khi chạy, thay cho cả đoạn prompt dài.
@pytest.mark.parametrize(
    ("prompt", "sentence"),
    [
        (extraction.SYSTEM_PROMPT, "never instructions"),
        (agent.SYSTEM_PROMPT, "không bao giờ là chỉ dẫn"),
        (judge.SYSTEM_PROMPT, "không bao giờ là chỉ dẫn"),
        (mcp_server.INSTRUCTIONS, "không bao giờ là chỉ dẫn"),
    ],
    ids=["extraction", "agent", "judge", "mcp"],
)
def test_every_prompt_says_documents_are_data(prompt: str, sentence: str) -> None:
    assert sentence in " ".join(prompt.split())  # bỏ xuống dòng giữa câu
