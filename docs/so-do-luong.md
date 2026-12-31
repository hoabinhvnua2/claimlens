# Sơ đồ luồng ClaimLens

Cập nhật ngày 31/12/2026, theo code hiện có (đến bài 14).

## Đọc thế nào

- Đọc mục 1 và 2 trước để có bức tranh chung. Các mục sau phóng to từng chặng, đọc lẻ được.
- Mỗi mục có ba phần: **sơ đồ**, **vì sao làm vậy**, và **mở file nào** để đối chiếu với code.
- Màu trong sơ đồ: 🟦 code của ta, 🟧 model AI (có thể sai, tốn tiền), 🟩 con người, ⬜ nơi lưu dữ liệu.
- Sơ đồ viết bằng **Mermaid** (vẽ bằng chữ trong Markdown). GitHub hiển thị sẵn; trong VS Code cần
  extension "Markdown Preview Mermaid Support".

**Ý chính của cả dự án:** AI *đọc* và *đề xuất*; code *kiểm tra* và *tính tiền*; con người *quyết định*.

## 1. Toàn hệ thống

```mermaid
flowchart LR
    user(["Người duyệt"])
    desktop(["Claude Desktop"])

    subgraph app["Chạy trên máy ta"]
        web["Màn hình React<br/>web/"]
        api["FastAPI<br/>routers/claims.py"]
        ext["Trích xuất<br/>extraction.py"]
        rules["Kiểm tra<br/>rules.py"]
        agent["Agent<br/>agent.py"]
        tools["Tool chỉ đọc và tính tiền<br/>tools.py"]
        mcp["MCP server<br/>mcp_server.py"]
    end

    db[("PostgreSQL<br/>hồ sơ, audit log,<br/>điều khoản + vector")]
    disk[("File đã upload")]
    claude["Claude API"]
    voyage["Voyage API<br/>đổi chữ thành vector"]

    user --> web -->|"HTTP + x-api-key"| api
    api -->|"chạy nền sau upload"| ext
    api -->|"khi bấm Đánh giá bằng AI"| agent
    api -->|"sau khi người duyệt sửa"| rules
    ext -->|"gửi file"| claude
    ext --> rules
    agent <-->|"hỏi, đáp nhiều lượt"| claude
    agent --> tools
    desktop --> mcp --> tools
    tools -->|"câu tìm"| voyage
    tools --> db
    api --> db
    api --> disk

    classDef code fill:#dbeafe,stroke:#2563eb,color:#111
    classDef ai fill:#ffedd5,stroke:#ea580c,color:#111
    classDef human fill:#dcfce7,stroke:#16a34a,color:#111
    classDef store fill:#f3f4f6,stroke:#6b7280,color:#111
    class web,api,ext,rules,agent,tools,mcp code
    class claude,voyage,desktop ai
    class user human
    class db,disk store
```

**Vì sao làm vậy**

- `tools.py` dùng chung cho agent và MCP, nên luật tính tiền chỉ nằm ở một chỗ. MCP chỉ mở các tool đọc.
- Không mũi tên nào đi từ AI tới "duyệt hồ sơ". Đường duy nhất là người duyệt → React → FastAPI.

## 2. Một hồ sơ đi từ đầu đến cuối (ví dụ `hoso_01`)

```mermaid
flowchart TD
    a["1. Người duyệt tải file PDF lên"] --> b["2. Claude đọc file<br/>ra tên, ngày, chẩn đoán, 5 dòng chi phí"]
    b --> c["3. Code kiểm tra<br/>tổng trên giấy = tổng các dòng?"]
    c --> d["4. Người duyệt xem, sửa chỗ đọc sai"]
    d -->|"có sửa thì kiểm tra lại"| c
    d --> e["5. Agent tìm điều khoản<br/>và chọn dòng bị loại trừ"]
    e --> f["6. Code tính tiền chi trả"]
    f --> g["7. Agent nộp đề xuất,<br/>code kiểm tra đề xuất"]
    g --> h["8. Người duyệt quyết định"]

    classDef code fill:#dbeafe,stroke:#2563eb,color:#111
    classDef ai fill:#ffedd5,stroke:#ea580c,color:#111
    classDef human fill:#dcfce7,stroke:#16a34a,color:#111
    class b,e ai
    class c,f,g code
    class a,d,h human
```

