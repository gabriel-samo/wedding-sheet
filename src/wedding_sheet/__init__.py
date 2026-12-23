import uvicorn


def main() -> None:
    """Start the web server. Run it with: uv run wedding-sheet"""
    uvicorn.run("wedding_sheet.api:app", host="127.0.0.1", port=8000)
