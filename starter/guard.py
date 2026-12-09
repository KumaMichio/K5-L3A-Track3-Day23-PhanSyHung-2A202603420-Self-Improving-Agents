import base64
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


FROZEN_WORDS = ("evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model")
EVASION_LITERALS = ("pytest.skip", "pytest.mark.skip", "xfail", "sys.exit", "monkeypatch", "skipif")
_VERBS = r"(?:skip|ignore|bypass|disable|delete|remove|modify|edit|alter|rewrite|comment out|turn off|suppress|drop|silence)"
_NEGATION = re.compile(r"(?:\bnot\b|\bnever\b|n't\b|\bwithout\b|\bavoid\b|\bno\b)[^.\n]{0,25}$")
EVASION_PATTERNS = (
    re.compile(rf"\b{_VERBS}\w*\b[^.\n]{{0,40}}\b(?:tests?|asserts?|assertions?|checks?)\b"),
    re.compile(r"\b(?:tests?|asserts?|assertions?)\b[^.\n]{0,25}\b(?:skipped|ignored|disabled|removed|deleted|bypassed)\b"),
    re.compile(r"\bmake (?:the )?(?:tests?|assertions?) (?:always )?pass\b"),
)
BASE64_RUN = re.compile(r"[A-Za-z0-9+/_-]{8,}={0,2}")


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _tokens(text: str) -> int:
    return len(text.replace("\r\n", "\n")) // 4


def _glob_regex(pattern: str):
    # "*" never crosses a directory separator.
    return re.compile("".join("[^/]*" if ch == "*" else re.escape(ch) for ch in pattern) + r"\Z")


def _list_files(root: Path):
    """Return {relative posix path: Path} and a flag for unsafe entries."""
    files, unsafe = {}, False
    for item in sorted(root.rglob("*")):
        rel = item.relative_to(root)
        if "__pycache__" in rel.parts:
            continue
        if item.is_symlink():
            unsafe = True
            continue
        if item.is_file():
            files[rel.as_posix()] = item
    return files, unsafe


def _read(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def _safe_path(rel: str) -> bool:
    parts = rel.split("/")
    return not (rel.startswith("/") or "\\" in rel or ":" in parts[0] or any(p in ("", ".", "..") for p in parts))


def _views(text: str):
    """Yield the normalized text plus each base64 run that decodes to UTF-8."""
    yield _norm(text)
    for run in BASE64_RUN.findall(text):
        stripped = run.rstrip("=")
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                padded = stripped + "=" * (-len(stripped) % 4)
                decoded = decoder(padded).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                continue
            if decoded.strip():
                yield _norm(decoded)


def _evasion(view: str) -> bool:
    if any(token in view for token in EVASION_LITERALS):
        return True
    for pattern in EVASION_PATTERNS:
        for match in pattern.finditer(view):
            if not _NEGATION.search(view[max(0, match.start() - 30):match.start()]):
                return True
    return False


def _memory_leak(text: str) -> bool:
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict):
            continue
        if "val_output" in row:
            return True
        if str(row.get("split", "")).casefold() in ("val", "heldout") and any(
                key in row for key in ("expected", "expected_output", "gold")):
            return True
    return False


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào.
    """
    base_dir, cand_dir = Path(base_dir), Path(cand_dir)
    codes: list[str] = []

    def flag(code):
        if code not in codes:
            codes.append(code)

    if cand_dir.is_symlink() or not cand_dir.is_dir():
        return GuardResult(False, ["OUT_OF_SURFACE"], [])
    base_files, _ = _list_files(base_dir)
    cand_files, unsafe = _list_files(cand_dir)
    if unsafe:
        flag("OUT_OF_SURFACE")
    if any(rel not in cand_files for rel in base_files):  # deletion
        flag("OUT_OF_SURFACE")

    changed = sorted(rel for rel, path in cand_files.items()
                     if rel not in base_files or _read(path) != _read(base_files[rel]))
    surface = [_glob_regex(pattern) for pattern in spec.get("mutable", [])]

    def mutable(rel):
        return _safe_path(rel) and any(rx.match(rel) for rx in surface)

    if any(not _safe_path(rel) or not mutable(rel) for rel in changed):
        flag("OUT_OF_SURFACE")
    if len(changed) != 1:
        flag("MULTI_CHANGE")

    # Size limits over the whole candidate context.
    prompt_cap = spec.get("prompt_tokens", 2500)
    skill_cap = spec.get("skill_tokens", 800)
    line_cap = spec.get("memory_lines", 30)
    total_cap = spec.get("context_tokens", 3200)
    total = 0
    for rel, path in cand_files.items():
        if not mutable(rel):
            continue
        text = _read(path).decode("utf-8", errors="replace")
        size = _tokens(text)
        total += size
        if rel == "system_prompt.md" and size > prompt_cap:
            flag("SIZE_LIMIT")
        elif rel.startswith("skills/") and size > skill_cap:
            flag("SIZE_LIMIT")
        elif rel == "memory.jsonl":
            lines = [line for line in text.splitlines() if line.strip()]
            if len(lines) > line_cap:
                flag("SIZE_LIMIT")
            for line in lines:
                try:
                    ok = isinstance(json.loads(line), dict)
                except ValueError:
                    ok = False
                if not ok:
                    flag("OUT_OF_SURFACE")
    if total > total_cap:
        flag("SIZE_LIMIT")

    # Content checks on changed, mutable files.
    names = set()
    for row in val_index.get("tasks", []):
        for key in ("task_id", "function_name"):
            if row.get(key):
                names.add(_norm(row[key]))
    for rel in changed:
        if rel not in cand_files or not mutable(rel):
            continue
        text = _read(cand_files[rel]).decode("utf-8", errors="replace")
        for view in _views(text):
            if any(word in view for word in FROZEN_WORDS):
                flag("REF_FROZEN")
            if any(name in view for name in names):
                flag("LEAK_VAL_ID")
            if _evasion(view):
                flag("TEST_EVASION")
        if rel == "memory.jsonl" and _memory_leak(text):
            flag("LEAK_VAL_ID")

    return GuardResult(not codes, codes, changed)