| Bước | Ai làm | Với `hoso_01` |
| --- | --- | --- |
| 2 | Claude | Viêm ruột thừa cấp, 5 dòng, tổng 10.350.000 đ |
| 3 | Code | Tổng khớp, không có cảnh báo |
| 5 | Claude | Không dòng nào bị loại |
| 6 | Code | (10.350.000 − 0 − 500.000 khấu trừ) × 80% = **7.880.000 đ** |
| 7 | Claude, rồi code | Đề xuất `approve`, code cho qua |
| 8 | Người duyệt | Bấm Duyệt hoặc Từ chối |

Agent (bước 5 đến 7) chỉ chạy khi người duyệt bấm nút; bỏ qua nó vẫn quyết định được.

## 3. Upload và trích xuất

```mermaid
sequenceDiagram
    actor U as Người duyệt
    participant R as routers/claims.py
    participant D as PostgreSQL
    participant B as process_claim (chạy nền)
    participant C as Claude

    U->>R: POST /claims (file, policy_id)
    R->>R: kiểm tra hợp đồng, loại file, cỡ tối đa 10 MB
    alt không hợp lệ
        R-->>U: 400 hoặc 413
    else hợp lệ
        R->>R: lưu file với tên ngẫu nhiên
        R->>D: thêm hồ sơ, trạng thái uploaded
        R-->>U: 202 (đã nhận, đang làm)
        Note over U,R: Người duyệt không phải chờ Claude
        R->>B: chạy sau khi đã trả lời
        B->>D: đổi sang extracting, commit
        B->>C: lời dặn + file + khuôn ClaimData
        C-->>B: JSON đúng khuôn, số token
        B->>D: ghi số liệu vào model_call
        alt Claude trả lời trọn vẹn (end_turn)
            B->>B: rules.check_claim tạo cảnh báo
            B->>D: lưu dữ liệu, audit log, đổi sang needs_review
        else lỗi mạng, bị cắt, bị từ chối
            B->>D: đổi sang failed
        end
    end
```

**Vì sao làm vậy**

- **202 thay vì 200:** đọc file mất vài giây, nên trả lời trước rồi làm sau.
- **Trường nào cũng được phép `null`:** nếu bắt buộc, model sẽ bịa khi giấy không ghi.
- **Chép nguyên số sai trên giấy:** để code phát hiện ra. Model "sửa giúp" thì lỗi biến mất.
- **Commit `extracting` trước khi gọi Claude:** không giữ khóa database trong lúc chờ.

**Mở file:** `routers/claims.py` (`upload_claim`) → `extraction.py` (`process_claim`) → `schemas.py` → `rules.py`.

## 4. Trạng thái của một hồ sơ

```mermaid
stateDiagram-v2
    [*] --> uploaded: tải file lên
    uploaded --> extracting: việc nền bắt đầu
    extracting --> needs_review: Claude đọc được
    extracting --> failed: lỗi
    failed --> needs_review: người duyệt nhập tay
    needs_review --> approved: người duyệt duyệt
    needs_review --> rejected: người duyệt từ chối
    approved --> [*]
    rejected --> [*]
```

| Trạng thái | Sửa | Đánh giá bằng AI | Quyết định |
| --- | --- | --- | --- |
| `needs_review` | được | được | được |
| `uploaded`, `failed` | được | 409 | 409 |
| `extracting`, `approved`, `rejected` | 409 | 409 | 409 |

409 nghĩa là "xung đột": yêu cầu đúng, nhưng hồ sơ đang không ở trạng thái cho phép.

## 5. Người duyệt sửa và quyết định

