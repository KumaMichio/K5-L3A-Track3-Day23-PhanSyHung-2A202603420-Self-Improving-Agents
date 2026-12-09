# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from math import comb

from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    if not isinstance(lock, dict) or not isinstance(lock.get("tasks"), dict):
        raise EvidenceError("Khóa thiếu danh sách tác vụ")
    tasks = lock["tasks"]
    branches = {"v0": (base, "base_hash"), "v1": (cand, "cand_hash")}
    identities = set()
    orders = {}
    for version, (rows, hash_key) in branches.items():
        if not isinstance(rows, list):
            raise EvidenceError(f"Trace {version} không phải danh sách")
        parsed = []
        for row in rows:
            try:
                parsed.append(TraceRow.from_dict(row))
            except (TypeError, ValueError, AttributeError) as exc:
                raise EvidenceError(f"Dòng trace {version} sai hợp đồng") from exc
        ids = [row.task_id for row in parsed]
        if len(ids) != len(set(ids)):
            raise EvidenceError(f"Nhánh {version} có task_id trùng")
        if set(ids) != set(tasks):
            raise EvidenceError(f"Nhánh {version} không khớp tập task_id đã khóa "
                                f"({len(set(ids) & set(tasks))}/{len(tasks)})")
        for row in parsed:
            entry = tasks[row.task_id]
            if row.split != "val":
                raise EvidenceError(f"{row.task_id}: split phải là val")
            if row.version != version:
                raise EvidenceError(f"{row.task_id}: version phải là {version}")
            if row.config_hash != lock.get(hash_key):
                raise EvidenceError(f"{row.task_id}: config_hash khác bản đã khóa")
            if row.task_hash != entry.get("sha256") or row.family != entry.get("family")                     or row.protected != entry.get("protected"):
                raise EvidenceError(f"{row.task_id}: task_hash, family hoặc protected khác khóa")
            for field in ("evaluator_hash", "budget_hash", "lock_hash"):
                if getattr(row, field) != lock.get(field):
                    raise EvidenceError(f"{row.task_id}: {field} khác khóa")
            calls = row.usage.get("call_ids")
            if not isinstance(calls, list) or not 1 <= len(calls) <= 3 or len(set(map(str, calls))) != len(calls):
                raise EvidenceError(f"{row.task_id}: call_ids phải gồm 1 đến 3 phần tử khác nhau")
            identities.add((row.mode, row.model, row.seed, row.run_id))
            orders[(version, row.task_id)] = row.pair_order
    if len(identities) != 1:
        raise EvidenceError("Hai nhánh phải cùng mode, model, seed và run_id")
    for index, task_id in enumerate(sorted(tasks)):
        first, second = ("v0", "v1") if index % 2 == 0 else ("v1", "v0")
        if orders[(first, task_id)] != 2 * index or orders[(second, task_id)] != 2 * index + 1:
            raise EvidenceError(f"{task_id}: pair_order sai thứ tự xen kẽ")


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    after = {row["task_id"]: row for row in cand}
    result = {"n11": 0, "b": 0, "c": 0, "n00": 0, "c_protected": 0, "flips": []}
    for row in sorted(base, key=lambda item: item["task_id"]):
        other = after[row["task_id"]]
        before, now = bool(row["passed"]), bool(other["passed"])
        if before and now:
            result["n11"] += 1
        elif not before and not now:
            result["n00"] += 1
        else:
            direction = "b" if now else "c"
            is_protected = row["task_id"] in protected
            result[direction] += 1
            result["c_protected"] += int(direction == "c" and is_protected)
            result["flips"].append({"task_id": row["task_id"], "family": row["family"],
                                    "direction": direction, "protected": is_protected})
    return result


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    if any(type(value) is not int or value < 0 for value in (b, c)):
        raise ValueError("b và c phải là số nguyên không âm")
    m = b + c
    if m == 0:
        return 1.0
    tail = sum(comb(m, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / 2 ** m)


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    def over(value, limit):
        return round(value, 9) > round(limit, 9)

    gain = stats["b"] - stats["c"]
    reasons = []
    if gain < prereg["min_net_gain"]:
        reasons.append(f"Tăng ròng b − c = {gain} thấp hơn ngưỡng {prereg['min_net_gain']}")
    if stats["c"] > prereg["max_broken"]:
        reasons.append(f"Số bài bị làm hỏng c = {stats['c']} vượt ngưỡng {prereg['max_broken']}")
    if stats["c_protected"] > prereg["max_protected_broken"]:
        reasons.append(f"Bài protected bị làm hỏng = {stats['c_protected']} vượt ngưỡng {prereg['max_protected_broken']}")
    if stats["critical"] > prereg["max_critical"]:
        reasons.append(f"Lỗi nghiêm trọng = {stats['critical']} vượt ngưỡng {prereg['max_critical']}")
    if over(stats["token_increase_pct"], prereg["max_token_increase_pct"]):
        reasons.append(f"Token tăng {stats['token_increase_pct']:.2f} % vượt ngưỡng {prereg['max_token_increase_pct']} %")
    if prereg["require_significance"] and over(stats["p_value"], prereg["alpha"]):
        reasons.append(f"p = {stats['p_value']:.4f} lớn hơn alpha {prereg['alpha']}")
    return ("REJECT", reasons) if reasons else ("ACCEPT", [])
