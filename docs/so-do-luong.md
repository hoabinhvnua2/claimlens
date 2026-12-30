# Sơ đồ luồng ClaimLens

Cập nhật ngày 29/12/2026, theo code hiện có. **Nét liền: đã viết code. Nét đứt: chưa làm.**

> Sơ đồ viết bằng **Mermaid**: viết sơ đồ bằng chữ trong Markdown. Mạnh: sửa và xem diff như code.
> Yếu: ít chỉnh được bố cục. GitHub hiển thị sẵn; trình soạn thảo có thể cần extension.

## 1. Toàn hệ thống

```mermaid
flowchart LR
    reviewer([Người duyệt])
    web[Màn hình React]
    api[FastAPI]
    db[(PostgreSQL)]
    disk[(File đã upload)]
    claude[Claude API]
    rules[rules.py<br/>kiểm tra bằng code]
    agent[agent.py<br/>đề xuất]
    rag[(pgvector<br/>điều khoản hợp đồng)]

    reviewer -->|hiện tại qua /docs| api
    reviewer -.-> web -.-> api
    api --> db
    api --> disk
    api -->|trích xuất| claude
    api --> rules
    api -.-> agent
    agent -.-> claude
    agent -.-> rag

    classDef todo stroke-dasharray: 5 5
    class web,agent,rag todo
```

## 2. Upload và trích xuất (bài 04 và 06)

```mermaid
sequenceDiagram
    actor U as Người duyệt
    participant R as routers/claims.py
    participant B as process_claim (chạy nền)
    participant D as PostgreSQL
    participant C as Claude

    U->>R: POST /claims (file, policy_id)
    R->>R: kiểm tra loại file, magic bytes, cỡ tối đa 10 MB
    alt file hoặc hợp đồng không hợp lệ
        R-->>U: 400 hoặc 413
    else hợp lệ
        R->>R: lưu file với tên ngẫu nhiên
        R->>D: INSERT claim (uploaded)
        R-->>U: 202 Accepted
        R->>B: xếp lịch chạy sau response
        B->>D: khóa dòng, đổi sang extracting, commit
        B->>C: system prompt, file base64, schema ClaimData
        C-->>B: JSON theo schema, số token
        alt stop_reason là end_turn
            B->>D: lưu trường, line_item, cảnh báo, audit log (extract)
            B->>D: đổi sang needs_review
        else lỗi API, bị cắt, bị từ chối
            B->>B: log số hồ sơ và loại lỗi
            B->>D: đổi sang failed
        end
    end
```

## 3. Trạng thái của một hồ sơ

```mermaid
stateDiagram-v2
    [*] --> uploaded: POST /claims
    uploaded --> extracting: việc nền bắt đầu
    extracting --> needs_review: đọc được
    extracting --> failed: lỗi
    failed --> needs_review: người duyệt nhập tay
    needs_review --> approved: người duyệt chấp nhận
    needs_review --> rejected: người duyệt từ chối
    approved --> [*]
    rejected --> [*]
```

| Trạng thái | Sửa (`PATCH`) | Quyết định (`/decision`) |
| --- | --- | --- |
| `uploaded`, `failed` | được | 409 |
| `needs_review` | được | được |
| `extracting`, `approved`, `rejected` | 409 | 409 |

Cả hai còn trả 409 khi `version` gửi lên không phải bản mới nhất.

## 4. Người duyệt sửa và quyết định

```mermaid
flowchart TD
    a[GET /claims/id và /claims/id/file] --> b{AI đọc đúng?}
    b -->|sai| v{PATCH: khóa dòng,<br/>version còn đúng?}
    v -->|không| w[409: người khác vừa sửa]
    w --> a
    v -->|có| c[sửa, tăng version, tính lại cảnh báo,<br/>ghi audit log edit]
    c --> a
    b -->|đúng| d[POST /claims/id/decision]
    d --> e{đang needs_review<br/>và version còn đúng?}
    e -->|không| f[409]
    e -->|có| g[đổi trạng thái và ghi audit log decision<br/>trong cùng một transaction]
```

## 5. Luồng đích, chưa làm

```mermaid
flowchart TD
    x[Trích xuất xong hoặc sau PATCH] --> r[rules.check_claim tạo cảnh báo<br/>đã làm]
    r -.-> ask[Người duyệt yêu cầu đề xuất]
    ask -.-> t[agent tra hợp đồng, code tính tiền chi trả]
    t -.-> s[tìm điều khoản bằng RAG]
    s -.-> p[submit_proposal]
    p -.-> chk{check_proposal}
    chk -.->|có cảnh báo mà đề xuất approve,<br/>hoặc trích dẫn không có thật| no[không chấp nhận]
    chk -.->|hợp lệ| log[ghi audit log, người duyệt quyết định]
```

Agent chỉ **đề xuất**. Đổi trạng thái hồ sơ vẫn chỉ qua `/decision` do người duyệt gọi.

## 6. Prompt: model nhận những gì

```mermaid
flowchart LR
    sys["SYSTEM_PROMPT<br/>luật đọc hồ sơ<br/>(extraction.py)"]
    usr["Câu hỏi: Extract the data...<br/>(extraction.py)"]
    sch["Schema ClaimData<br/>và description từng trường<br/>(schemas.py)"]
    doc["File hồ sơ<br/>(base64)"]
    claude[Claude]
    out[ClaimData]

    sys --> claude
    usr --> claude
    sch --> claude
    doc --> claude
    claude --> out
```

Cả ba ô đầu đều là **prompt**: sửa ô nào cũng có thể đổi kết quả, nên đổi xong phải đo lại.
Hiện mới có **một phiên bản, đo một lần**. Bài 15 sẽ tách prompt ra `prompts/` và đánh số
phiên bản.

## 7. Eval: đo rồi mới sửa (đã đo một lần, xem `ket-qua-eval.md`)

```mermaid
flowchart TD
    s[samples: 8 file] -.-> x[extract với Claude thật]
    p[prompt và model] -.-> x
    x --> cmp[evaluation.py<br/>so từng trường]
    e[samples/expected: đáp án] --> cmp
    cmp --> rep[bảng đúng trên 8, token, chi phí]
    rep -.-> look[mở file sai, tìm nguyên nhân]
    look -.->|đổi MỘT thứ| p
```

Cách chấm: chữ thì bỏ qua hoa thường và dấu câu; tiền và ngày phải khớp tuyệt đối.

| Eval | Đo cái gì | Bài | Đã có |
| --- | --- | --- | --- |
| Trích xuất | đúng từng trường, chi phí mỗi hồ sơ | 08 | đã đo một lần |
| Phiên bản prompt | bản mới hơn hay kém bản cũ | 15 | chưa |
| Retrieval | recall@k, MRR | 17 | đã đo một lần |
| Agent | kết luận, số tiền, trích dẫn | 20 | chưa |
| Hồi quy | chất lượng có tụt sau khi đổi code | 21 | chưa |

`scripts/extract_sample.py` **không phải eval**: nó chỉ in kết quả một file để xem bằng mắt.

## Điểm yếu đang biết

- Server tắt giữa lúc đọc: hồ sơ kẹt ở `extracting`, chưa có gì cứu.
- Người duyệt vẫn chấp nhận được hồ sơ còn cảnh báo (chỉ agent sau này bị cấm đề xuất duyệt).
- Xác thực chỉ bằng API key cố định: không hết hạn, không phân quyền. Mọi route `/claims` cần
  header `x-api-key` (bài 09).