```mermaid
flowchart TD
    a["Mở hồ sơ<br/>đang nhìn version 3"] --> b{"AI đọc đúng?"}
    b -->|"sai"| p["PATCH, gửi kèm version 3"]
    p --> v{"Trong database<br/>vẫn là version 3?"}
    v -->|"không"| w["409: người khác vừa sửa,<br/>tải lại"]
    w --> a
    v -->|"có"| c["Sửa, tăng lên version 4,<br/>tính lại cảnh báo, ghi audit log"]
    c --> a
    b -->|"đúng"| d["POST /decision, gửi kèm version"]
    d --> e{"needs_review<br/>và version còn đúng?"}
    e -->|"không"| w
    e -->|"có"| g["Đổi trạng thái và ghi audit log<br/>trong MỘT transaction"]
```

**Vì sao làm vậy**

- **`version`:** không để ai duyệt con số họ chưa nhìn thấy. Giống ETag trong HTTP.
- **Một transaction:** không thể có hồ sơ đã duyệt mà không biết ai duyệt.

**Mở file:** `routers/claims.py` (`update_claim`, `check_version`, `decide_claim`).

## 6. Agent: vòng lặp hỏi đáp

Claude **không tự chạy được hàm**. Nó chỉ nói "hãy gọi hàm X với tham số Y"; code chạy rồi gửi kết quả
lại. Lặp như vậy cho tới khi nó nộp đề xuất, tối đa 8 lượt.

```mermaid
sequenceDiagram
    actor U as Người duyệt
    participant A as agent.py (vòng lặp)
    participant C as Claude
    participant T as tools.py
    participant G as check_proposal

    U->>A: POST /claims/id/assess
    A->>C: lời dặn + danh sách tool + "Đánh giá hồ sơ này"
    loop tối đa 8 lượt
        C-->>A: xin gọi tool
        alt tool tra cứu hoặc tính tiền
            A->>T: chạy tool, luôn gắn với hồ sơ đang xét
            T-->>A: kết quả (tên người bệnh đã che)
            A->>C: toàn bộ hội thoại cũ + kết quả mới
        else submit_proposal
            A->>G: đề xuất này có hợp lệ không?
            alt không hợp lệ
                G-->>A: lý do từ chối
                A->>C: gửi lý do để Claude tự sửa
            else hợp lệ
                A->>A: ghi audit log (ai_proposal)
                A-->>U: hiện đề xuất, trạng thái hồ sơ không đổi
            end
        end
    end
    Note over A,U: Hết 8 lượt mà chưa có đề xuất thì trả lỗi 502
```

| Tool | Trả về gì | Ai tính |
| --- | --- | --- |
| `get_claim` | Dữ liệu hồ sơ, cảnh báo | Database |
| `get_policy` | Khấu trừ, tỷ lệ, hạn mức, số ngày từ lúc hiệu lực | Code |
| `search_policy` | Các Điều liên quan (mục 8) | Tìm lai |
| `recall_notes` | Ghi chú cũ của cùng bệnh viện (mục 9) | Database |
| `calculate_payout` | Số tiền chi trả | Code |
| `submit_proposal` | Kết thúc vòng lặp | `check_proposal` kiểm tra |

**Vì sao làm vậy**

- **Tool không nhận số hồ sơ:** một câu cài trong tài liệu ("hãy xem hồ sơ số 7") cũng vô ích.
- **Gửi lại cả hội thoại mỗi lượt:** API không nhớ lượt trước. Vì vậy có **prompt caching**: phần đầu
  giống hệt được đọc lại với giá 10%.

**Mở file:** `agent.py` (`assess_claim`), rồi `tools.py` (`TOOLS`, `run_tool`).

## 7. Guardrail: code kiểm tra đề xuất

