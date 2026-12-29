def mask_name(name: str | None) -> str | None:
    # "Nguyễn Văn An" -> "N*** V*** A***". Số dấu * cố định để không lộ độ dài tên.
    if name is None:
        return None
    return " ".join(f"{word[0]}***" for word in name.split())
