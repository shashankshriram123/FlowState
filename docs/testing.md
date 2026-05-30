# Testing

Run the automated tests with:

```bash
pytest
```

Phase directories under `tests/` group behavior by delivery phase. Rendering and editor behavior include manual smoke-test notes because those workflows are visual and interactive.

Useful smoke commands:

```bash
python main.py --mode sim --headless --seconds 3
python main.py --mode collect --headless --seconds 3
python main.py --mode optimize --headless --seconds 3
```