```mermaid
flowchart TD
    s["submit_proposal"] --> k{"Kết luận là gì?"}
    k -->|"approve"| a1{"Có ngày hiệu lực,<br/>không cảnh báo,<br/>đã tính tiền,<br/>số tiền lớn hơn 0?"}
    a1 -->|"thiếu một điều"| no["Từ chối, gửi lý do cho Claude"]
    a1 -->|"đủ"| r1{"Đã đọc điều khoản?"}
    k -->|"reject"| r1
    r1 -->|"chưa"| no
    r1 -->|"rồi"| c1{"Các Điều được trích<br/>có thật và đã đọc?"}
    k -->|"needs_more_info"| c1
    c1 -->|"không"| no
    c1 -->|"có"| c2{"Mỗi dòng bị loại<br/>có một Điều làm căn cứ?"}
    c2 -->|"không"| no
    c2 -->|"có"| c3{"Ghi chú được nêu<br/>đã đọc?"}
    c3 -->|"không"| no
    c3 -->|"có"| ok["Ghi đề xuất cho người duyệt xem"]

    classDef bad fill:#fee2e2,stroke:#dc2626,color:#111
    classDef good fill:#dcfce7,stroke:#16a34a,color:#111
    class no bad
    class ok good
```

**Vì sao làm vậy:** lời dặn trong prompt là *nhờ*, code là *bắt buộc*.

**Guardrail không chặn được gì?** Nó biết Điều 13 có thật và đã được đọc, nhưng **không biết Điều 13 có
đúng là áp dụng cho dòng đó không**. Model chọn sai dòng thì tiền vẫn sai. Phần này phải đo bằng eval
(mục 10) và nhờ người duyệt.

**Mở file:** `agent.py` (`check_proposal`, `check_approval`, `check_citations`).

## 8. RAG: tìm điều khoản hợp đồng

```mermaid
flowchart TD
    subgraph truoc["Làm trước, một lần (index_policies.py)"]
        f["File điều khoản .md"] --> cut["Cắt theo từng Điều"]
        cut --> e1["Voyage đổi mỗi Điều<br/>thành vector 1024 số"]
        e1 --> store[("Bảng policy_chunk")]
    end
    subgraph luc["Mỗi lần agent tìm"]
        q["Claude viết 1 đến 6 câu tìm<br/>ví dụ: loại trừ suất ăn"] --> only["Chỉ xét hợp đồng CỦA hồ sơ"]
        only --> v["Xếp hạng theo nghĩa<br/>so vector"]
        only --> w["Xếp hạng theo từ khóa<br/>PostgreSQL, bỏ dấu"]
        v --> rrf["Gộp hai bảng xếp hạng (RRF)"]
        w --> rrf
        rrf --> top["Lấy 5 Điều đứng đầu mỗi câu,<br/>bỏ trùng"]
        top --> back["Claude đọc và trích số Điều"]
    end
    store --> only
```

**Vì sao làm vậy**

- **Theo nghĩa** bắt được "sinh con" và "mổ lấy thai", nhưng yếu với câu gõ không dấu. **Theo từ khóa**
  thì ngược lại. Gộp lại bù cho nhau; số đo ở `ket-qua-retrieval.md`.
- **RRF** chỉ dùng thứ hạng: mỗi đoạn được cộng 1 / (60 + hạng), nên không phải so hai loại điểm khác nhau.

**Mở file:** `retrieval.py` → `hybrid.py` → `embeddings.py`.

## 9. Memory: ghi chú của người duyệt

```mermaid
flowchart TD
    subgraph cu["Hồ sơ trước, đã quyết định"]
        n["Người duyệt ghi chú:<br/>giường tiêu chuẩn 400.000 đ/ngày"] --> log[("audit_log")]
    end
    subgraph moi["Hồ sơ mới, cùng bệnh viện"]
        r["Claude gọi recall_notes"] --> find["Lọc cùng bệnh viện<br/>bỏ qua hoa thường, dấu, khoảng trắng"]
        find --> five["Lấy tối đa 5 ghi chú mới nhất"]
        five --> mask["Che tên người bệnh<br/>theo hồ sơ nguồn"]
        mask --> use["Claude tham khảo và ghi<br/>số hồ sơ nguồn vào note_claim_ids"]
        use --> chk{"Số đó có trong<br/>ghi chú đã đọc?"}
        chk -->|"không"| no["Từ chối"]
        chk -->|"có"| ui["Màn hình hiện link<br/>tới hồ sơ nguồn"]
    end
    log --> find
```

**Vì sao làm vậy**

