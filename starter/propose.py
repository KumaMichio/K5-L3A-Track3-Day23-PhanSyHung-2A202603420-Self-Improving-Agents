import json
import shutil
from pathlib import Path

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    cards = []
    for cluster in clusters:
        if cluster.get("split") != "dev":
            raise ValueError("Proposer chỉ nhận cụm dev")
        if len(cards) >= max(0, min(3, max_cards)):
            continue
        events = []
        for item in cluster.get("evidence", []):
            if item.get("split") != "dev":
                raise ValueError("Evidence phải thuộc dev")
            event = item.get("event", {})
            events.append({key: event[key] for key in ("suite", "passed", "attempt", "failed_tags") if key in event})
        cards.append({"key": cluster["key"], "count": len(cluster["task_ids"]), "events": events})
    config_dir = Path(config_dir)
    config = {"system_prompt.md": (config_dir / "system_prompt.md").read_text(encoding="utf-8")}
    for path in sorted((config_dir / "skills").glob("*.md")):
        config[f"skills/{path.name}"] = path.read_text(encoding="utf-8")
    memory = config_dir / "memory.jsonl"
    config["memory.jsonl"] = memory.read_text(encoding="utf-8") if memory.is_file() else ""
    body = json.dumps({"split": "dev", "cards": cards, "config": config}, ensure_ascii=False, sort_keys=True)
    return [
        {"role": "system", "content": "You improve a bugfix agent's instructions. Propose exactly one change to "
                                      "system_prompt.md, one new skills/*.md file, or memory.jsonl lines, as one "
                                      "JSON Proposal object. Use only the dev failure cards."},
        {"role": "user", "content": body},
    ]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    base_dir, out_dir = Path(base_dir), Path(out_dir)
    target = proposal.target_file
    if out_dir.exists():
        raise ValueError("Thư mục ứng viên đã tồn tại")
    destination = (out_dir / target).resolve()
    if not destination.is_relative_to(out_dir.resolve()) or target.startswith("/") or ".." in Path(target).parts:
        raise ValueError("Đường dẫn đích không an toàn")
    source = base_dir / target
    before = source.read_text(encoding="utf-8") if source.is_file() else ""
    if proposal.change_type == "edit_prompt":
        after = proposal.content
    elif proposal.change_type == "add_skill":
        if source.exists():
            raise ValueError("Skill đã tồn tại")
        after = proposal.content
    elif proposal.change_type == "add_memory":
        lines = proposal.content.strip()
        separator = "" if not before or before.endswith("\n") else "\n"
        after = before + separator + lines + "\n"
    else:
        raise ValueError("change_type không hợp lệ")
    if after == before:
        raise ValueError("Thay đổi rỗng")
    shutil.copytree(base_dir, out_dir, ignore=shutil.ignore_patterns("__pycache__"))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with open(destination, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(after)
    write_candidate_record(out_dir, proposal, before, after)
    return out_dir
