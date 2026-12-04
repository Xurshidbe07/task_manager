"""Development entrypoint.

    python run.py

Equivalent to ``uvicorn app.main:app --reload``, except on Windows it
selects a loop that psycopg can use (see app/core/eventloop.py).
"""

import sys

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        loop="app.core.eventloop:selector_loop_factory" if sys.platform == "win32" else "auto",
    )