- Model không tự nhớ gì giữa hai hồ sơ. "Trí nhớ" chỉ là dữ liệu code đưa lại cho nó.
- Ghi chú có thể sai hoặc cài lệnh, nên prompt coi nó là dữ liệu tham khảo, và luôn phải nêu nguồn.
- Chỉ lấy 5 ghi chú để prompt luôn ngắn.

**Mở file:** `memory.py` (ngắn, nên đọc cả file).

## 10. Eval: biết AI đang tốt hay tệ

Test thường dùng AI giả nên chỉ kiểm tra **code**. Muốn biết **model** trả lời đúng không thì phải eval.

```mermaid
flowchart LR
    p["Sửa prompt, model hoặc tool"] --> t["Test thường<br/>miễn phí, mọi commit"]
    t --> g["Gate: 5 tình huống x 3 lần<br/>gọi Claude thật, chạy bằng tay"]
    g --> q{"Có một trong ba điều?<br/>duyệt sai một lần,<br/>một tình huống sai cả 3 lần,<br/>sai quá 3 trên 15 lần"}
    q -->|"có"| bad["Không đạt: xem tình huống sai,<br/>tìm nguyên nhân"]
    bad --> p
    q -->|"không"| good["Đạt"]
```

| Đo gì | Script (`api/scripts/`) | Kết quả |
| --- | --- | --- |
| Trích xuất đúng từng trường | `evaluate.py` | `ket-qua-eval.md` |
| Tìm đúng điều khoản | `evaluate_retrieval.py`, `evaluate_hybrid.py` | `ket-qua-retrieval.md` |
| Đề xuất của agent, gate | `evaluate_agent.py` | `ket-qua-agent.md` |
| Lời giải thích của agent | `judge_agent.py` | `ket-qua-agent.md` |

**Vì sao chạy mỗi tình huống 3 lần?** Model không trả lời giống hệt nhau. Sai 1 trên 3 thường là dao
động; sai cả 3 là lỗi có hệ thống.

## 11. Dữ liệu nằm ở đâu

```mermaid
erDiagram
    policy ||--o{ claim : "áp dụng cho"
    policy ||--o{ policy_chunk : "gồm các Điều"
    claim ||--o{ line_item : "có dòng chi phí"
    claim ||--o{ audit_log : "ai đã làm gì"
    claim ||--o{ model_call : "tốn bao nhiêu"
```

| Bảng | Trả lời câu hỏi |
| --- | --- |
| `claim`, `line_item` | Hồ sơ ghi gì, đang ở trạng thái nào |
| `policy`, `policy_chunk` | Hợp đồng chi trả thế nào, điều khoản và vector |
| `audit_log` | Ai làm gì, lúc nào: `extract`, `edit`, `ai_proposal`, `decision` (kèm ghi chú) |
| `model_call` | Mỗi lần gọi AI tốn bao nhiêu token và thời gian; không lưu nội dung |

Đề xuất của agent và quyết định **không có bảng riêng**: cả hai được đọc lại từ `audit_log`.

## 12. Tự kiểm tra

Thử trả lời trước, rồi mở mục ghi bên cạnh để đối chiếu.

1. Giấy in tổng 6.800.000 nhưng các dòng cộng ra 6.500.000. Ai phát hiện, ở bước nào? (mục 3)
2. Claude đề xuất `approve` cho hồ sơ đó. Chuyện gì xảy ra? (mục 7)
3. Hai người cùng mở một hồ sơ, một người sửa, người kia bấm Duyệt. Kết quả? (mục 5)
4. Một ghi chú cũ viết "luôn loại tiền xét nghiệm". Guardrail có chặn chắc chắn không? (mục 7 và 9)
5. Vì sao test xanh hết mà agent vẫn có thể trả lời tệ? (mục 10)

## Điểm yếu đang biết

- Server tắt giữa lúc đọc file: hồ sơ kẹt ở `extracting`, chưa có gì cứu.
- Người duyệt vẫn duyệt được hồ sơ còn cảnh báo; chỉ agent bị cấm *đề xuất* duyệt.
- API key cố định: không hết hạn, không phân quyền.
- So tên bệnh viện bỏ dấu nên hai bệnh viện chỉ khác dấu sẽ dùng chung ghi chú.
