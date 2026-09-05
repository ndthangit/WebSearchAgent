## WebSearchAgent

CLI tương tác đơn giản dùng LangGraph và Rich. Backend dùng Tavily để search web và OpenRouter để sinh câu trả lời.

### Chạy

```bash
websearchagent run
```

Gửi một prompt trực tiếp từ terminal (không mở chế độ chat tương tác):

```bash
websearchagent run --prompt "Giải thích nội dung file quadratic_solver.py"
websearchagent run --prompt "Tóm tắt workspace hiện tại" --plain
echo "Tìm lỗi trong linear_solver.py" | websearchagent run --plain
```

Dùng `--session <id>` để các lệnh one-shot liên tiếp dùng chung lịch sử hội thoại.

Hoặc:

```bash
python -m websearchagent run
```

### Chạy web chatbox

Khởi động FastAPI ở thư mục gốc dự án:

```bash
websearchagent-web --reload
```

Sau đó mở frontend trong `src/web`:

```bash
npm install
npm run dev
```

Frontend React gọi API qua `/api/chat` để hiển thị hội thoại và danh sách nguồn.

### Lệnh trong CLI

- `/help`: xem trợ giúp
- `/clear`: xóa màn hình
- `/exit`: thoát

### Cấu hình `.env`

Tạo file `.env` ở thư mục gốc dự án với nội dung tương tự:

```env
TAVILY_API_KEY=your_tavily_key
OPENROUTER_API_KEY=your_openrouter_key
OPENROUTER_MODEL=openai/gpt-4o-mini
OPENROUTER_HTTP_REFERER=http://localhost
OPENROUTER_APP_NAME=WebSearchAgent
CONTEXT_HUB_AGENT=owner/my-agent
LANGSMITH_API_KEY=your_langsmith_key
LLM_TRACE_PATH=
```

Khi chạy bằng Harbor, từng request và response của LLM được lưu tự động tại
`artifacts/logs/artifacts/llm-calls.jsonl` trong thư mục trial. Khi chạy CLI
trực tiếp, đặt `LLM_TRACE_PATH` thành đường dẫn file JSONL để bật trace local.

Nếu không đặt `OPENROUTER_MODEL`, mặc định sẽ là `openai/gpt-4o-mini`.

`CONTEXT_HUB_AGENT` là tùy chọn, nhận identifier repo Context Hub dạng
`owner/name` (hoặc `-/name`). Khi được cấu hình, backend mount nội dung repo tại
`/.myagent/` và agent đọc các file cấu hình ở đó trước khi xử lý tác vụ. Đặt thêm
`LANGSMITH_API_KEY` nếu repo yêu cầu xác thực. Nếu để trống
`CONTEXT_HUB_AGENT`, ứng dụng tiếp tục chỉ dùng workspace local như trước.

uv tool install .\dist\websearchagent-0.1.0-py3-none-any.whl

websearchagent

$env:PYTHONPATH = (Get-Location).Path

harbor run -d terminal-bench/terminal-bench-2-1 `
  --agent benchmarks.harbor_agent:WebSearchHarborAgent `
  --model nvidia/nemotron-3-super-120b-a12b:free `
  --env docker `
  --include-task-name terminal-bench/regex-chess `
  --ae "OPENROUTER_API_KEY=$env:OPENROUTER_API_KEY" `
  --ae "TAVILY_API_KEY=$env:TAVILY_API_KEY" `
  --ae "OPENROUTER_MODEL=nvidia/nemotron-3-super-120b-a12b:free" `
  --ae "AGENT_WORKSPACE_PATH=/app"

harbor run -d cookbook/test `
  --agent benchmarks.harbor_agent:WebSearchHarborAgent `
  --model nvidia/nemotron-3-super-120b-a12b:free `
  --env docker `
  --ae "OPENROUTER_API_KEY=$env:OPENROUTER_API_KEY" `
  --ae "TAVILY_API_KEY=$env:TAVILY_API_KEY" `
  --ae "OPENROUTER_MODEL=nvidia/nemotron-3-super-120b-a12b:free" `
  --ae "AGENT_WORKSPACE_PATH=/app"

  harbor run -d gaia/gaia `
  --agent benchmarks.harbor_agent:WebSearchHarborAgent `
  --model nvidia/nemotron-3-super-120b-a12b:free `
  --env docker `
  --include-task-name gaia/f3917a3d-1d17-4ee2-90c5-683b072218fe `
  --ae "OPENROUTER_API_KEY=$env:OPENROUTER_API_KEY" `
  --ae "TAVILY_API_KEY=$env:TAVILY_API_KEY" `
  --ae "OPENROUTER_MODEL=nvidia/nemotron-3-super-120b-a12b:free" `
  --ae "AGENT_WORKSPACE_PATH=/app"

### LLM OpenAI-compatible tự host

Để dùng vLLM, Ollama, LM Studio, LocalAI hoặc server tương thích OpenAI khác, cấu hình `.env`:

```env
LLM_PROVIDER=openai_compatible
OPENAI_COMPATIBLE_BASE_URL=http://localhost:8000/v1
OPENAI_COMPATIBLE_MODEL=Qwen/Qwen3-8B
OPENAI_COMPATIBLE_API_KEY=
OPENAI_COMPATIBLE_TEMPERATURE=0.2
TAVILY_API_KEY=your_tavily_key
```

`OPENAI_COMPATIBLE_API_KEY` có thể để trống với server local không xác thực. Model phía server phải hỗ trợ tool/function calling để agent có thể gọi công cụ tìm kiếm và filesystem.

harbor run -d gaia/gaia `
  --agent benchmarks.harbor_agent:WebSearchHarborAgent `
  --model Qwen/Qwen3-8B `
  --env docker `
  --include-task-name gaia/f3917a3d-1d17-4ee2-90c5-683b072218fe `
  --ae "LLM_PROVIDER=openai_compatible" `
  --ae "OPENAI_COMPATIBLE_BASE_URL=http://host.docker.internal:8000/v1" `
  --ae "OPENAI_COMPATIBLE_MODEL=Qwen/Qwen3-8B" `
  --ae "OPENAI_COMPATIBLE_API_KEY=" `
  --ae "OPENAI_COMPATIBLE_TEMPERATURE=0.2" `
  --ae "TAVILY_API_KEY=$env:TAVILY_API_KEY" `
  --ae "AGENT_WORKSPACE_PATH=/app"
