"""Tổng hợp bảng model_call thành báo cáo: tốn bao nhiêu, chậm ở đâu, lỗi bao nhiêu."""

# KHÁI NIỆM: phân vị p50 và p95
# - Là gì: xếp mọi thời gian từ nhanh đến chậm. p50 là số ở giữa; p95 là mức mà 95% lần gọi nhanh
#   hơn hoặc bằng. Giống các con số trong Lighthouse hay Sentry Performance.
# - Mạnh: một lần treo 60 giây không kéo lệch p50 như trung bình; p95 cho thấy ca chậm mà trung
#   bình giấu đi. Yếu: ít mẫu (dưới khoảng 20) thì p95 chỉ là lần chậm nhất, chưa nói lên gì.
# - Khi nào dùng: đo độ trễ của thứ có người đang chờ.
# - Vì sao ở đây: lời gọi model lúc nhanh lúc chậm. Cách khác: trung bình, dễ tính nhưng dễ hiểu sai.
#
# File này không đọc database và không in ra màn hình (việc đó ở scripts/usage_report.py), nên test
# được bằng vài object tạo tay.

import math
from collections import defaultdict
from collections.abc import Sequence

from claimlens.models import ModelCall
from claimlens.pricing import cost_usd


def percentile(values: Sequence[int], percent: int) -> int:
    """Phân vị kiểu "nearest rank": luôn trả về một số CÓ THẬT trong danh sách, không nội suy."""
    ordered = sorted(values)
    # 20 số, p95: vị trí thứ 19. ceil: làm tròn lên. Trừ 1 vì danh sách đếm từ 0.
    position = math.ceil(len(ordered) * percent / 100)
    return ordered[max(position, 1) - 1]


def call_cost(call: ModelCall) -> float | None:
    """None khi không biết số token (lời gọi lỗi) hoặc không biết giá của model."""
    if call.input_tokens is None or call.output_tokens is None:
        return None
    return cost_usd(
        call.model,
        call.input_tokens,
        call.output_tokens,
        call.cache_write_tokens,
        call.cache_read_tokens,
    )


def money(calls: Sequence[ModelCall]) -> str:
    """Tổng tiền; có lần gọi không rõ giá thì nói ra, để không ai tưởng tổng đã đủ."""
    costs = [call_cost(call) for call in calls]
    known = [cost for cost in costs if cost is not None]
    unknown = len(costs) - len(known)
    if not known:
        return "không rõ"
    return f"{sum(known):.4f}" + (f" (+{unknown} lần không rõ)" if unknown else "")


def total_input(calls: Sequence[ModelCall]) -> int:
    """Mọi token vào, dù có qua cache hay không."""
    return sum(
        (call.input_tokens or 0) + call.cache_write_tokens + call.cache_read_tokens
        for call in calls
    )


def cached_share(calls: Sequence[ModelCall]) -> str:
    """Bao nhiêu phần trăm token vào được đọc từ cache. Gần 0% là cache đang không có tác dụng."""
    total = total_input(calls)
    return f"{sum(call.cache_read_tokens for call in calls) / total:.0%}" if total else "-"


def seconds(milliseconds: int) -> str:
    return f"{milliseconds / 1000:.1f}"


def report(calls: Sequence[ModelCall]) -> str:
    """Hai bảng Markdown: theo loại việc và theo hồ sơ."""
    if not calls:
        return "Chưa có lần gọi model nào được ghi.\n"

    # defaultdict(list): khóa chưa có thì tự tạo list rỗng, khỏi phải kiểm tra trước khi append.
    # Khóa là tuple gồm cả mã prompt: đổi prompt thì thành dòng riêng, so được trước và sau.
    by_work: defaultdict[tuple[str, str, str], list[ModelCall]] = defaultdict(list)
    by_claim: defaultdict[int, list[ModelCall]] = defaultdict(list)
    for call in calls:
        by_work[(call.purpose, call.model, call.prompt or "-")].append(call)
        by_claim[call.claim_id].append(call)

    lines = [
        "## Theo loại việc",
        "",
        "| Việc | Model | Prompt | Lần gọi | Lỗi | Token vào | Từ cache | Token ra | USD | p50 giây | p95 giây |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for (purpose, model, prompt), group in sorted(by_work.items()):
        durations = [call.duration_ms for call in group]
        cells = [
            purpose,
            model,
            prompt,
            len(group),
            sum(call.error is not None for call in group),  # True tính là 1
            total_input(group),
            cached_share(group),
            sum(call.output_tokens or 0 for call in group),
            money(group),
            seconds(percentile(durations, 50)),
            seconds(percentile(durations, 95)),
        ]
        lines.append("| " + " | ".join(map(str, cells)) + " |")

    lines += [
        "",
        "## Theo hồ sơ",
        "",
        "Cộng mọi lần gọi, kể cả chạy agent nhiều lần. Giây là thời gian chờ dịch vụ AI.",
        "",
        "| Hồ sơ | Lần gọi | Lỗi | USD | Giây chờ Claude | Giây chờ tìm kiếm |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for claim_id, group in sorted(by_claim.items()):
        search = sum(call.duration_ms for call in group if call.purpose == "search")
        total = sum(call.duration_ms for call in group)
        failed = sum(call.error is not None for call in group)
        lines.append(
            f"| {claim_id} | {len(group)} | {failed} | {money(group)} "
            f"| {seconds(total - search)} | {seconds(search)} |"
        )

    lines += ["", f"Tổng: {len(calls)} lần gọi, {money(calls)} USD."]
    return "\n".join(lines) + "\n"
