"""Validate the completed bulk data without replacing generation timings."""
import json
from datetime import datetime, timezone
from course_common import engine,text,OUT,require_oceanbase
require_oceanbase()
with engine.connect() as c:
    checks={name:c.scalar(text(sql)) for name,sql in {
        'cards_missing_users':'SELECT COUNT(*) FROM rfid_cards c LEFT JOIN users u ON u.id=c.user_id WHERE u.id IS NULL',
        'rentals_missing_cards':'SELECT COUNT(*) FROM rental_records r LEFT JOIN rfid_cards c ON c.id=r.card_id WHERE c.id IS NULL',
        'rentals_missing_bikes':'SELECT COUNT(*) FROM rental_records r LEFT JOIN bicycles b ON b.id=r.bicycle_id WHERE b.id IS NULL',
        'recharges_missing_cards':'SELECT COUNT(*) FROM recharge_records r LEFT JOIN rfid_cards c ON c.id=r.card_id WHERE c.id IS NULL',
        'recharges_missing_terminals':'SELECT COUNT(*) FROM recharge_records r LEFT JOIN recharge_terminals t ON t.id=r.terminal_id WHERE t.id IS NULL',
        'negative_card_balances':'SELECT COUNT(*) FROM rfid_cards WHERE balance<0',
        'invalid_rental_intervals':'SELECT COUNT(*) FROM rental_records WHERE returned_at<rented_at',
        'invalid_recharge_arithmetic':'SELECT COUNT(*) FROM recharge_records WHERE balance_after<>balance_before+amount'
    }.items()}
assert all(v==0 for v in checks.values()),checks

p=OUT/"load.json"
data=json.loads(p.read_text())
data["integrity_checks"]=checks
data["validated_utc"]=datetime.now(timezone.utc).isoformat()
p.write_text(json.dumps(data,ensure_ascii=False,indent=2))
print(json.dumps(checks,indent=2))
