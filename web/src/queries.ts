// KHÁI NIỆM: TanStack Query
// - Là gì: quản lý "dữ liệu của server" ở client. Mỗi dữ liệu có một query key; thư viện lo tải,
//   cache, trạng thái loading/lỗi và tải lại.
// - Mạnh: bỏ được useEffect + useState lặp lại, tránh lỗi dữ liệu cũ đè dữ liệu mới, có sẵn
//   polling. Yếu: thêm thư viện; phải nhớ làm mới cache sau khi ghi.
// - Khi nào dùng: app đọc ghi qua API. Không dùng cho state thuần giao diện.
// - Vì sao ở đây: danh sách, chi tiết, polling và cập nhật sau khi sửa đều cần những việc đó.
import {
  keepPreviousData,
  QueryClient,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { ApiError, getClaim, getFile, listClaims } from "./api";
import { isPending } from "./format";
import type { Claim, Status } from "./types";

const POLL_MS = 1500;

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // Không tự tải lại khi quay lại tab: form đang sửa dở không bị dữ liệu mới chen vào.
      refetchOnWindowFocus: false,
      // Lỗi 4xx thử lại cũng vẫn vậy; chỉ thử lại một lần cho lỗi mạng và 5xx.
      retry: (count, error) => !(error instanceof ApiError && error.status < 500) && count < 1,
    },
  },
});

export const useClaims = (status: Status | null, page: number) =>
  useQuery({
    queryKey: ["claims", status, page],
    queryFn: () => listClaims(status, page),
    // Đang tải trang mới thì giữ trang cũ trên màn hình, bảng không chớp trắng.
    placeholderData: keepPreviousData,
  });

export const useClaim = (id: number) =>
  useQuery({
    queryKey: ["claim", id],
    queryFn: () => getClaim(id),
    // Polling: AI còn đang đọc thì hỏi lại sau 1,5 giây, đọc xong trả false là dừng.
    refetchInterval: (query) =>
      query.state.data && isPending(query.state.data.status) ? POLL_MS : false,
  });

// File của hồ sơ không bao giờ đổi nên không cần tải lại (staleTime: Infinity).
export const useClaimFile = (id: number) =>
  useQuery({ queryKey: ["file", id], queryFn: () => getFile(id), staleTime: Infinity });

/** Dùng cho sửa và duyệt: server trả hồ sơ mới, ghi thẳng vào cache và làm mới danh sách. */
export function useClaimMutation<Input>(
  id: number,
  action: (input: Input) => Promise<Claim>,
  onRefused: () => void, // gọi khi server từ chối vì hồ sơ đã đổi (409)
) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSuccess: (claim) => {
      client.setQueryData(["claim", claim.id], claim);
      client.invalidateQueries({ queryKey: ["claims"] });
    },
    onError: (error) => {
      // 409: người khác vừa sửa hoặc đã quyết định. Tải lại để thấy hồ sơ thật.
      if (error instanceof ApiError && error.status === 409) {
        onRefused();
        client.invalidateQueries({ queryKey: ["claim", id] });
        client.invalidateQueries({ queryKey: ["claims"] });
      }
    },
  });
}
