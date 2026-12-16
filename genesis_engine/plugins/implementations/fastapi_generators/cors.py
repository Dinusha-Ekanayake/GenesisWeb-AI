import json
from typing import List


def cors_lines(app_var: str = "app") -> List[str]:
    """CORS setup so the generated Next.js frontend (another origin) can call the API."""
    return [
        "allowed_origins = [",
        "    origin.strip()",
        '    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")',
        "    if origin.strip()",
        "]",
        f"{app_var}.add_middleware(",
        "    CORSMiddleware,",
        "    allow_origins=allowed_origins,",
        "    allow_credentials=True,",
        '    allow_methods=["*"],',
        '    allow_headers=["*"],',
        ")",
    ]


def py_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)
