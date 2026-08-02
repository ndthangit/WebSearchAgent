## WebSearchAgent

CLI tương tác đơn giản dùng LangGraph và Rich. Backend dùng Tavily để search web và OpenRouter để sinh câu trả lời.

### Chạy

```bash
websearchagent
```

Hoặc:

```bash
python -m websearchagent
```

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
```

Nếu không đặt `OPENROUTER_MODEL`, mặc định sẽ là `openai/gpt-4o-mini`.
